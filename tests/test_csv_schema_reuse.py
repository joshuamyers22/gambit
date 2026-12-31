"""Independent CSV/ZIP oracles for schema conversion and row scratch reuse."""

from __future__ import annotations

import concurrent.futures
import zipfile

import numpy as np
import pytest

from gambit import _io

pytestmark = pytest.mark.native


def source_file(tmp_path, payload, zipped):
    if zipped:
        path = tmp_path / "data.zip"
        with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            archive.writestr("data.csv", payload)
        return f"{path}:data.csv"
    path = tmp_path / "data.csv"
    path.write_bytes(payload)
    return str(path)


@pytest.mark.parametrize("zipped", [False, True])
@pytest.mark.parametrize("ending", [b"\n", b"\r\n", b""])
def test_mixed_schema_preserves_independent_values_and_packed_strings(tmp_path, zipped, ending):
    payload = (b"ignored header\n"
               b"TRUE;-2147483648;9223372036854775807;1.25;-0.5;42;abcdef;\xff;unused\n"
               b"false;2147483647;-9223372036854775808;invalid;1e2;-43;x;;unused" + ending)
    source = source_file(tmp_path, payload, zipped)
    arrays = _io.read_file(source, list(range(8)), ["i1", "i4", "i8", "f4", "f8", "M8[ns]", "S4", "S3"], ";")
    assert arrays[0].tolist() == [1, 0]
    assert arrays[1].tolist() == [-(2**31), 2**31 - 1]
    assert arrays[2].tolist() == [2**63 - 1, -(2**63)]
    np.testing.assert_allclose(arrays[3], [1.25, np.nan], rtol=1e-7)
    np.testing.assert_allclose(arrays[4], [-0.5, 100.0], rtol=1e-7)
    assert arrays[5].view("i8").tolist() == [42, -43]
    assert arrays[6].tobytes() == b"abcdx\0\0\0"
    assert arrays[7].tobytes() == b"\xff\0\0\0\0\0"
    assert all(a.flags.owndata and a.base is None for a in arrays)


@pytest.mark.parametrize("zipped", [False, True])
def test_wide_sparse_schema_and_repeated_row_buffer_moves(tmp_path, zipped):
    indices = list(range(0, 80, 3))
    rows = 1025
    payload = b"header\r\n" + b"".join(
        (";".join(str(row * 100 + column) for column in range(80)) + "\r\n").encode()
        for row in range(rows)
    )
    source = source_file(tmp_path, payload, zipped)
    arrays = _io.read_file(source, indices, ["i8"] * len(indices), ";")
    expected = np.arange(rows, dtype="i8") * 100
    for column, array in zip(indices, arrays):
        np.testing.assert_array_equal(array, expected + column)


@pytest.mark.parametrize("zipped", [False, True])
@pytest.mark.parametrize("nul", [b"", b"\0ignored,999", b"\0,999\0tail"])
def test_embedded_nul_retains_legacy_end_of_record_semantics(tmp_path, zipped, nul):
    payload = b"12,alpha" + nul + b"\n-3,b\n0,\n"
    source = source_file(tmp_path, payload, zipped)
    numbers, labels = _io.read_file(source, [0, 1], ["i8", "S8"], skip_rows=0)
    assert numbers.tolist() == [12, -3, 0]
    assert labels.tobytes() == b"alpha\0\0\0b\0\0\0\0\0\0\0" + b"\0" * 8


@pytest.mark.parametrize("zipped", [False, True])
def test_nul_before_selected_columns_preserves_missing_and_skipped_rows(tmp_path, zipped):
    source = source_file(tmp_path, b"1\0,2\n3,4\n", zipped)
    with pytest.raises(RuntimeError, match="found 1.*fields on row: 1"):
        _io.read_file(source, [0, 1], ["i8", "i8"], skip_rows=0)
    (values,) = _io.read_file(source, [1], ["i8"], skip_rows=0)
    assert values.tolist() == [4]


@pytest.mark.parametrize("zipped", [False, True])
def test_empty_selected_fields_at_final_delimiter_and_line_boundary(tmp_path, zipped):
    prefix = b"x" * (64 * 1024 - 4)
    payload = prefix + b",1,\n" + b"short,2,\r\nlast,3,"
    source = source_file(tmp_path, payload, zipped)
    values, labels = _io.read_file(source, [1, 2], ["i8", "S3"], skip_rows=0)
    assert values.tolist() == [1, 2, 3]
    assert labels.tobytes() == b"\0" * 9


@pytest.mark.parametrize("zipped", [False, True])
def test_conversion_plan_is_local_to_each_concurrent_read(tmp_path, zipped):
    source = source_file(tmp_path, b"1,234;true;12.5;xy\n-2,345;False;invalid;z\n", zipped)

    def read(index):
        if index % 2:
            ints, strings = _io.read_file(source, [0, 3], ["i8", "S4"], ";", 0)
            assert ints.tolist() == [1234, -2345]
            assert strings.tobytes() == b"xy\0\0z\0\0\0"
        else:
            booleans, floats = _io.read_file(source, [1, 2], ["i1", "f8"], ";", 0)
            assert booleans.tolist() == [1, 0]
            np.testing.assert_allclose(floats, [12.5, np.nan], rtol=1e-7)

    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(read, range(32)))
