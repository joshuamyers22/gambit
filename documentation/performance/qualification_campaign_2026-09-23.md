# Candidate review and qualification campaign, 2026-09-23

**Disposition: all 200 trials completed and passed the numerical timing/resource
gate; statistical qualification remains inconclusive because full-harness times
are serially correlated.** All eight Docker containers were paused with explicit
user authorization and restored afterward. No production promotion or independent
Joshua Myers signoff is claimed.

## Candidate review and validation

Requested candidate `bb069b8c93bccd7e83d867bae9e2a65a827dfc89` was clean and
reviewed against release-tested `126451b`. Its fixed integer-only batch protocol
retains immediate entry/completion flushes. Independent 20 ms parent RSS sampling
preserves worker high-water checks. Ordinary `acceptance-v1` retains watchdogs,
hashes, accounting verification and compulsory timers while excluding optional
per-batch stage clocks. Timing boundaries and thresholds are unchanged.

The [instrumentation decision](probe_overhead_2026-09-23.md) applies the contract's
diagnostic-separation fallback; it does not establish numerical overhead ≤1%.
The candidate runbook predates that explicit profile decision. Integrate the
updated runbook and disposition documents before promotion. The legacy
`compare_pairs` screening helper also does not enforce profile equality; this
campaign uses `summarize`, which rejects diagnostic, mixed and unmarked profiles.

