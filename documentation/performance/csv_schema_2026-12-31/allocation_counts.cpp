// Diagnostic only: build with either frozen csv_reader.cpp and the same schema.
#include "csv_reader.hpp"
#include <cstdio>
#include <cstdlib>
#include <new>

static size_t allocations = 0;
static size_t requested = 0;

void* operator new(size_t size) {
    void* value = std::malloc(size ? size : 1);
    if (!value) throw std::bad_alloc();
    ++allocations;
    requested += size;
    return value;
}
void operator delete(void* value) noexcept { std::free(value); }
void* operator new[](size_t size) { return ::operator new(size); }
void operator delete[](void* value) noexcept { ::operator delete(value); }

int main(int argc, char** argv) {
    if (argc != 2) return 2;
    const std::string source(argv[1]);
    const std::vector<int> indices{0,1,2,3,4,5,6,7,8,9};
    const std::vector<std::string> dtypes{"S19","S32","f8","f8","f8","f8","i8","f8","f8","f8"};
    std::vector<CsvColumn> output;
    allocations = requested = 0;
    read_csv(source, indices, dtypes, ',', 1, 0, output);
    size_t bytes = 0;
    for (const auto& column: output) bytes += column.values.size();
    std::printf("C++ new calls=%zu requested_bytes=%zu rows=%zu output_bytes=%zu\n",
                allocations, requested, output[0].values.size()/output[0].itemsize, bytes);
}
