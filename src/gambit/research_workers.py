"""Optional bounded POSIX workers shared by research runs and Optimizer.

Only owned worker processes are signalled. RSS is sampled, not an instantaneous
kernel allocation cap; this is execution supervision, not an untrusted-code sandbox.
"""

from __future__ import annotations

import math
import multiprocessing as mp
import os
import signal
import subprocess
import sys
import time
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class ResearchExecutionLimits:
    """Finite task/deadline/RSS limits for trusted, finite research jobs."""

    task_seconds: float = 5.0
    total_seconds: float = 60.0
    startup_seconds: float = 15.0
    memory_bytes: int = 512 * 1024**2
    max_tasks: int = 10001
    poll_seconds: float = 0.02
    termination_seconds: float = 0.2

    def __post_init__(self) -> None:
        for name in ("task_seconds", "total_seconds", "startup_seconds", "poll_seconds", "termination_seconds"):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value <= 0:
                raise ValueError(f"{name} must be positive and finite")
        for name in ("memory_bytes", "max_tasks"):
            value = getattr(self, name)
            if type(value) is not int or value <= 0:
                raise ValueError(f"{name} must be a positive integer")
        if self.max_tasks > 100001:
            raise ValueError("max_tasks cannot exceed 100001")
        if self.poll_seconds > 1 or self.termination_seconds > 5:
            raise ValueError("poll_seconds <= 1 and termination_seconds <= 5 are required")


@dataclass(frozen=True)
class ResearchTaskOutcome:
    """Stable input index and detached completion or failure for one task."""

    index: int
    status: str
    value: Any = None
    error_type: str | None = None
    message: str | None = None


def _worker_main(connection: Any, function: Callable[[Any], Any]) -> None:
    try:
        os.setsid()
        connection.send(("ready",))
        while True:
            task = connection.recv()
            if task is None:
                break
            index, value = task
            try:
                result = function(value)
                connection.send(("result", index, result, None, None))
            except Exception as error:
                connection.send(("result", index, None, type(error).__name__, str(error)[:512]))
    except (EOFError, BrokenPipeError):
        pass
    finally:
        connection.close()


def _rss_bytes(processes: list[Any]) -> int:
    pids = [str(p.pid) for p in processes if p.is_alive()]
    if not pids:
        return 0
    result = subprocess.run(["ps", "-o", "rss=", "-p", ",".join(pids)], capture_output=True,
                            text=True, timeout=1)
    if result.returncode not in (0, 1):
        raise RuntimeError("cannot inspect owned research-worker RSS")
    return sum(int(value) for value in result.stdout.split()) * 1024


def _signal_owned(process: Any, number: int) -> None:
    if process.pid is None or not process.is_alive():
        return
    try:
        if os.getpgid(process.pid) == process.pid:
            os.killpg(process.pid, number)
        else:
            os.kill(process.pid, number)
    except ProcessLookupError:
        pass


def _cleanup(states: list[dict[str, Any]], grace: float) -> None:
    for state in states:
        _signal_owned(state["process"], signal.SIGTERM)
    deadline = time.monotonic() + grace
    for state in states:
        state["process"].join(max(0, deadline - time.monotonic()))
    for state in states:
        _signal_owned(state["process"], signal.SIGKILL)
    for state in states:
        state["process"].join(1)
        state["connection"].close()
        if state["process"].is_alive():
            raise RuntimeError("research worker did not exit after SIGKILL")
        state["process"].close()


