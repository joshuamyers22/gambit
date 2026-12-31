# QP-01: reproducible strategy randomization — 2026-12-31

QP-01's requested first slice is implemented and verified locally. It declares
one strategy, null and statistic; runs bounded deterministic trials; and retains
complete replayable inputs, configuration, results and failures. Baseline:
`9f0ca9724bca55b8e7a8e68df34211d623353eff`. Implementation ownership is under the
owner's task authority. The predeclared [verification contract](qp01_randomization_2026-12-31/verification.md)
records assumptions, acceptance cases, bounds and stopping rules.

## Declared experiment

`LaggedSignReturnStrategy` takes the previous simple return's sign, divided by
the total number of declared assets. Every declared block starts flat and ends
with liquidation. Each trial recomputes positions and entry, flip and liquidation
turnover costs. Its one-sided statistic is arithmetic mean net simple period
return. This is an owned return-rule rerun; fitting arbitrary strategies and
running the general order/account engine are outside this slice.

The null makes whole cross-asset return rows exchangeable within predeclared
contiguous blocks, conditional on the fixed clock and constant block eligibility.
Uniform independent block permutations preserve contemporaneous cross-asset
dependence. Blocks and eligibility require explicit availability by block start;
returns must be available exactly at their original interval closes. The observed
rule uses only prior available returns. These checks do not prove exchangeability
or exogeneity for real data. A domain owner must justify both, keep a held-out
evaluation untouched, and review any real-strategy interpretation.

Exact mode enumerates the complete product permutation group, including identity
and multiplicity for repeated values. Monte Carlo draws uniformly with replacement,
including possible identity. Each trial uses its own PCG64 generator and a seed
derived from the master seed, input/strategy/null identities and stable trial ID.
Worker count and extending the trial budget leave earlier seeds and paths intact;
Python and NumPy global random states are untouched.