The [original release run](https://github.com/joshuamyers22/gambit/actions/runs/35873892264)
failed on Linux Python 3.11 and 3.12. The new injected-hang test inherited the
pytest/coverage parent's RSS high-water and hit the unchanged 512 MiB guard
before reaching the injected hang. Correction
`4e3282a2d34a878bed83a4b5c38e448f017ec971` changes only that test to launch a small
standalone supervisor controller, matching the CLI. Replay/runtime sources and
native binaries are identical to `bb069b8`; the original failure is retained.
Both candidate branches were pushed for exact-commit validation.

Validation on `4e3282a`:

- **2,295 local tests passed**, plus lock, lint, type, policy coverage, financial
  mutation, native warning, documentation, notebook cleanliness and package checks.
- [Release CI](https://github.com/joshuamyers22/gambit/actions/runs/35880383714):
  **26 successful jobs**, including Linux/macOS Python 3.10–3.12,
  ASan/UBSan/TSan, fuzzing and isolated installation checks. Both publication jobs
  were skipped. Nine verified wheels and one source distribution were retained.
- Clean source and native identity were preserved. Native SHA-256 remains
  `9bb6074a0149a302edd4a1f8ab3063f3ae830b15418342738dcacfde450ffb39`.
- Prior full-primary and dense acceptance-profile canonical validation remains
  applicable to identical runtime sources. It is not a replacement for 200 trials
  or a new independent full-volume oracle run.

Local validation also retained a sandbox DNS build failure and successful
dependency-download retry. A validation-wrapper glob initially included
`dist/.gitignore`; the corrected wheel/sdist-only Twine check passed. Neither
was a package/runtime defect or silently discarded failure.

## Earlier interrupted attempt (retained separately)

The declared design was four sessions of 50 full primary trials, each preceded
by a contemporaneous five-minute quiet interval. Every trial used the exact
reference host/build, legacy input, `acceptance-v1`, no diagnostic options, and
946,944,000 canonical records. All power and thermal observations were retained.

Quiet-period process inspection identified Docker VM activity. Further inspection
found an active Gambit fuzz container, Airflow services and database containers.
The attempt was interrupted while requesting disposition of those other
workloads. It retains **111 successful trials plus one interrupted trial**; it
must not be pooled into a later campaign or completed selectively to obtain a
passing count. Worker shutdown completed in 0.039 seconds without forced kill.

| Retained successful observations only | Value |
|---|---:|
| Completed / required trials | 111 / 200 |
| Execution observations above 5 seconds | 0 |
| Maximum execution | 4.110055157 s |
| Harness observations above 75 seconds | 0 |
| Maximum harness | 56.514403625 s |
| Maximum process RSS | 224.6875 MiB |

These descriptive values are **not qualified percentiles or a passing campaign**.
The stopped attempt has a failed/interrupted row, insufficient observations and
unresolved background conditions. Fresh processes and session IDs do not prove
independence. The subsequent campaign below uses a separate output directory and
all 200 fresh trials, followed by the declared correlation review.

## Completed isolated campaign

After explicit user authorization, all eight running Docker containers were
paused. The fresh campaign ran from **2026-09-24 00:21:32 to 03:43:34 UTC**
(September 23, 20:21–23:43 Indianapolis time), including four separately observed
quiet intervals of at least five minutes. The total reservation lasted about
3 hours 22 minutes. The earlier attempt contributed no trials to this campaign.

Exactly **200/200 trials succeeded**, in four sessions of 50, processing
**189,388,800,000 records**. Every trial used the same clean `4e3282a` source,
attested native binary, approved reference host, default chunk, legacy input and
`acceptance-v1` profile. Input/result hashes, order/fill counts and ledger checks
matched. No failed, slow or early trials were removed, and no extra trials were
appended. The raw-data audit independently recomputed counts and nearest-rank
quantiles and checked every worker report, identity, profile and condition record.

| Metric, 200 trials | p50 | p95 | p99 (descriptive) | Maximum | Target misses |
|---|---:|---:|---:|---:|---:|
| Prepared-chunk execution, seconds | 3.959986 | 3.996867 | 4.004625 | 4.006699 | 0 above 5 s |
| Full harness, seconds | 54.196404 | 54.484635 | 54.521962 | 54.669774 | 0 above 75 s |
| Peak process RSS, MiB | 182.984375 | 188.078125 | 193.781250 | 198.531250 | 0 above 512 MiB |

Every execution also remained below 7.5 seconds and every harness below 90
seconds. The unmodified aggregate reports `timing_gate: pass` with no admission
ineligibility reasons. This is the **numerical** result, not the final confidence
or promotion decision. p99 remains descriptive; p99.9 is not qualified.

Docker state was checked **422 times**, including before and after every trial;
all checks passed. AC power, low-power mode off and no recorded thermal/performance
warnings were observed throughout. Desktop/screen-sharing activity was retained
in the quiet-period CPU samples. On completion, all eight original container IDs
were verified running and unpaused, matching their original states. No container
was deleted, recreated or left paused.

## Dependence review and statistical disposition

The predeclared analysis centers each session separately and computes lags 1–10
without inventing adjacency across session boundaries. Execution lag-1 correlation
is **0.0079**; full-harness lag-1 correlation is **0.7074**, remaining **0.4069**
at lag 10. All four sessions show positive full-harness slopes, respectively
0.01597, 0.00902, 0.00947 and 0.00983 seconds per trial. Their causes are not
established by these observations.

The strong persistent harness dependence means the contract's independent-trial
assumption is not credible for a joint confidence claim from this campaign.
**Statistical qualification is inconclusive; remain experimental.** Low execution
lag-1 correlation does not by itself prove independence. The conditional binomial
calculation in the raw audit is arithmetic under an independence assumption, not
an unconditional confidence guarantee. No detrending, thinning, overhead
subtraction or selective additions are used to convert this result into a pass.

![Trial order shows full-harness drift within each session](qualification_campaign_2026-09-23/isolated-campaign/trial-order.png)

The plot uses expanded vertical scales to expose variation; the numerical budget
comparison is in the table above. Quiet intervals are omitted from its x-axis.

## Evidence and next action

The [compact evidence bundle](qualification_campaign_2026-09-23/README.md) retains
source/test patches, both CI results, local logs, fixed campaign/analysis scripts,
both complete sets of raw observations, Docker pause/restoration records,
correlation review, arithmetic audit and checksums. Full release artifacts and raw
files are at:
`/Users/jkm0607/Projects/gambit-evidence/lat09-qualification-2026-09-23`.

Next, review the harness drift/dependence and agree on a predeclared independence
design before any further fixed qualification campaign. Joshua Myers's independent
release review, representative production quote/trade semantics and final owner
promotion disposition remain open. The original ring, legacy input default and
experimental maturity remain. The requested 200-trial campaign and container
restoration are complete.
