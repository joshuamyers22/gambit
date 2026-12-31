import hashlib
import json
from dataclasses import dataclass

import pytest

from gambit import execution_identity
from gambit.execution_identity import describe_component
from gambit.risk import MaxOrderQuantity


def test_declared_policy_parameters_are_deterministic_and_distinguishable():
    first = describe_component(MaxOrderQuantity(1))
    assert first == describe_component(MaxOrderQuantity(1))
    assert first != describe_component(MaxOrderQuantity(2))
    assert first["description"]["parameters"]["maximum"] == 1
    assert first["unresolved"]  # source is not a transitive dependency closure


def test_callbacks_and_opaque_state_are_not_claimed_reproducible():
    def callback():
        return 1

    manifest = describe_component(callback)
    assert "component.state" in manifest["unresolved"]
    assert "source_sha256" in manifest["description"]

    class Opaque:
        def __repr__(self):
            raise AssertionError("repr must not run")

    assert describe_component(Opaque())["unresolved"]


def test_cycles_nonfinite_values_and_large_containers_are_bounded():
    cycle = []
    cycle.append(cycle)
    for value in (cycle, float("nan"), list(range(1001))):
        result = describe_component(value)
        assert result["unresolved"]
        json.dumps(result, allow_nan=False)


def test_mutable_dataclass_snapshot_is_detached():
    @dataclass
    class Policy:
        limits: list[int]

    policy = Policy([1])
    first = describe_component(policy)
    policy.limits.append(2)
    assert first["description"]["parameters"] == {"limits": [1]}
    assert first != describe_component(policy)


def test_repeated_implementation_keeps_distinct_parameters(monkeypatch):
    calls = []

    def getsource(target):
        calls.append(target)
        return "policy source"

    monkeypatch.setattr(execution_identity.inspect, "getsource", getsource)
    manifest = describe_component([MaxOrderQuantity(1), MaxOrderQuantity(2)])
    assert calls == [MaxOrderQuantity]
    descriptions = manifest["description"]
    assert [item["parameters"]["maximum"] for item in descriptions] == [1, 2]
    assert all(item["source_sha256"] == hashlib.sha256(b"policy source").hexdigest() for item in descriptions)
    assert manifest["unresolved"] == ["component[0].external_dependencies", "component[1].external_dependencies"]


@pytest.mark.parametrize("error", [OSError, TypeError])
def test_unavailable_source_keeps_each_unresolved_path_and_retries_next_call(monkeypatch, error):
    calls = []

    def unavailable(target):
        calls.append(target)
        raise error("unavailable")

    monkeypatch.setattr(execution_identity.inspect, "getsource", unavailable)
    for attempt in (1, 2):
        manifest = describe_component([MaxOrderQuantity(1), MaxOrderQuantity(2)])
        assert len(calls) == attempt
        assert manifest["unresolved"] == [
            "component[0].external_dependencies", "component[0].source",
            "component[1].external_dependencies", "component[1].source",
        ]
    monkeypatch.setattr(execution_identity.inspect, "getsource", lambda target: "now available")
    assert "source_sha256" in describe_component(MaxOrderQuantity(1))["description"]


def test_unexpected_source_errors_propagate(monkeypatch):
    def broken(target):
        raise RuntimeError("inspection failure")

    monkeypatch.setattr(execution_identity.inspect, "getsource", broken)
    with pytest.raises(RuntimeError, match="inspection failure"):
        describe_component(MaxOrderQuantity(1))


def test_source_cache_uses_identity_without_user_hash_or_equality(monkeypatch):
    class Meta(type):
        def __hash__(cls):
            raise AssertionError("hash hook")

        def __eq__(cls, other):
            raise AssertionError("equality hook")

    class First(metaclass=Meta):
        pass

    class Second(metaclass=Meta):
        pass

    # Equal display identities must not alias distinct implementations.
    Second.__qualname__ = First.__qualname__
    calls = []

    def getsource(target):
        calls.append(id(target))
        return "first" if target is First else "second"

    monkeypatch.setattr(execution_identity.inspect, "getsource", getsource)
    descriptions = describe_component([First, Second, First])["description"]
    assert calls == [id(First), id(Second)]
    assert descriptions[0] == descriptions[2]
    assert descriptions[0]["source_sha256"] != descriptions[1]["source_sha256"]