Ties count as exceedances. Complete runs report `(1 + exceedances) / (1 + B)`;
in exact mode this is the full-group proportion. The random-permutation identity
correction and group requirement are consistent with
[Hemerik and Goeman, Exact testing with random permutations](https://pmc.ncbi.nlm.nih.gov/articles/PMC6405018/).
Monte Carlo output separately reports a conservative 95% Hoeffding bound on the
null tail probability, with radius `sqrt(log(40)/(2*B))`. No p-value or uncertainty
bound is reported after any planned trial fails, is cancelled or remains unstarted.
No strategy-family or selection correction is supplied; that is QP-02.

## Execution and retained evidence

`ResearchExecutionLimits` and a shared POSIX worker supervisor bound the number
of jobs and workers, in-flight work, worker startup, per-job/total deadlines,
sampled aggregate owned-worker RSS and termination grace. `Optimizer.run(limits=...)`
opts finite, non-adaptive searches into the same supervisor and snapshots their
suggestions. Existing optimizer defaults are preserved. Workers use separate
sessions, and cleanup only signals the owned workers/process groups.

RSS sampling is an execution limit with possible transient overshoot. It is not
a kernel allocation cap or a security sandbox. Parent serialization, trusted
source iteration and initial startup pickling are outside the preemptible job
boundary. Cancellation response includes polling, the one-second process
inspection timeout and bounded cleanup. Inputs have explicit row/asset/byte
budgets; scratch/import estimates are checked before launching workers.

Each result inventories observed and every planned null trial, with ID, seed,
status, statistic and transformation/path identities when completed, or bounded
structured error details otherwise. Source and input fingerprints are checked
before and after execution. Design, full configuration, environment/execution
and complete results have separate SHA-256 identities.

`RandomizationResult.save/load` uses a version-1, exclusively and atomically
published evidence bundle: canonical/checksummed JSON and seven bounded numeric
NPY snapshots in a ZIP_STORED container. Loading rejects malformed schemas,
duplicate keys/members, unknown members, compression/encryption, pickle/object
arrays, oversized or inconsistent headers, changed hashes and inconsistent trial
inventories/summaries. It never extracts archive paths or executes models. Hashes
establish integrity, not author authentication or independent re-execution.

See the [user guide](../source/strategy_randomization.rst),
[owned offline example](../../examples/research/strategy_randomization.py) and
[retained bundle](qp01_randomization_2026-12-31/example.qp01).

## Verification

| Check | Result |
| --- | --- |
| macOS arm64 Python 3.10, full suite | 2,667 passed, 26 optional skips; 86% aggregate coverage; required component floors pass |
| macOS Python 3.11 and 3.12, QP-01 plus public API | 59 passed on each |
| Linux x86_64 Python 3.12.14, QP-01 plus public API | 59 passed; NumPy 2.5.2, Polars 1.44.1 compatibility runtime |
| Built macOS cp310 wheel, QP-01 plus public API | 59 passed; imported outside checkout from extracted wheel |
| Full and explicit new-module mypy; Ruff | Pass |
| Strict Sphinx, notebook cleanliness, native warning check, frozen lock check | Pass |
| Existing financial mutation gate | 10/10 mutations killed |
| Wheel/sdist, Twine, release artifact verifier | Pass; all five changed/new package modules match current source bytes |

Independent tiny-case tests enumerate three rows `(0.1, 0.2, -0.1)` with zero
cost: two of six group statistics meet/exceed the observation, giving exact
`p = 1/3`. Other checks cover entry/flip/terminal costs, repeated-value
multiplicity, product blocks, singleton groups, synchronous assets, eligibility,
prefix causality, seed/prefix/worker equality and global RNG isolation.

Fault tests run actual worker exceptions, process exits, hangs, RSS excess and
active cancellation in disposable bounded children, preserving every planned job
and checking cleanup. Persistence checks cover completed, cancelled and numerically
failed runs, input/result mutation, corrupt inventories and arrays, forged large
headers and interrupted atomic publication. Bounded optimizer regression tests
cover detached suggestions, malformed callback returns and prior-run failures.

The synthetic example uses two assets, two six-row blocks, one basis point costs,
master seed `20261231`, 99 null trials and two workers. All 100 outcomes completed:
one null exceedance, corrected `p = 0.02`, tail bound `[0, 0.14659534812902777]`.
The same input/design/results identities were obtained from macOS source, the
built wheel and Linux. This deliberately synthetic fixture demonstrates the
method and reproducibility; it is not evidence of a traded strategy's significance.

| Identity | SHA-256 |
| --- | --- |
| Input | `fdec4db66612fd89087d7910ec40ec410b0bfdb6ac7fd123adbbd3b333433c66` |
| Design | `1e9adb3e28b8af4825ab913ae9fae991b0ce2ba489fe2997038f6042c1ed0b98` |
| Results | `3ab4ac56383fd70bcb8421e1dc6650f57f0b46576938ea909ea10d958d1b51d7` |

Linux checks built the actual package in a disposable local amd64 container under
emulation, using the retained [script](qp01_randomization_2026-12-31/linux-checks.sh).
The initial default Polars runtime hit an emulation CPU instruction failure; the
maintained compatibility runtime resolved it. A subsequent snapshot omitted
`version.txt`, causing one public version test to fail; including that existing
file resolved the harness failure. Both initial logs are retained. No production
dependency or test expectation was changed to pass these checks. This is local
platform evidence, not a hosted CI or portable release qualification claim.

The 14 deferred stabilization files' original content is preserved. FEATURE_STATUS
has only the additional QP-01 feature row on top of that content; the other 13
files remain byte-identical to their pre-task snapshots. See
[preservation verification](qp01_randomization_2026-12-31/preservation.json).
Stabilization remains deferred as requested. Existing uncommitted tooling/dependency
changes are not part of QP-01's implementation.

The [evidence manifest](qp01_randomization_2026-12-31/manifest.json) records retained
log/bundle/script hashes, final implementation identities and artifact hashes.
QP-01's requested first slice is complete. QP-02's declared-family correction is
the next default research item; real-strategy null review and production/release
promotion remain separate gates.
