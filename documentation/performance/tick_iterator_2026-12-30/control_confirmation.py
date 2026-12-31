"""The predeclared, once-only SP-05 one-ID ring control investigation."""
from __future__ import annotations

import argparse
import json
import statistics
import time
from pathlib import Path

from benchmark import digest, supervise, write


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[3])
    parser.add_argument("--evidence", type=Path, required=True)
    args = parser.parse_args()
    initial = json.loads((args.evidence / "plan.json").read_text())
    assert digest(Path(__file__).with_name("benchmark.py")) == initial["harness_sha256"]
    spec = json.loads((args.evidence / "input-1.json").read_text())
    assert digest(args.evidence / "input-1.bin") == spec["sha256"]
    jobs = [dict(variant=variant, pair=pair, job=f"confirmation-ring-1-{pair}-{variant}")
            for pair in range(20)
            for variant in (["before", "after"] if pair % 2 == 0 else ["after", "before"])]
    plan = dict(reason="retained one-ID ring CPU/replay regression", jobs=jobs,
                original_plan_sha256=digest(args.evidence / "plan.json"), input_sha256=spec["sha256"],
                harness_sha256=initial["harness_sha256"], confirmation_sha256=digest(Path(__file__)),
                worker_timeout_seconds=60, rss_ceiling_bytes=512 * 1024**2, campaign_timeout_seconds=300)
    write(args.evidence / "confirmation-plan.json", plan)
    started = time.monotonic()
    records, progress = [], []
    for job in jobs:
        command = [str(args.evidence / job["variant"] / "python"), str(Path(__file__).with_name("benchmark.py")),
                   "worker", "--repo", str(args.repo), "--evidence", str(args.evidence), "--job", job["job"],
                   "--variant", job["variant"], "--api", "ring", "--ids", "1", "--pair", str(job["pair"])]
        progress.append(dict(job=job["job"], **supervise(command, args.repo, args.evidence / f"{job['job']}.log", started=started)))
        records.append(json.loads((args.evidence / f"{job['job']}.json").read_text()))
        print(job["job"], flush=True)
    for pair in range(20):
        values = [r for r in records if r["pair"] == pair]
        assert len(values) == 2 and values[0]["snapshot"] == values[1]["snapshot"]
        assert all(r["input_sha256"] == spec["sha256"] for r in values)
    summary = {}
    for variant in ["before", "after"]:
        values = [r for r in records if r["variant"] == variant]
        summary[variant] = {}
        for metric in ["complete_seconds", "replay_seconds", "complete_cpu_seconds", "replay_cpu_seconds",
                       "complete_events_per_second", "replay_events_per_second", "peak_rss_bytes"]:
            samples = [r[metric] for r in values]
            summary[variant][metric] = dict(median=statistics.median(samples), minimum=min(samples), maximum=max(samples))
        summary[variant]["batch_queue_age"] = {key: statistics.median(r["batch_queue_age"][key] for r in values)
                                               for key in ["median_ns", "p99_ns", "maximum_ns"]}
    assert digest(Path(__file__).with_name("benchmark.py")) == initial["harness_sha256"]
    write(args.evidence / "confirmation-results.json", dict(status="completed", workers=len(records),
          exact_snapshot_parity=True, elapsed_seconds=time.monotonic() - started,
          summary=summary, records=records, watchdog=progress))


if __name__ == "__main__":
    main()
