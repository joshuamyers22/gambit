"""Recompute exclusive native sample counts from the retained call graphs."""

import collections
import json
import re
import statistics
import sys
from pathlib import Path


def parse_sample(path):
    text = path.read_text()
    graph = text.split("Call graph:\n", 1)[1].split("Total number in stack", 1)[0]
    nodes, stack = [], []
    thread = None
    for line in graph.splitlines():
        match = re.match(r"^([ +!:|]*)(\d+) (.*)$", line)
        if not match:
            if line.strip():
                raise ValueError(f"unparsed graph line: {line}")
            continue
        prefix, count, frame = match.groups()
        if frame.startswith("Thread_"):
            thread = frame
        node = dict(depth=len(prefix), inclusive=int(count), children=0, frame=frame, thread=thread)
        while stack and stack[-1]["depth"] >= node["depth"]:
            stack.pop()
        if stack:
            stack[-1]["children"] += node["inclusive"]
        stack.append(node)
        nodes.append(node)
    leaves = collections.Counter()
    by_source = collections.Counter()
    main_count = 0
    main_leaf_total = 0
    native_leaf_total = 0
    native_frames = []
    for node in nodes:
        exclusive = node["inclusive"] - node["children"]
        assert exclusive >= 0, node
        symbol = node["frame"].split(" + ", 1)[0]
        leaves[symbol] += exclusive
        if node["frame"].startswith("Thread_") and "com.apple.main-thread" in node["frame"]:
            main_count += node["inclusive"]
        if "com.apple.main-thread" in node["thread"]:
            main_leaf_total += exclusive
            if symbol.startswith("(anonymous namespace)::TopOfBookBacktester::"):
                native_leaf_total += exclusive
                location = re.search(r"top_of_book_backtest.cpp:(\d+)$", node["frame"])
                if location:
                    by_source[int(location[1])] += exclusive
                native_frames.append(dict(frame=node["frame"], inclusive=node["inclusive"], exclusive=exclusive))
    assert main_count == main_leaf_total
    # Independently compare exclusive graph counts with sample's collapsed table.
    table = text.split("Sort by top of stack, same collapsed (when >= 5):\n", 1)[1].split("Binary Images:", 1)[0]
    compared = 0
    for line in table.splitlines():
        match = re.match(r"^\s+(.+?)\s{2,}(\d+)\s*$", line)
        if match:
            symbol, count = match.groups()
            assert leaves[symbol] == int(count), (symbol, leaves[symbol], count)
            compared += 1
    assert compared > 0
    return dict(all_nodes=nodes, main_thread_samples=main_count, native_exclusive_samples=native_leaf_total,
                native_fraction_of_main_thread_observations=native_leaf_total / main_count,
                native_symbol_exclusive_samples={symbol: count for symbol, count in leaves.items()
                                                 if symbol.startswith("(anonymous namespace)::TopOfBookBacktester::")
                                                 and count},
                native_source_line_exclusive_samples=dict(sorted(by_source.items())),
                native_frames=native_frames, collapsed_table_entries_verified=compared,
                top_leaves=[dict(symbol=symbol, samples=count) for symbol, count in leaves.most_common(12)],
                warning="source line 136 merges all inlined process/queue/rebalance instructions; no precise subdivision")


def main():
    root = Path(sys.argv[1])
    output = Path(sys.argv[2])
    dense = json.loads((root / "dense-prepared/worker-result.json").read_text())
    ready = json.loads((root / "dense-prepared/ready.json").read_text())
    sparse = json.loads((root / "sparse-full/trial/worker-result.json").read_text())
    assert dense["status"] == "ok"
    assert dense["controls"] == ready["controls"]
    assert dense["every_replay_controls_matched"] and dense["input_unchanged"]
    assert sparse["status"] == "ledger_reconciled"
    assert ready["identity"]["native_extension_sha256"] == sparse["identity"]["native_extension_sha256"]
    result = dict(diagnostic_only=True, native_extension_sha256=sparse["identity"]["native_extension_sha256"],
                  sparse=parse_sample(root / "sparse-full/sample.txt"),
                  dense=parse_sample(root / "dense-prepared/sample.txt"),
                  sparse_timing=sparse["timing"], sparse_controls=sparse["controls"],
                  dense_completed_replays=dense["completed_replays"], dense_processed_records=dense["processed_records"],
                  dense_controls=dense["controls"], dense_peak_rss_bytes=dense["peak_rss_bytes"],
                  dense_median_diagnostic_seconds={key: statistics.median(r[key] for r in dense["repetitions"]) / 1e9
                                                   for key in dense["repetitions"][0]})
    with output.open("x") as stream:
        json.dump(result, stream, indent=2, sort_keys=True)
        stream.write("\n")


if __name__ == "__main__":
    main()
