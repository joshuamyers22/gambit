"""The bundled example factory must select its own data independently of CWD."""
from __future__ import annotations

import errno
import importlib.util
from pathlib import Path

import pytest

import gambit
from gambit.backtest_result import _FRAME_NAMES

pytestmark = pytest.mark.integration
HELPER = Path(__file__).resolve().parents[1] / "examples/notebooks/build_example_strategy.py"


@pytest.fixture
def example_module():
    spec = importlib.util.spec_from_file_location("example_input_regression", HELPER)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_factory_from_unrelated_directory_ignores_shadow_input(example_module, tmp_path, monkeypatch):
    expected = example_module.build_example_strategy().run()
    (tmp_path / "AAPL.csv.gz").write_bytes(b"misleading unrelated input")
    monkeypatch.chdir(tmp_path)

    def reject_search(*_args):
        raise AssertionError("recursive example discovery is forbidden")

    monkeypatch.setattr(gambit, "find_in_subdir", reject_search)
    actual = example_module.build_example_strategy().run()
    assert actual.trades.height == 20
    for name in _FRAME_NAMES:
        assert getattr(actual, name).equals(getattr(expected, name)), name


@pytest.mark.parametrize("path_kind", ["absent", "directory"])
def test_missing_bundled_file_identifies_path_without_fallback(example_module, tmp_path, monkeypatch, path_kind):
    helper = tmp_path / "relocated/build_example_strategy.py"
    intended = helper.parent / "data/AAPL.csv.gz"
    if path_kind == "directory":
        intended.mkdir(parents=True)
    monkeypatch.setattr(example_module, "__file__", str(helper))
    (tmp_path / "AAPL.csv.gz").write_bytes(b"must not be used as a fallback")
    monkeypatch.chdir(tmp_path)

    def reject_search(*_args):
        raise AssertionError("missing bundled input must not trigger discovery")

    monkeypatch.setattr(gambit, "find_in_subdir", reject_search)
    with pytest.raises(FileNotFoundError) as caught:
        example_module.build_example_strategy()
    assert caught.value.errno == errno.ENOENT
    assert caught.value.filename == str(intended)
    assert "Bundled AAPL example input" in str(caught.value)
