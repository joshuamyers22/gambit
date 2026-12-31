"""Real bounded-worker faults; no timing/memory failures are silently omitted."""

from __future__ import annotations

import multiprocessing as mp
import os
import threading
import time

import pytest

from gambit import Optimizer, ResearchExecutionLimits
from gambit.research_workers import run_research_tasks

pytestmark = pytest.mark.integration


def square(value):
    return value * value


def fail_on_one(value):
    if value == 1:
        raise ValueError("declared trial failure")
    return value * value


def hang(value):
    time.sleep(20)
    return value


def exit_worker(value):
    os._exit(23)


def memory_worker(value):
    data = bytearray(256 * 1024**2)
    data[::4096] = b"x" * len(data[::4096])
    time.sleep(10)
    return value + data[0]


def cost(suggestion):
    return float(suggestion["x"] ** 2), {"value": float(suggestion["x"])}


def malformed_cost(suggestion):
    return 1.


def test_worker_count_is_bounded_and_results_keep_declared_order():
    result = run_research_tasks(square, range(6), workers=3, max_pending_tasks=1,
                                limits=ResearchExecutionLimits(total_seconds=10))
    assert [r.index for r in result] == list(range(6))
    assert [r.value for r in result] == [0, 1, 4, 9, 16, 25]
    assert all(r.status == "completed" for r in result)


def test_worker_exception_is_retained_and_other_declared_trials_continue():
    result = run_research_tasks(fail_on_one, range(4), workers=2, limits=ResearchExecutionLimits(total_seconds=10))
    assert [r.index for r in result] == [0, 1, 2, 3]
    assert result[1].status == "failed" and result[1].error_type == "ValueError"
    assert result[1].message == "declared trial failure"
    assert [result[i].value for i in (0, 2, 3)] == [0, 4, 9]


@pytest.mark.parametrize("function,limits,error", [
    (hang, ResearchExecutionLimits(task_seconds=.1, total_seconds=5), "TaskTimeout"),
    (hang, ResearchExecutionLimits(task_seconds=5, total_seconds=.5), "TotalTimeout"),
    (exit_worker, ResearchExecutionLimits(total_seconds=5), "WorkerExited"),
    (memory_worker, ResearchExecutionLimits(task_seconds=5, total_seconds=5, memory_bytes=128*1024**2), "MemoryLimit"),
])
def test_real_hang_exit_and_rss_excess_stop_and_preserve_all_jobs(function, limits, error):
    before = {p.pid for p in mp.active_children()}
    started = time.monotonic()
    result = run_research_tasks(function, range(3), workers=1, limits=limits)
    assert time.monotonic() - started < 8
    assert len(result) == 3 and [r.index for r in result] == [0, 1, 2]
    assert all(r.value is None for r in result)
    assert any(r.error_type == error for r in result)
    assert not ({p.pid for p in mp.active_children()} - before)


def test_running_cancellation_is_bounded_and_unstarted_jobs_are_retained():
    event = threading.Event()
    timer = threading.Timer(.5, event.set)
    timer.start()
    try:
        started = time.monotonic()
        result = run_research_tasks(hang, range(5), workers=2,
                                    limits=ResearchExecutionLimits(total_seconds=10), cancel_event=event)
        assert time.monotonic() - started < 4
        assert len(result) == 5 and all(r.error_type == "Cancelled" for r in result)
        assert any(r.status == "not_run" for r in result)
    finally:
        timer.cancel()


def test_task_source_cap_and_invalid_limits_fail_before_startup():
    with pytest.raises(ValueError, match="max_tasks"):
        run_research_tasks(square, range(3), limits=ResearchExecutionLimits(max_tasks=2))
    for kwargs in ({"task_seconds": True}, {"total_seconds": float("inf")}, {"max_tasks": 0}, {"memory_bytes": False}):
        with pytest.raises(ValueError):
            ResearchExecutionLimits(**kwargs)


def test_optimizer_reuses_bounded_workers_and_snapshots_finite_suggestions():
    def suggestions():
        value = {"x": 0}
        for index in range(3):
            value["x"] = index
            yield value

    optimizer = Optimizer("bounded", suggestions(), cost, max_processes=2, max_pending_tasks=2)
    optimizer.run(limits=ResearchExecutionLimits(total_seconds=10))
    assert not optimizer.failures
    assert [e.cost for e in optimizer.experiments] == [0., 1., 4.]
    assert [e.suggestion["x"] for e in optimizer.experiments] == [0, 1, 2]


def test_bounded_optimizer_retains_invalid_callback_results_and_old_failures_do_not_rethrow():
    optimizer = Optimizer("bounded failures", iter([{"x": 1}]), malformed_cost, max_processes=1)
    limits = ResearchExecutionLimits(total_seconds=10)
    optimizer.run(limits=limits)
    assert len(optimizer.failures) == 1 and optimizer.failures[0].error_type == "TypeError"
    optimizer.generator = iter([{"x": 2}])
    optimizer.cost_func = cost
    optimizer.run(raise_on_error=True, limits=limits)
    assert optimizer.experiments[-1].cost == 4. and len(optimizer.failures) == 1
