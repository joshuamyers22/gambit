Evidence for capture-local source inspection deduplication.

Raw archive: all 60 worker records and nine Arrow frames per worker, source snapshots,
source-inspection diagnostics, initial timestamp-comparison preflight, and logs.
Native libraries are omitted; their digests are recorded in identity-before.json.
Baseline and candidate differ only in execution_identity.py and strategy.py.

Reproduction requires the recorded Gambit environment and original AAPL input.
Scripts retain the local repository path. Use a fresh evidence directory, place the
baseline/candidate package snapshots there, supply matching native libraries, copy
plan.json and scripts, then run screen.py with the repository virtualenv. Analyze
only after complete.json exists. analyze.py also verifies the candidate source in
the repository; it deliberately fails after unrelated production edits.

The 30-pair campaign excludes the separately retained two-worker preflight, whose
comparison mistakenly included per-run captured_at. The campaign compares all other
provenance fields, including the exact run fingerprint and execution manifest.
No performance observations were selectively dropped from the campaign.
