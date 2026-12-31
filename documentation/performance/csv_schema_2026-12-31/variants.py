"""Create independently measurable SP-08 candidates from the frozen source."""

from __future__ import annotations

import hashlib
from pathlib import Path

HERE = Path(__file__).resolve().parent


def scratch(source):
    source = source.replace(
        "vector<char*> tokenize_line(char *s, char delim, const vector<int>& col_indices) {\n"
        "    vector<char*> ret;\n    ret.reserve(16);",
        "void tokenize_line(char *s, char delim, const vector<int>& col_indices, vector<char*>& ret) {\n"
        "    ret.clear();",
    )
    source = source.replace("    return ret;\n}", "}", 1)
    source = source.replace("    bool more_to_read = true;\n    for (;;) {",
                            "    vector<char*> fields;\n    fields.reserve(dtypes.size());\n"
                            "    bool more_to_read = true;\n    for (;;) {")
    return source.replace("auto fields = tokenize_line(line, separator, col_indices);",
                          "tokenize_line(line, separator, col_indices, fields);")


def length(source):
    source = source.replace("tokenize_line(char *s, char delim,", "tokenize_line(char *s, size_t size, char delim,")
    source = source.replace("    size_t size = ::strlen(s);\n"
                            "    s[size] = delim;  // replace last \\0 with delim so we can tokenize last column\n", "")
    source = source.replace("        if (s[i] == delim) {\n", "        const bool last = i == size || s[i] == '\\0';\n"
                            "        if (s[i] == delim || last) {\n", 1)
    source = source.replace("            begin = s + i + 1;", "            if (last) break;\n            begin = s + i + 1;", 1)
    return source.replace("tokenize_line(line, separator,", "tokenize_line(line, static_cast<size_t>(line_size), separator,")


def schema(source):
    source = source.replace("void store_value(const char* text, unsigned char* destination)",
                            "void store_value(const char* text, unsigned char* destination, size_t)")
    marker = "void add_line(const vector<char*>& fields, vector<CsvColumn>& data, size_t maximum) {"
    replacement = '''// Resolve conversion once per schema; callbacks only borrow the current row.
using CsvParser = void (*)(const char*, unsigned char*, size_t);

void store_string(const char* text, unsigned char* destination, size_t width) {
    ::memset(destination, 0, width);
    ::memcpy(destination, text, std::min(width, ::strlen(text)));
}

CsvParser column_parser(const string& dtype) {
    // csv_itemsize has already validated this dtype, including datetime widths.
    if (dtype[0] == 'S') return store_string;
    if (dtype == "f4") return store_value<float>;
    if (dtype == "f8") return store_value<double>;
    if (dtype == "i1") return store_value<int8_t>;
    if (dtype == "i4") return store_value<int32_t>;
    return store_value<int64_t>;
}

void add_line(const vector<char*>& fields, vector<CsvColumn>& data,
              const vector<CsvParser>& parsers, size_t maximum) {'''
    source = source.replace(marker, replacement)
    begin = source.index("        const string& dtype = column.dtype;")
    end = source.index("\n    }\n}", begin)
    source = source[:begin] + "        parsers[i](fields[i], destination, column.itemsize);" + source[end:]
    source = source.replace("    size_t row_width = 0;\n    for", "    size_t row_width = 0;\n"
                            "    vector<CsvParser> parsers;\n    parsers.reserve(dtypes.size());\n"
                            "    output.reserve(dtypes.size());\n    for", 1)
    source = source.replace("        output.emplace_back(dtypes[i], width);",
                            "        output.emplace_back(dtypes[i], width);\n        parsers.push_back(column_parser(dtypes[i]));")
    return source.replace("add_line(fields, output, limits.max_output_bytes);",
                          "add_line(fields, output, parsers, limits.max_output_bytes);")


def main():
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    original = (HERE / "original-csv_reader.cpp.txt").read_text()
    assert hashlib.sha256(original.encode()).hexdigest() == "945ad4ef5ecb85170a6b498bb254c753617633a037e65f7fbbf7cb2bc1ebb0ae"
    for label, source in {"scratch": scratch(original), "length": length(original),
                          "schema": schema(original), "combined": schema(length(scratch(original)))}.items():
        (args.output / f"{label}.cpp").write_text(source)


if __name__ == "__main__":
    main()