def run_research_tasks(
    function: Callable[[Any], Any],
    tasks: Iterable[Any],
    *,
    limits: ResearchExecutionLimits,
    workers: int = 1,
    max_pending_tasks: int | None = None,
    process_start_method: str = "spawn",
    cancel_event: Any = None,
    fail_fast: bool = False,
) -> tuple[ResearchTaskOutcome, ...]:
    """Run finite fixed jobs in persistent workers, retaining every planned index.

    The one-worker mode is also supervised in a child. Iterating the trusted task
    source and pickling startup arguments are outside the preemptible job boundary.
    No task retry or replacement is performed after resource/cancellation stops.
    """
    if sys.platform not in ("darwin", "linux"):
        raise OSError("bounded research workers currently support Linux and macOS")
    if not isinstance(limits, ResearchExecutionLimits):
        raise TypeError("limits must be ResearchExecutionLimits")
    if type(workers) is not int or not 1 <= workers <= 64:
        raise ValueError("workers must be an integer in [1,64]")
    if max_pending_tasks is not None and (type(max_pending_tasks) is not int or max_pending_tasks < 1):
        raise ValueError("max_pending_tasks must be a positive integer")
    if process_start_method not in mp.get_all_start_methods():
        raise ValueError("unsupported process_start_method")
    if cancel_event is not None and not callable(getattr(cancel_event, "is_set", None)):
        raise TypeError("cancel_event must provide is_set()")
    jobs: list[Any] = []
    for job in tasks:
        if len(jobs) >= limits.max_tasks:
            raise ValueError("research task count exceeds max_tasks")
        jobs.append(job)
    if not jobs:
        return ()
    outcomes: list[ResearchTaskOutcome | None] = [None] * len(jobs)
    if cancel_event is not None and cancel_event.is_set():
        return tuple(ResearchTaskOutcome(i, "not_run", error_type="Cancelled", message="cancelled before startup")
                     for i in range(len(jobs)))
    context: Any = mp.get_context(process_start_method)
    states: list[dict[str, Any]] = []
    next_job = 0
    completed = 0
    started = time.monotonic()
    stop_type: str | None = None
    stop_message = ""

    def assign(state: dict[str, Any]) -> None:
        nonlocal next_job
        if next_job < len(jobs):
            index = next_job
            next_job += 1
            state["connection"].send((index, jobs[index]))
            state["index"] = index
            state["task_started"] = time.monotonic()

    try:
        for _ in range(min(workers, max_pending_tasks or workers, len(jobs))):
            parent, child = context.Pipe()
            process = context.Process(target=_worker_main, args=(child, function))
            try:
                process.start()
            except Exception:
                parent.close()
                child.close()
                raise
            child.close()
            states.append({"process": process, "connection": parent, "index": None,
                           "ready": False, "started": time.monotonic(), "task_started": None})
        while completed < len(jobs):
            now = time.monotonic()
            if cancel_event is not None and cancel_event.is_set():
                stop_type, stop_message = "Cancelled", "caller cancelled the experiment"
                break
            if now - started > limits.total_seconds:
                stop_type, stop_message = "TotalTimeout", "experiment total deadline exceeded"
                break
            if _rss_bytes([state["process"] for state in states]) > limits.memory_bytes:
                stop_type, stop_message = "MemoryLimit", "aggregate owned-worker sampled RSS limit exceeded"
                break
            for state in states:
                connection = state["connection"]
                if connection.poll():
                    try:
                        message = connection.recv()
                    except EOFError:
                        stop_type, stop_message = "WorkerExited", "worker closed its result channel"
                        if state["index"] is not None:
                            index = state["index"]
                            outcomes[index] = ResearchTaskOutcome(index, "failed", error_type=stop_type, message=stop_message)
                        break
                    if message[0] == "ready":
                        state["ready"] = True
                        assign(state)
                    else:
                        _, index, value, error_type, error = message
                        if index != state["index"] or outcomes[index] is not None:
                            raise RuntimeError("research worker returned an unexpected task identity")
                        outcomes[index] = ResearchTaskOutcome(index, "completed" if error_type is None else "failed",
                                                              value, error_type, error)
                        completed += 1
                        state["index"] = None
                        state["task_started"] = None
                        if error_type is not None and fail_fast:
                            stop_type, stop_message = "FailFast", "stopped after a task exception"
                            break
                        assign(state)
                index = state["index"]
                if not state["process"].is_alive():
                    stop_type, stop_message = "WorkerExited", f"worker exit code {state['process'].exitcode}"
                    if index is not None:
                        outcomes[index] = ResearchTaskOutcome(index, "failed", error_type=stop_type, message=stop_message)
                    break
                if not state["ready"] and now - state["started"] > limits.startup_seconds:
                    stop_type, stop_message = "StartupTimeout", "worker startup deadline exceeded"
                    break
                if index is not None and time.monotonic() - state["task_started"] > limits.task_seconds:
                    outcomes[index] = ResearchTaskOutcome(index, "failed", error_type="TaskTimeout",
                                                          message="trial execution deadline exceeded")
                    stop_type, stop_message = "TaskTimeout", "stopped after trial execution deadline"
                    break
            if stop_type:
                break
            if completed < len(jobs):
                time.sleep(limits.poll_seconds)
    except KeyboardInterrupt:
        stop_type, stop_message = "Cancelled", "interrupted by caller"
    except Exception as error:
        stop_type, stop_message = type(error).__name__, str(error)[:512]
    finally:
        _cleanup(states, limits.termination_seconds)
    active = {state["index"] for state in states if state["index"] is not None}
    for index, outcome in enumerate(outcomes):
        if outcome is None:
            outcomes[index] = ResearchTaskOutcome(index, "cancelled" if index in active else "not_run",
                                                  error_type=stop_type or "Incomplete", message=stop_message)
    return tuple(outcome for outcome in outcomes if outcome is not None)
