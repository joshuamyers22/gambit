# Gambit Production Readiness Plan

## Baseline

- Review date: 2026-09-10
- Gambit baseline: `a76ddc7810440ae97d30f6d811bd487054b39fa4`
- Template baseline: [`production-project-template` at `e132c6e`](https://github.com/joshuamyers22/production-project-template/tree/e132c6e1f1844f1112d2aa69d5ca045422b8a5cd)
- Template material applied: `templates/IMPROVEMENT_PLAN.md`,
  `standards/PRODUCTION_REPOSITORY_STANDARD.md`, the Python data/quant
  archetype, the low-latency C++ archetype, and the release-readiness checklist.
- Scope reviewed: repository structure, Python/Cython/C++ source, tests,
  documentation, dependency/build metadata, and GitHub workflows.
- External capability survey: gs-quant and pysystemtrade source snapshots,
  retrieved on 2026-09-10; commit references, comparisons, and follow-up work
  are recorded in the external repository survey below.
- Additional capability survey: QuantPyLib source and selected tests reviewed
  on 2026-12-30 at `b380ac98c0f3e6e4d75b8c6eca6cebccb82e2c41`;
  QP-01–QP-09 and Milestone 7 below record the resulting improvement backlog.
- Speed survey: Python/C++ source, bounded profiles, and isolated prototypes
  reviewed on 2026-12-30; SP-01–SP-09 and Milestone 8 record optimization work.
  Diagnostic completion does not mean an optimization has been integrated.
- Additional native reference: `hangukquant/disruptor_cpp` at
  `09951cb30c0a259493f0680e923ca32f9e14b152`, reviewed 2026-12-30;
  DQ-01–DQ-03 below record conditional techniques, not a ring replacement.

This plan supersedes the embedded improvement table in
[`PRODUCTION_TEMPLATE_REVIEW_2026-09-06.md`](PRODUCTION_TEMPLATE_REVIEW_2026-09-06.md)
for open work. That report and
[`ADVERSARIAL_REVIEW_PLAN.md`](ADVERSARIAL_REVIEW_PLAN.md) remain historical
evidence; completed findings should not be reopened without a new reproduction.

## Target outcome

- **Current evidence:** the frozen lock, lint, mypy, 1,576 tests, 85% aggregate
  coverage, six focused coverage floors, native warning checks, strict Sphinx
  build, notebook cleanliness, and local wheel/sdist inspection pass at the
  Gambit baseline. CI uses read-only permissions, pinned actions, a supported
  Python/OS matrix, native sanitizers, and same-commit release gating.
- **Desired measurable state:** a clean checkout can reproduce every supported
  check and artifact from declared inputs; supported financial behavior passes
  independent acceptance evidence; hostile inputs fail closed; release artifacts
  have complete dependency/native provenance, checksums, and an SBOM; and a
  TestPyPI-to-PyPI release drill succeeds with documented rollback and support.
- **Constraints and behaviors that must not change:** preserve the documented
  public Python API and persisted-result compatibility unless SemVer migration
  steps are followed; preserve causal event ordering, whole-unit quantities,
  multiplier-aware accounting, fees, risk decisions, deterministic replay, and
  failure atomicity. Do not weaken correctness or audit behavior to meet a speed
  target. Keep the native replay API experimental until its separate acceptance
  contract passes. Do not change the BSD-3-Clause license without owner approval.

## Production boundary

The initial production target is a **research and historical-backtesting Python
library** for CPython 3.10-3.12 on the documented Linux and macOS platforms. It
is not a live order-routing or autonomous trading service. The factor-cache CLI
is assumed to be an in-environment maintenance utility unless the owner approves
independent deployment; that decision is an explicit task below.

The package must publish a feature-status matrix before release:

| Capability | Required release posture |
|---|---|
| General `Strategy`, accounting, execution, risk, and result bundles | Supported only after the correctness acceptance suite passes |
| Native CSV/ZIP and HDF5 ingestion | Supported only for the documented limits and trust model after hostile-input gates pass |
| Option pricing, implied volatility, and expiry/settlement | Define and implement supported expiry/settlement behavior and validate numerical results against independent references, or mark experimental/exclude from the stable claim |
| Native factor cache, tick ring, and top-of-book/FIFO replay | Experimental; no general-strategy or production-latency claim |
| Live trading, brokerage connectivity, and production order routing | Out of scope |

The `Development Status :: 5 - Production/Stable` classifier and any equivalent
README wording must not claim more than this matrix. Until all P0 exit criteria
are satisfied, use an accurate pre-production classifier and label the release
candidate accordingly.

## Prioritized improvement plan

P0 items block a production-stable release. P1 items block promotion of the
named capability or broad operational adoption. P2 items are maintainability
work that should be completed during the same hardening cycle when practical.

The external survey adds P1.5–P1.8 and P2.3–P2.7 in its own backlog below.
These are capability improvements, not newly reproduced defects or universal
release blockers. Their adoption triggers identify when they become required.
The QuantPyLib survey adds QP-01–QP-09 with capability-specific P1/P2 priorities;
those rows extend existing interfaces and retain the same release-boundary rule.
SP-01–SP-09 add measured bottlenecks and source-level optimization hypotheses.
Their evidence and adoption gates are recorded separately from capability work.

Functional follow-up: P0.7 and P0.8 record behavioral gaps reproduced at the
baseline. P0.9 and the native-ingestion work in P0.3 record source-inspected
resource/ownership gaps. P1.4 records an acknowledged expiry limitation requiring
characterization before correction. Proposed owners are roles to assign;
existing "In progress" statuses reflect prior hardening unless dated evidence
below says otherwise. "Implemented locally" still requires owner review and
the supported hosted interpreter/platform matrix before release approval.

| Priority | Finding/risk | Smallest safe slice | Acceptance evidence | Proposed owner | Due/trigger | Status |
|---:|---|---|---|---|---|---|
| P0.1 | Product scope and maturity claims are incomplete or inconsistent | Add `PROJECT_BRIEF.md`; publish the supported/experimental/out-of-scope matrix; reconcile README, package classifier, API policy, and release checklist | Owner-approved brief with users, non-goals, failure cost, platforms, data classification, precision/timezone rules, and release criteria; policy test rejects conflicting maturity metadata | Product/repository owner | Before production-stable labeling | In progress; draft and policy enforcement implemented 2026-09-12, owner approval pending |
| P0.2 | Financial correctness is well tested but not yet qualified as a supported product boundary | Build an independent acceptance corpus for accounting, execution, risk, causality, calendars, and persisted results; resolve option-pricing deferral by validation or experimental status | Exact/tolerance rationale, independent expected results, seeded generative cases, and cross-version/platform CI results; all backtests affected by documented corrections are rerun or explicitly invalidated | Quant/domain owner | Before production release | In progress; corpus, mutation gate, hosted matrix, and disposition policy implemented 2026-09-12; external inventory and owner approval pending |
| P0.3 | The repository explicitly says hostile-file hardening is incomplete | Add `THREAT_MODEL.md`; complete native parser ownership/resource controls; add coverage-guided malformed CSV/ZIP/HDF5 corpus execution under sanitizers | Threat-model review; enforced compressed/uncompressed, line, row, field, allocation, path, and timeout limits; ASan/UBSan/LeakSan fuzz corpus passes; failures leave no partial or leaked state | Security/native owner | Before supporting untrusted inputs | In progress; native ownership/byte budgets implemented locally 2026-09-11 |
| P0.4 | Build and release inputs are not fully constrained and released artifacts lack a complete inventory | Make the build use a frozen build environment or reviewed constraints; capture compiler, SDK, manylinux image, and `libzip` identity; emit checksums, SBOM, and provenance for the final artifact set | Two clean builds from the same declared inputs succeed; every wheel/sdist has SHA-256, SBOM, source SHA, toolchain/native-library inventory, and CI attestation; policy tests reject unpinned release installers | Build/release owner | Before production release | In progress |
| P0.5 | Hosted release settings and end-to-end publication evidence are not proven by the checkout | Verify protected `main`, required checks, environments/approvals, Trusted Publishers, and Pages; run non-publishing and TestPyPI drills from the release SHA | Links to green same-SHA CI/release runs; nine-wheel matrix plus sdist; clean Linux/macOS installs from TestPyPI; metadata, licenses, attestations, docs, CLI, and rollback/forward-fix checklist signed off | Release owner | Before PyPI/GitHub production release | In progress |
| P0.6 | Security response and repository governance are incomplete | Expand `SECURITY.md`; add PR template, CODEOWNERS/ownership policy, secret scanning, and verified branch/ruleset settings | Supported versions, private reporting route, acknowledgement/remediation targets, and credential-rotation owner are named; deliberate secret fixture fails CI; required reviews/checks prevent an unsafe merge | Repository/security owner | Before accepting external users | Not started |
| P0.7 | Netting opposing pending orders can admit an order that breaches a hard position cap when filled first | Implement worst-case pending-fill exposure checks and define treatment of existing breaches, cancellations, partial fills, and rolls | Cap-100/pending-sell-100/proposed-buy-200 case is rejected; buy/sell fill permutations cannot create a new breach; genuine reductions of existing breaches remain supported | Quant/risk owner | Before production release | Implemented locally 2026-09-11; CI/review pending |
| P0.8 | Historical risk decisions reference mutable order identity | Capture immutable decision-time order identity and terms; use that snapshot for audit reports and persistence | Mutating, filling, cancelling, or reusing the original order cannot alter historical audit fields; persisted snapshots round-trip with explicit format compatibility | Core/risk owner | Before production release | Implemented locally 2026-09-11; CI/review pending |
| P0.9 | Result bundles are read and materialized before resource and shape checks can bound allocation | Add bounded manifest reads, schema validation, and per-table/aggregate resource limits before Arrow materialization | Oversized or malformed bundles fail with bounded payload work and contextual errors; v2/v3/v4 bundles within the supported flat IPC profile still load | Data/storage owner | Before supporting untrusted result bundles | Implemented locally 2026-09-11 for flat IPC; CI/security review pending |
| P1.1 | Data lifecycle, recovery, and reproducibility obligations are spread across feature docs | Define source-of-truth, retention/deletion, schema ownership, migration, cache rebuild, backup/restore, and corrupt/partial-write procedures for result bundles and factor stores | Version migration and empty-to-current tests pass; backup/restore and interrupted-write exercises meet documented RPO/RTO or explicitly state that data is reproducible and disposable | Data/storage owner | Before relying on persisted production research | In progress; repository contract, synthetic recovery, and storage-fault drills implemented 2026-09-12; owner approval and external-storage drill pending |
| P1.2 | Experimental native replay lacks representative production acceptance and qualified performance evidence | Complete `LATENCY_BUDGET.md` from the template; approve a representative strategy, real/preprocessed data, host, capacity, and timer boundary; profile before optimizing | Controlled p50/p95/p99/max and jitter distributions, cold/warm/load/serialization breakdown, memory and saturation results, full reference parity, sanitizer/static-analysis evidence, and an explicit pass/retarget/keep-experimental decision | Native/performance owner | Before native replay promotion | In progress; synthetic engineering contract v1 approved under user delegation 2026-09-20 (LAT-01); LAT-04 synthetic full-volume parity and LAT-05 measured optimization complete; LAT-06 comparison complete with original ring retained; LAT-07 synthetic input preparation improved and retained experimental; LAT-08 bounded diagnostics/shutdown complete with probes opt-in; LAT-09 review complete with remain-experimental disposition; production corpus and performance qualification remain open |
| P1.3 | Dependency and security automation do not fully match the current template | Change Dependabot to the `uv` ecosystem, review cadence/groups, add secret scanning and proportionate Python/C++ static analysis, and test workflow policy | Automated lock/action updates produce reviewable PRs; gitleaks and selected SAST/static-analysis jobs are required; workflow-policy tests enforce pins, permissions, timeouts, and credential handling | Build/security owner | Before ongoing production maintenance | Not started |
| P1.4 | Option expiry/settlement timing and numerical qualification require explicit scope | Characterize expiry behavior; implement the approved supported settlement model and independently validate pricing/IV, or retain experimental status | Hand-calculated expiry/settlement ledger cases and independent pricing/IV corpus pass, with exact event times and documented tolerances | Quant/accounting owner (review); implementing agent for numerical/SP-09 slice | Before representing options as production-supported | In progress; causal cutoff/post-expiry rejection implemented 2026-09-12; independent numerical engineering corpus and SP-09 locally verified 2026-12-31 for the declared positive/representable model domain; settlement-model approval, independent financial review and hosted qualification remain open |
| P2.1 | Legacy duplicate interfaces and source-only test helpers create drift and artifact noise | Remove or delegate `build.sh`/`dist.sh`, retire unused requirements files or generate them from `uv.lock`, consolidate version authority, remove hard-coded developer paths and dormant test functions from `csv_reader.cpp`, and mark historical plans as superseded | `rg` finds no machine-specific source paths; one documented dependency/version/build authority remains; clean artifact contents and `make check` pass | Core/build owner | During hardening cycle | Not started |
| P2.2 | The factor-cache CLI deployment model is undecided | Record it as an in-environment library utility, or add the template's pinned non-root container and smoke test if it is operated independently | ADR states the decision. Library-utility path documents the Docker exception; standalone path builds a digest-pinned image, runs as non-root, and passes CI smoke/restore tests | Product/operations owner | Before operating CLI outside a research environment | Decision required |

## Functional changes and acceptance evidence

### P0.7 — Position limits across possible fill sequences

Evidence: [`RiskContext.projected_position` and `MaxPositionQuantity`](src/gambit/risk.py)
sum signed pending quantities. With zero position, cap 100, pending sell 100,
and proposed buy 200, `decide_order` returned `accepted`. Filling the buy first
would produce a position of 200. This reproduces an admission gap; it does not
assert that every simulator fills those orders in that order.

- [x] Calculate worst-case long and short exposure from independently fillable
  pending orders and the proposal. Do not assume an opposite-side order fills
  first or is guaranteed to fill.
- [x] Specify when genuinely atomic executions may be treated as a group, how
  cancellation acknowledgements release exposure, and what qualifies as reducing
  an existing breach. Document any change from the current net-position policy.
- [x] Add failing-before tests for the reproduced case, reversed signs, partial
  fills, rejection, cancellation requests, mixed instruments, existing breaches,
  and roll legs. Exercise multiple fill permutations through `Strategy` as well
  as standalone risk decisions.

Implemented locally 2026-09-11 in [risk.py](src/gambit/risk.py). The candidate's
same-side reachable endpoint must remain within the cap; an opposite existing
breach can be reduced but cannot justify a new breach across zero. Cancellation
requests still reserve exposure; no atomic fill-group exemption is offered.
[Fill-sequence regressions](tests/test_position_fill_sequences.py) reproduced
13 failing cases before the correction, then passed all 27 cases, including an
exhaustive small partial-fill oracle and six Strategy fill permutations.
The [risk guide](documentation/source/risk_guide.rst) defines compatibility with
the retained net-all-fills helper and separate roll-leg admission.

### P0.8 — Immutable historical risk decisions

Evidence: [`OrderDecision`](src/gambit/risk.py) is a frozen dataclass containing
a mutable `Order`. Reassigning that order's contract changed
`decision.order.contract.symbol` in the reproduction. Freezing the decision
container does not freeze its referenced order or contract.

- [x] Capture detached decision-time identity and terms: contract/group identity,
  submission time, proposed quantity, order type, time-in-force, and relevant
  limit/VWAP/roll terms. Keep immutable policy outcome and reason fields.
- [x] Update audit/report/persistence consumers to use the snapshot. Preserve any
  operational order reference under an explicit compatibility contract; it must
  not be the authority for historical audit values.
- [x] Test later order and contract mutation, partial/final fills, cancellation,
  repeated proposals, and result save/load. Version persisted schema changes and
  avoid fabricating decision-time facts for older records.

Implemented locally 2026-09-11: `OrderDecision.snapshot` is a detached frozen
`OrderSnapshot`; the live `order` reference remains for compatibility only.
Strategy decision tables now use snapshot identity and preserve built-in order
terms in bundle v4. Legacy v2/v3 decision tables retain their available columns,
including on re-save; missing history is not invented. Arbitrary custom
properties/subclass terms are explicitly outside the snapshot contract.
[Snapshot regressions](tests/test_order_decision_snapshot.py) reproduced nine
missing-snapshot failures before implementation; all 12 final cases pass.
[Result tests](tests/test_backtest_result.py) additionally cover mutation before
result reconstruction, persistence, and old-schema round trips.

### P0.9 — Bounded result-bundle loading

Baseline evidence: [`BacktestResult.load`](src/gambit/backtest_result.py) read the
manifest with `read_bytes`, then called `pl.read_ipc(..., memory_map=False)`
before validating table row counts and schemas. Existing hashes detect content
changes but do not impose a resource ceiling on a supplied bundle.

- [x] Bound manifest bytes before reading; validate object structure and metadata
  types before accessing fields. Return consistent `BacktestBundleError` failures.
- [x] Add configurable per-table and aggregate byte/row/column/allocation limits.
  Validate IPC metadata before materialization and reject unsupported encodings
  or compression whose decoded allocation cannot be bounded safely. Do not trust
  manifest declarations alone as an allocation bound.
- [x] Test oversized/malformed manifests, excessive table counts or dimensions,
  encoded-versus-decoded size differences, and checksum-valid oversized inputs
  using small fixtures. Preserve valid v2/v3/v4 compatibility and digest checks.

Implemented locally 2026-09-11 in [result loading](src/gambit/backtest_result.py),
[BundleLoadLimits](src/gambit/bundle_limits.py), and the bounded
[IPC preflight](src/gambit/ipc_validation.py). All nine member files are checked
before the first table decode. Bounded regular-file snapshots prevent growth
past the read budget and path substitution between validation and decoding.
The manifest is not trusted for Arrow dimensions: schemas, actual row/node
counts, batch/body lengths, and buffer/view references are checked independently.

Scope: little-endian, flat, uncompressed primitive IPC columns. Compressed,
nested, dictionary, extension/custom-metadata, and other unsupported layouts are
rejected. Legacy v2/v3/v4 bundles remain readable within that profile and the
configured ceilings; arbitrary custom analytics may require trusted conversion.
No new runtime dependency or bundle-format change was introduced. The
[loading guide](documentation/source/core_concepts.rst) documents defaults and
the distinction between decoded-payload estimates and a hard process RSS limit.
OS isolation, native-decoder review, and hosted qualification remain separate
release obligations; this does not promote hostile-file support globally.

Evidence: the initial [loader regressions](tests/test_bundle_limits.py) failed
36 cases before loader integration. The final loader and
[IPC regressions](tests/test_ipc_validation.py) cover 112 cases, including tiny
forged-length files, compressed inputs, null/string-view allocation accounting,
primitive-type round trips, standard encapsulated schemas, batch limits,
metadata mutations, symlinks/FIFOs, file growth, and checked-byte identity.
Existing result tests preserve old-schema/digest/round-trip behavior.

### P0.3 — Native ingestion ownership and total limits

Baseline evidence: [`csv_reader.cpp`](src/gambit/cpp/io/csv_reader.cpp) and
[`read_file.cpp`](src/gambit/cpp/io/read_file.cpp) retained type-erased owning
vectors and manual ownership transfer. Existing 16 MiB row and 1 GiB ZIP-member
limits and cleanup regressions are already implemented; this is additional
hardening, not a claim that those protections are absent.

- [x] Introduce exception-safe owners for native columns and Python/NumPy
  resources, including partial construction and allocation failure.
- [x] Bound total output allocation and decompression work in the supported
  ingestion entry point; document responsibility for total archive size and
  member-count checks. Keep existing row/member limits and valid CSV semantics.
- [ ] Extend sanitizer/fuzz coverage with allocation-failure, truncated input,
  decompression, and resource-exhaustion cases. Verify complete cleanup on failure.

Local implementation 2026-09-11: `CsvColumn` owns packed bytes; fixed-width
strings no longer retain full source tokens. The NumPy bridge uses scoped Python
owners, NumPy-owned array allocations, and scoped GIL restoration. C++ allocation
failures translate to `MemoryError`. ZIP archive/member/error owners clean up
during constructor failures as well as completed reads. No type-erased owning
column pointers or manual NumPy buffer handoffs remain.

`read_file` now accepts `max_input_bytes` (1 GiB), `max_output_bytes` (256 MiB),
and `max_columns` (4,096). Output budgets cover all selected columns before each
row append; actual input bytes include headers, unselected fields, and read-ahead.
String widths use checked complete parsing. `max_rows` neither eagerly reserves
that capacity nor parses an extra row after reaching its cap. The
[native input guide](documentation/source/native_io.rst) distinguishes logical
output bytes from process RSS and retains caller responsibility for ZIP archive
size/member counts and process time/memory isolation.

Evidence: [native I/O tests](tests/test_native_io_hardening.py) initially reproduced
21 failures against the old extension; all 65 final cases pass. The standalone
[allocation-failure probe](tests/native_csv_allocation_probe.cpp) injects C++
allocation failures until a read succeeds, checks outstanding allocations and
preservation of caller-owned output, and runs CSV/ZIP cases under ASan/UBSan.
The [leak-stress probe](tests/native_memory_probe.py) now exercises budget failures
and missing members as well as successful reads; hosted sanitizer jobs already
include these entry points.

The [draft threat model](THREAT_MODEL.md) now records assets, trust boundaries,
abuse cases, evidence, and unaccepted residual risks using the production-project
template. Named owners/reviewers still need assignment and approval.

The [standalone fuzz target](tests/native_csv_fuzz.cpp) and
[runner](tools/run_native_fuzz.py) add bounded CSV/ZIP libFuzzer campaigns to CI,
with synthetic integer/byte/ZIP seeds and retained failure artifacts. Local
ASan/UBSan seed replay reproduced signed integer overflow in `str_to_int32`;
six new Python CSV/ZIP regressions failed before the fix. Checked unsigned
magnitude parsing now accepts signed extrema and rejects out-of-range i4/i8 and
integer-backed datetime values, preserving in-range prefix/separator behavior.

The third checkbox remains open: local macOS ASan/UBSan and explicit C++ allocation
counts passed, but the installed Apple compiler lacks libFuzzer. Seed replay is
not coverage-guided qualification. Both hosted CSV/ZIP libFuzzer jobs have passed;
the revised independent Linux LeakSanitizer gate passed in PR #31.
Native HDF5/IPC coverage-guided targets, execution of the merged longer scheduled
campaigns and named security review remain outstanding. See the
[fuzz guide](tests/NATIVE_FUZZING.md) for exact scope and reproduction instructions.

The separate [NumPy allocator probe](tests/native_numpy_allocator_probe.py) now
injects 425 native array-data failures using a test-only NEP 49 allocator. It
checks cleanup after each of four column allocations, empty/nonempty CSV/ZIP,
datetime parsing/conversion errors, retry success, restored handler identity and
view/handler lifetimes. Negative controls demonstrate live allocations remain
counted until released. Local execution passes without production changes.
The hosted unsuppressed step exposed interpreter-startup allocations in the probe.
A pre-interpreter launcher now excludes startup while tracking each native call;
ARM64 Linux passes all 425 failures with zero leaks and detects a deliberate
16-byte NumPy buffer leak in an independent mandatory control. Hosted x86-64
verification also passed in [PR #31's CI run](https://github.com/joshuamyers22/gambit/actions/runs/34659756969).
Python-object and dtype-descriptor allocation
failure injection remain outside this evidence.

HDF5 follow-up: all selected datasets now pass metadata/aggregate-budget
preflight before any column payload is read. Reader paths and backup groups
resolve only hard links; external/soft links, external raw storage and virtual
datasets are rejected. Row/version values must be integer scalars; manifest
names cannot contain path components/NUL, and variable-length fields inside
compound dtypes are rejected. Unicode outputs count conservatively toward the
existing byte budget. [Regression tests](tests/test_hdf5_hardening.py) reproduced
30 failures before this change and retain legacy/versioned and backup compatibility.
The expanded deterministic HDF5 smoke checks all rejection families per seed;
this is still not coverage-guided HDF5 fuzzing or metadata/process containment.

IPC follow-up: a separate Atheris target now instruments twenty Python preflight
functions/accessors and accepts only documented bundle rejections. It never sends
mutated bytes to the native decoder. A bounded Linux x86-64 campaign completed
100,000 executions with coverage growth from 167 to 207 edges and no unexpected
exception; a hash-pinned CPython 3.12 test engine, per-change CI job, synthetic
seeds and explicit non-fuzz replay are implemented locally. This is Python
validator evidence, not native Arrow/HDF5 sanitizer qualification. Hosted
execution of this new target, wider schemas and independent review remain open.
The internal API migration also removed P2.1's hard-coded native demo routines,
replacing them with an argument-driven smoke program; the other P2.1 work remains.

### P1.4 — Options expiry, settlement, and numerical qualification

Evidence: [`ContractPNL.calc_net_pnl`](src/gambit/contract_pnl.py) flags a case
where a 15:00 expiry order receives a 15:01 trade and records final P&L at the
later time. [`RELEASING.md`](RELEASING.md) separately defers option-pricing and
implied-volatility reference validation. The timing case needs a regression
reproduction before selecting its correction.

- [x] Define supported cash/physical settlement, exercise/assignment scope,
  settlement-price source, expiry timestamp/timezone/calendar, and interactions
  with execution lag and accounting. Explicitly reject unsupported behavior.
- [x] Add hand-calculated cases at, before, and after expiry; correct event and
  ledger timing without inventing prices or exposing future settlement data.
- [x] Validate pricing and implied volatility against independent reference
  cases, including boundary values and numerical tolerances. Numerical
  engineering slice completed 2026-12-31 under the explicit owner request:
  36 high-precision price/Greek cases, 26 identifiable IV inverses and eight
  independent payoff quadratures. References use mpmath at 80/110 digits,
  numerical price derivatives and bracketed inversion, never Gambit's solver.
  Original algorithms pass unchanged. See [SP-09 qualification and evidence](documentation/performance/options_batch_2026-12-31.md).

Qualification is scoped to positive finite S/K/t/sigma, finite r/q and
representable model terms. Expiry/zero-volatility price limits do not make all
Greeks differentiable; the additive fused batch rejects them explicitly while
individual APIs retain legacy behavior. Ill-conditioned/rounded-to-bound premiums
are not asserted to identify a unique IV. Quant/accounting-owner financial
review, supported hosted checks and settlement/lifecycle approval remain open.
Keep options experimental; completing this numerical subtask does not close P1.4.

### P1.2 — Native replay capability and performance

The proposed [latency infrastructure improvement plan](LATENCY_INFRASTRUCTURE_PROJECT_PLAN.md)
expands this item and Milestone 5 with the 2026-09-20 HFT repository survey,
prioritized experiments, measurement gates, and rollback criteria. LAT-01 is
complete under the user-delegated synthetic engineering contract v1 in
`LATENCY_BUDGET.md` (2026-09-20). Production qualification and measured acceptance
remain open. LAT-02 is implemented and locally verified; the
[runner evidence](documentation/performance/controlled_replay_2026-09-20.md)
records a full-volume characterization and fault/storage checks. LAT-03 diagnosis
is complete; the [profile and overhead report](documentation/performance/fifo_profile_2026-09-20.md)
preserves separate FIFO/ring profiles and 60 paired comparisons across two workloads.
The primary 1% probe-overhead target remains inconclusive. LAT-04
[independent full-volume trace parity](documentation/performance/fifo_parity_2026-09-20.md)
is complete for synthetic v1: all three full primary chunk variants and scaling/dense
controls matched. LAT-05 is complete: [FIFO traversal specialization](documentation/performance/fifo_optimization_2026-09-20.md)
reduced primary execution p50 from 9.663 to 4.138 seconds across 30 full pairs, with
57.19% median paired reduction (95% interval 57.06–57.38%). Four control screens,
six renewed full-volume parity cases and native validation passed. The dense maximum-RSS
outlier and its allocation/replication follow-up are retained in the report. Keep the
optimization experimental; development screening does not qualify a percentile or
a production workload.

LAT-06 is complete as an experiment: the [concurrent handoff comparison](documentation/performance/handoff_optimization_2026-09-20.md)
covered three local variants, pinned Rigtorp and complete copy/lease/direct factor
paths. The user rejected batch publication’s throughput/age tradeoff and retained
the original ring. No concurrent latency improvement or new dependency is adopted;
the controlled runner, concurrency tests and rejection evidence remain.

LAT-07 is complete for engineering acceptance: the [fused input preparation](documentation/performance/input_preparation_2026-09-20.md)
reduced full synthetic harness p50 from 57.164 to 33.004 seconds in 30 full primary
pairs (42.32% paired median reduction; 95% interval 42.11–42.54%). Input/result
controls and the native FIFO binary are unchanged. Dense/chunk controls and an
explicit short-tail replication/longer follow-up passed review; 2,247 tests and
28 ASan/UBSan input tests passed. The fused generator is an explicit experimental
mode; the original storage loader remains default because buffered/mapped controls
did not meet the full-harness threshold. Cold-cache and production decode/storage
claims remain open.

LAT-08 is complete for engineering acceptance: [bounded batch metrics and shutdown
reporting](documentation/performance/batch_diagnostics_2026-09-20.md) add queue
high-water/full/age and admission signals, failure accounting, bounded joins and
process-group cleanup outcomes. Fault tests fixed traceback-held leases and an
exited worker's helper retaining the protocol pipe. The final 30-pair handoff
screen measured +13.90% saturated diagnostic overhead (95% interval +9.74–23.14%);
probes stay opt-in. FIFO controls preserved input/result hashes, but full-volume
probe qualification remains open. All 2,283 tests and `make check` passed.
The original native ring/FIFO remain unchanged; no production promotion or new
logging dependency is adopted.

LAT-09 review is complete: [qualification evidence and disposition](documentation/performance/qualification_decision_2026-09-20.md)
explicitly retain experimental status. Fresh checks passed 2,283 tests, 208
ASan/UBSan tests, the 1.8-million-record standalone TSan probe and Clang analysis.
Three macOS Python wheels plus a source-distribution install each passed 97 native
tests. The existing six full-volume trace cases were audited against the unchanged
native binary. Eight controlled checks preserved canonical controls, with primary
execution 3.982–4.068 seconds; these are not qualified p95 observations. A reviewed
committed candidate, Linux x86-64 release evidence, full-volume probe review,
four attested sessions of 50 trials, representative production data/semantics and
independent review remain required. The [runbook](documentation/operations/replay_qualification.md)
records rollback and reopening steps. Those were the outstanding requirements
at the 2026-09-20 review.

The [2026-09-21 promotion follow-up](documentation/performance/qualification_followup_2026-09-21.md)
committed candidate `126451b` and completed release validation: Linux x86-64 and
both macOS architectures, Python 3.10–3.12, nine repaired wheels, source
distribution, isolated installations and the quality/sanitizer jobs passed.
A demonstrated Linux test-controller memory issue was fixed without changing
the native implementation, benchmark runner or 512 MiB ceiling. Thirty complete
full-volume probe pairs gave +0.719% execution overhead, with a 95% interval of
+0.407% to +1.025%; the ≤1% target remains inconclusive. At that review the four-session campaign
had not started. Joshua Myers is the named reviewer, with signoff pending.
The [2026-09-23 instrumentation disposition](documentation/performance/probe_overhead_2026-09-23.md)
retains two additional complete but numerically inconclusive probe campaigns.
Candidate `bb069b8` applies the contract's separation fallback: ordinary
`acceptance-v1` excludes optional batch-stage clocks, while keeping all normal
watchdogs, RSS checks, hashes and compulsory execution timers. Full primary and
1m/2m dense controls matched; 96 focused tests passed. This resolves the
instrumentation blocker without claiming a ≤1% pass. The subsequent release
checks and campaign below do not resolve independent review or P1.2 promotion.
The [candidate validation and completed campaign](documentation/performance/qualification_campaign_2026-09-23.md)
validated test-only successor `4e3282a` with 2,295 local tests and 26 successful
release CI jobs. After explicit Docker-pause authorization, all 200 fresh trials
passed numerical limits: execution p95 3.996867 s, harness p95 54.484635 s,
peak RSS 198.53125 MiB. All eight containers were restored. Full-harness serial
dependence (lag-1 correlation 0.7074) leaves statistical qualification inconclusive.
The prior interrupted attempt is retained separately. Review the independence
design next; independent release review and production promotion remain open.
The subsequently identified Binance HDD archive now has
[real-trade factor speed evidence](documentation/performance/binance_trade_speed_2026-09-21.md):
eight complete BTC/ETH trials with exact native direct/ring agreement. These
trade-only, checksum-prewarmed measurements do not validate passive FIFO quote
semantics or cold-storage behavior. P1.2 promotion remains open.
The [2026-09-22 reader optimization](documentation/performance/binance_reader_optimization_2026-09-22.md)
subsequently reduced median peak RSS by 52–63% in 24 paired comparisons by disabling
compressed-column read-ahead. Full normalized-stream hashes and factor results
matched. This is an experimental reader memory improvement; native code and
production loaders are unchanged, and it does not close P1.2 promotion.
The [conversion/preparation follow-up](documentation/performance/binance_conversion_optimization_2026-09-22.md)
retains the same Arrow decimal arithmetic while deduplicating price casts and
reusing record buffers. Twenty-four pairs reduced median replay time by
6.77–13.75% with lower RSS; full normalized bytes and factor results matched,
and 44 focused tests passed. These are experimental reader improvements, with
P1.2 qualification requirements unchanged.
The [Parquet decode follow-up](documentation/performance/binance_decode_optimization_2026-09-22.md)
retains four-thread decoding after 24 paired comparisons: median replay time
fell 28.40–36.87%, with exact complete normalized bytes and 52 focused tests
passing. Median RSS increased 21.25–30.88%, with maximum 306.1 MiB. The reader
remains experimental; those measurements did not establish cold storage.
The [cold-HDD validation](documentation/performance/binance_cold_hdd_2026-09-22.md)
subsequently completed 64 verified cold/warm trials on the selected BTC/ETH files:
four-thread decoding reduced median paired cold replay time by 9.88–23.85%, with
maximum candidate RSS of 297.3 MiB across both cache states. Physical-device
counters and zero resident source pages corroborate OS-cache-cold reads; complete
normalized hashes and factors matched. Retain four-thread decoding and the
original ring. Hardware-cache coldness and broader production storage remain
unqualified; P1.2 promotion, FIFO performance and independent review remain open.

Evidence: the [FIFO benchmark](documentation/performance/fifo_backtest_2026-09-04.md)
records three-year native execution of 9.08–9.15 seconds against the proposed
five-second target. The [replay brief](documentation/architecture/native_tick_backtest.md)
limits the current engine to a fixed strategy and restricted execution models.

- [ ] Identify functionality missing from the approved representative strategy,
  implement those specific capabilities with independent trace parity, and
  reject unsupported order/risk behavior explicitly.
- [ ] Complete Milestone 5's resource and performance work before promotion.
  The general `Strategy` production release does not depend on promoting native
  replay or meeting its proposed latency target.

## External repository survey — gs-quant and pysystemtrade

Surveyed public source snapshots:

- [gs-quant, `f9ab0d283c7fb5b0eca9337338b83841e5716b2d`](https://github.com/goldmansachs/gs-quant/tree/f9ab0d283c7fb5b0eca9337338b83841e5716b2d),
  resolved from `master`.
- [pysystemtrade, `b4a25e6e1e33a54a3ecfb45c0f6db5e2b60b84f8`](https://github.com/pst-group/pysystemtrade/tree/b4a25e6e1e33a54a3ecfb45c0f6db5e2b60b84f8),
  resolved from `develop`. The original `robcarver17/pysystemtrade` URL now
  redirects to `pst-group/pysystemtrade`.

Method: inspect relevant implementation files and selected test code, then
compare with Gambit's current modules. Neither upstream suite was installed or
executed. Source observations identify useful patterns; the proposed Gambit
contracts and acceptance criteria are our adaptations, not guarantees that the
upstream projects implement every safeguard described here.

Gambit already has `CalculationContext`, typed `RiskResult` measures, patterned
stress shocks, point-in-time covariance and tail-risk estimates, diagonal
shrinkage, volatility/VaR sizing, FX exposure translation, stage graphs, and a
content-addressed factor DAG. Extend those interfaces where appropriate.

Keep the Polars/NumPy public boundary and offline reference calculations.
gs-quant's [README](https://github.com/goldmansachs/gs-quant/blob/f9ab0d283c7fb5b0eca9337338b83841e5716b2d/README.md)
states that its Goldman Sachs APIs require credentials; those services are not
prerequisites for this roadmap. Implement the selected ideas independently;
do not copy pysystemtrade source into Gambit's BSD distribution. The repositories
identify [Apache-2.0 for gs-quant](https://github.com/goldmansachs/gs-quant/blob/f9ab0d283c7fb5b0eca9337338b83841e5716b2d/LICENSE)
and [GPL-3.0 for pysystemtrade](https://github.com/pst-group/pysystemtrade/blob/b4a25e6e1e33a54a3ecfb45c0f6db5e2b60b84f8/LICENSE).
Any future code reuse requires its own license/notice review under P0.4.

### Survey backlog and delivery order

All rows are planned work. Proposed owners must be assigned before execution;
due triggers are not calendar commitments.

| ID | Improvement | Depends on | Proposed owner | Due/trigger | Status |
|---|---|---|---|---|---|
| P1.5 | Enforced point-in-time data access and revision identity | P0.2, P0.3 | Data/core owner | Before claiming causal access to revised or externally published data | Implementation complete 2026-09-12; representative owner-data qualification and data/core-owner approval pending |
| P1.6 | Walk-forward fitting and out-of-sample experiment evaluation | P1.5, existing `Optimizer` | Quant/research owner | Before treating optimized research as validated out of sample | Implementation complete 2026-09-12; owned schedule/runner, training-only generic/covariance/tail-risk/forecast-scalar fitting, purge gaps, allowlisted optimizer selection, seeded process parity, durable experiment evidence, and chronological OOS equity implemented; quant/research-owner approval pending |
| P1.7 | Whole-contract target construction, buffering, and risk rechecks | P0.7, P0.8, existing sizing/FX/covariance APIs | Quant/execution owner | Before executing portfolio-level risk targets through a supported adapter | Complete 2026-09-13; point-in-time conversion, rounding, buffering, required-reduction overrides, achieved-risk recomputation, shared admission, and a pending-aware Strategy adapter have representative evidence; repository owner approved `P1_7_SIGNOFF.md` acting as quant/execution owner |
| P1.8 | Futures roll-calendar, raw/adjusted price, and carry pipeline | P1.5, existing roll-order contracts | Futures/data owner | Before supporting continuous-futures research as a built-in workflow | Not started |
| P2.3 | Forecast normalization, caps, and combination | P1.5; P1.6 for estimated weights | Quant/research owner | Multi-rule strategy workflow | Implementation complete 2026-09-12; fixed scaling/capping, fixed/equal combination, contribution/availability evidence, historical training-only scalar/weight/correlation estimates, bounded diversification, explicit missing policies, durable reconciled artifacts, and sizer handoff implemented locally; quant/research-owner approval pending |
| P2.4 | Turnover, execution-cost attribution, and sensitivity reports | P0.8, existing costs/accounting; P1.7 for buffering comparisons | Quant/analytics owner | Cost-aware strategy selection | In progress; reconciled attribution, immutable built-in price diagnostics, and a deterministic fingerprinted sensitivity runner with paired variant comparisons implemented locally 2026-09-12; representative cost/participation and executable-buffer comparison evidence plus owner approval pending |
| P2.5 | Batched historical/scenario risk with reusable calculations | P0.8, P0.9, P1.5 | Risk/core owner | Repeated portfolio risk across dates and scenarios | Not started |
| P2.6 | Full-revaluation scenarios and sensitivity measures | P1.4, P1.5; P2.5 for batch execution | Quant/pricing owner | Before nonlinear derivative stress is represented as supported | Not started |
| P2.7 | Reusable schedule/risk triggers and composed conditions | P0.7, P0.8, P1.5 | Core/strategy owner | Repeated schedule/condition logic in user strategies | Not started |

Suggested order after the P0 corrections: P1.5, then P1.6 and P1.7; add P1.8
for futures users. Deliver forecast and cost tooling next. Add batch risk,
derivative repricing, and composed triggers as their workflows require them.

### P1.5 — Point-in-time data access and revision identity

Upstream observation: gs-quant's
[DataHandler and Clock](https://github.com/goldmansachs/gs-quant/blob/f9ab0d283c7fb5b0eca9337338b83841e5716b2d/gs_quant/backtests/data_handler.py)
check requested data times against the backtest clock; its
[data-source interfaces](https://github.com/goldmansachs/gs-quant/blob/f9ab0d283c7fb5b0eca9337338b83841e5716b2d/gs_quant/backtests/data_sources.py)
make missing-data behavior explicit.

Gambit gap: [calculation contexts](src/gambit/calculation.py) constrain declared
as-of times, but [strategy callbacks](src/gambit/stages.py) receive full arrays.
Those checks alone cannot prevent a callback from reading future observations
or distinguish an observation time from when a revised value became available.

- [x] Add an optional owned market-data interface with scalar/window reads
  constrained by the current heartbeat, publication/availability time, and
  dataset revision. Retain explicit source fingerprints in run provenance.
- [x] Implement fail/missing/stale policies and age-limited forward filling.
  Future-assisted interpolation must not be used in causal execution.
- [x] Adapt built-in examples and stages to use the interface; document that
  arbitrary callbacks retaining external arrays are outside its enforcement.

Acceptance: changing future observations or later revisions cannot change an
earlier decision; delayed publications remain unavailable until their release;
timezone, same-timestamp, missing, and stale cases pass. Revision changes
invalidate relevant cached factors. This does not claim that gs-quant's clock
alone implements the proposed revision/availability model.

### P1.6 — Walk-forward evaluation

Upstream observation: pysystemtrade's
[fitting dates](https://github.com/pst-group/pysystemtrade/blob/b4a25e6e1e33a54a3ecfb45c0f6db5e2b60b84f8/sysquant/fitting_dates.py)
separate fitting and application periods and support rolling and expanding
windows. Its [optimization test](https://github.com/pst-group/pysystemtrade/blob/b4a25e6e1e33a54a3ecfb45c0f6db5e2b60b84f8/systems/tests/test_mp_optimise_over_time.py)
compares results with and without multiprocessing.

Gambit gap: [Optimizer](src/gambit/optimize.py) schedules suggestions and ranks
costs; the caller currently owns the train/test split and leakage controls.

- [x] Add a walk-forward runner with explicit fit, validation, and held-out
  intervals, rolling/expanding windows, warm-up policy, and refit schedule.
- [x] Fit transforms, forecast scalars, covariance estimates, and parameter
  selection only on permitted training data. Support a gap/purge policy when
  labels or holding periods overlap evaluation boundaries.
- [x] Persist split identities, seeds, selected parameters, failed trials,
  metrics, and model/input hashes with each experiment; produce a chronological
  out-of-sample equity series. Keep in-sample scores visibly separate.

Acceptance: a deliberately predictive future-only feature cannot enter fitting;
perturbing held-out data leaves fitted parameters unchanged; sequential and
parallel runs agree for seeded deterministic inputs; empty/short folds and
boundary overlaps fail clearly. Extend the existing optimizer rather than
introducing another process scheduler.

### P1.7 — Executable targets and turnover control

Upstream observation: pysystemtrade's
[dynamic position optimization](https://github.com/pst-group/pysystemtrade/blob/b4a25e6e1e33a54a3ecfb45c0f6db5e2b60b84f8/systems/provided/dynamic_small_system_optimise/optimisation.py)
combines integer positions, previous holdings, tracking error, trading costs,
position constraints, and a no-trade buffer.

Gambit gap: [volatility/VaR sizing](src/gambit/position_sizing.py) produces
continuous base-currency exposures. It needs a supported bridge to tradable
quantities and incremental orders that accounts for existing and pending positions.

- [x] Convert exposure targets using current price, contract multiplier, FX,
  and explicit tradable-unit rules. Define zero/negative-price handling and
  reject unsupported conversions instead of silently dividing by zero.
- [x] Start with deterministic rounding and a configurable no-trade band.
  Add cost-versus-tracking-error optimization only behind that reference path.
- [x] Recompute risk after rounding and enforce constraints through existing
  admission. Achieved-risk evaluation and shared policy admission (including a
  reusable long-only policy and existing reduce-only/no-trade/position policies)
  are complete, and long-only/position-limit breach reductions override the
  buffer without bypassing admission. The supported Strategy adapter supplies
  live pending orders and returns fresh orders through final re-admission, so
  repeated target evaluation cannot duplicate outstanding exposure.

Acceptance: hand-calculated FX/multiplier cases reconcile to whole-contract
targets; small-capital, impossible-target, partial-fill, pending-cancel, and
existing-breach cases are explicit. Repeating an unchanged target creates no
duplicate proposal; buffering reduces trades on a controlled oscillating fixture
without bypassing required risk reduction. Record achieved risk and tracking error.

### P1.8 — Continuous-futures research and roll data

Upstream observation: pysystemtrade keeps
[priced, forward, and carry contracts](https://github.com/pst-group/pysystemtrade/blob/b4a25e6e1e33a54a3ecfb45c0f6db5e2b60b84f8/sysobjects/multiple_prices.py)
and constructs [adjusted histories](https://github.com/pst-group/pysystemtrade/blob/b4a25e6e1e33a54a3ecfb45c0f6db5e2b60b84f8/sysobjects/adjusted_prices.py)
from contract transitions and price differences.

Gambit gap: [contract universes](src/gambit/universe.py), symbol parsing, and
`RollOrder` exist, but the inspected modules do not provide a corresponding
versioned roll-calendar and continuous-price/carry preparation pipeline.

- [ ] Add validated raw contract-price tables, effective roll schedules, and
  separately identified research adjustments and carry inputs.
- [ ] Preserve tradable raw prices for orders and accounting. Make adjustment
  method, roll differential, missing overlapping prices, expiry, and session
  rules explicit; version historical revisions and their availability.
- [ ] Connect scheduled rolls to the existing roll-order API, including fees
  and admission constraints, without implying atomicity across custom simulators.

Acceptance: a known two-contract roll reconciles orders, costs, cash/P&L, and
research series independently. A roll gap does not become artificial trading
profit; future roll revisions do not alter an earlier causal strategy decision.
Missing overlap data fails or follows a named policy, never an invented price.

### P2.3 — Forecast normalization and combination

Upstream observation: pysystemtrade separates
[forecast scaling/capping](https://github.com/pst-group/pysystemtrade/blob/b4a25e6e1e33a54a3ecfb45c0f6db5e2b60b84f8/systems/forecast_scale_cap.py)
from [weighted combination and diversification scaling](https://github.com/pst-group/pysystemtrade/blob/b4a25e6e1e33a54a3ecfb45c0f6db5e2b60b84f8/systems/forecast_combine.py).

Gambit gap: signals and sizing are extensible, but the inspected code has no
reusable stage for normalizing multiple rule forecasts and combining them.

- [x] Add Polars stages for scaling, capping, and combining forecasts with
  fixed/equal weights first; persist each rule's contribution and availability.
- [x] Add historical estimates of weights/correlation and bounded diversification
  scaling only through P1.6. Define missing-rule renormalization, warm-up,
  minimum history, and zero-variance behavior.

Acceptance: fixed-weight fixtures match manual calculations; duplicate correlated
rules do not create unwarranted diversification credit; future data cannot change
earlier weights/scalars; output feeds the existing volatility/VaR sizers.

### P2.4 — Cost and turnover diagnostics

Upstream observation: pysystemtrade's
[account-cost stage](https://github.com/pst-group/pysystemtrade/blob/b4a25e6e1e33a54a3ecfb45c0f6db5e2b60b84f8/systems/accounts/account_costs.py)
estimates turnover and volatility-normalized costs by instrument/rule, including
roll-related holding costs.

Gambit gap: [execution-cost models](src/gambit/execution_costs.py) and accounting
already charge trades. Add diagnostics that explain cost drag and support
comparison of strategy variants, rather than duplicating those charge models.

- [x] Report gross/net returns, turnover, fees/commission, and separately
  identified slippage/impact estimates by instrument, rule, and period.
- [x] Capture pre-cost reference prices through immutable execution diagnostics;
  show slippage attribution as a decomposition of realized P&L, not a second fee.
- [ ] Add repeatable cost/participation sensitivity sweeps and buffered versus
  unbuffered comparisons, recording assumptions with each experiment. The
  deterministic case/result boundary and controlled paired fixture are complete;
  representative buffering evidence waits on P1.7's risk-admitted executable path.

Acceptance: costs reconcile to the ledger with no double counting; a zero-cost
fixture has matching gross/net results; a controlled high-turnover strategy shows
its cost drag. Sweeps never assume that higher costs universally lower P&L when
changed fills or risk decisions alter the strategy path.

### P2.5 — Batched historical and scenario risk

Upstream observation: gs-quant's
[PricingContext](https://github.com/goldmansachs/gs-quant/blob/f9ab0d283c7fb5b0eca9337338b83841e5716b2d/gs_quant/markets/core.py)
collects calculations and supports batching, futures, and keyed caching;
[risk results](https://github.com/goldmansachs/gs-quant/blob/f9ab0d283c7fb5b0eca9337338b83841e5716b2d/gs_quant/risk/results.py)
organize measures, scenarios, dates, and portfolio paths for aggregation.

Gambit gap: [calculate_risk](src/gambit/risk_measures.py) loops through measures
for one supplied exposure frame/context. A historical context declares a range,
but that function does not itself iterate dated holdings or build a risk history.

- [ ] Add an explicit bounded request executor over dated holdings, contexts,
  measures, and scenarios, returning the existing long-form Polars result schema.
- [ ] Reuse shared exposure/model work and key cached values by immutable
  holdings, data/model revisions, complete scenario parameters, measure, and
  context. Scenario names alone must not identify a calculation.
- [ ] Define cancellation, partial failures, memory limits, deterministic row
  order, and unavailable results. Begin synchronously; add concurrency only
  after parity and measured benefit, avoiding ambient global pricing state.

Acceptance: batch equals repeated single-date calculations; cache hits/misses
are correct when holdings, FX, models, or same-name shock parameters change;
failures remain visible and no date uses later holdings or observations.

### P2.6 — Nonlinear scenarios and sensitivities

Upstream observation: gs-quant's
[scenario types](https://github.com/goldmansachs/gs-quant/blob/f9ab0d283c7fb5b0eca9337338b83841e5716b2d/gs_quant/risk/scenarios.py)
include market-pattern shocks and volatility-surface slices by expiry/strike.

Gambit gap: [StressScenario.pnl_for](src/gambit/risk_reporting.py) calculates
quantity × multiplier × shocked-price difference. This supports direct price
stress, but does not itself reprice an option after changing underlying spot,
volatility, rates, or time. Patterned shocks already exist and should be reused.

- [ ] Add an owned pricing-model interface and immutable market snapshot for
  the instrument scope validated in P1.4. Implement local reference pricing first.
- [ ] Add spot/volatility/rate/time scenarios, full repricing, and typed
  sensitivities with explicit units, bump sizes, conventions, and model identity.
  Label full-revaluation results separately from linear approximations.

Acceptance: zero shock reproduces the base valuation; sensitivities match
independent finite differences within declared tolerances; large-shock and
near-expiry cases capture nonlinear effects; unsupported instruments fail clearly.
This capability remains conditional on options qualification and does not require
Goldman Sachs services.

### P2.7 — Composable strategy triggers

Upstream observation: gs-quant provides
[periodic, market/risk, aggregate, and negated triggers](https://github.com/goldmansachs/gs-quant/blob/f9ab0d283c7fb5b0eca9337338b83841e5716b2d/gs_quant/backtests/triggers.py),
including all-of and any-of condition combinations.

Gambit gap: [Strategy](src/gambit/strategy.py) and its stage graph accept user
signals/rules, but common timing and condition combinations require custom logic.

- [ ] Add small typed trigger helpers for session-aware schedules, threshold
  crossings, and all/any/not composition, adapting them to existing signals/rules.
- [ ] Define one-shot versus repeated activation, missing-data behavior,
  evaluation order, and decision-time risk snapshots; emit auditable reasons.
  Preserve ordinary callback support and deterministic stage ordering.

Acceptance: helpers match equivalent hand-written rules, behave correctly across
holidays/DST and repeated timestamps, cannot read future risk results, and retain
trade lag, pre-trade controls, and callback rollback contracts.

## External repository survey — QuantPyLib

Added to the project plan at the repository owner's request on 2026-12-30.
Reviewed the private
[`hangukquant/quantpylib` source snapshot at `b380ac98`](https://github.com/hangukquant/quantpylib/tree/b380ac98c0f3e6e4d75b8c6eca6cebccb82e2c41),
the default-branch commit dated 2026-11-25. Later repository push activity does
not establish that unmerged branch implementations are present in this snapshot.

Method: retrieved 51 selected implementation, test, build, and documentation
files and compared relevant source paths with Gambit's current implementation,
feature matrix, and accounting/replay contracts. Six dependency-light upstream
replay-stream tests passed locally. The broader upstream suite and native
extensions were not built or executed for this survey. Source presence and
upstream CI do not replace independent financial or statistical acceptance.

QuantPyLib's
[license](https://github.com/hangukquant/quantpylib/blob/b380ac98c0f3e6e4d75b8c6eca6cebccb82e2c41/LICENSE.rst)
is proprietary/all-rights-reserved. Implement the selected behaviors
independently; direct source reuse requires separate rights review under P0.4.
Keep Gambit's Polars/NumPy boundary, optional research dependencies, causal
ordering, whole-unit quantities, accounting reconciliation, and bounded work.

Existing covariance/stress overlays, FX translation, volatility/VaR sizing, and
hierarchical controls are delivered foundation, not new survey tasks. Likewise,
extend the existing point-in-time, walk-forward, forecast, executable-target,
cost-sensitivity, and factor-DAG interfaces rather than duplicate their work.
Their current merge, approval, and experimental status remains authoritative.

### QuantPyLib backlog and delivery order

QP-01–QP-05's declared first slices are **implemented and locally verified** as
of 2026-12-31; QP-06–QP-09 remain **not started**. Proposed owners for remaining
work are roles to assign before implementation; triggers are not calendar commitments. P1 applies
to the named capability, not automatically to the core package release.

| ID / priority | Improvement and first slice | Depends on | Proposed owner | Due/trigger | Status |
|---|---|---|---|---|---|
| QP-01 / P1 | Reproducible strategy randomization tests: one declared null/statistic, deterministic trial seeds, bounded execution, complete result inventory | P1.5/P1.6 interfaces and existing optimizer/provenance contracts | Quant/research + core owner (review); implementing agent under owner task authority | Before offering strategy significance claims | Initial research slice implemented locally 2026-12-31; owned lagged-sign return rule/cost reruns, synchronized block permutations, exact/Monte Carlo inference, bounded workers and complete versioned evidence; real-strategy null/domain review and hosted/release gates remain separate |
| QP-02 / P1 | Multiple-testing correction: declared strategy family, synchronized null trials, independently reviewed adjusted p-values | QP-01; P1.6 trial inventory | Quant/statistics owner (domain review); implementing agent under owner task authority | Before reporting significance after a multi-strategy search | Research implementation complete locally 2026-12-31; Holm correction independently verified against tiny closed-testing references, complete shared-path inventory and held-out/evidence boundaries; actual-family/null and production approval remain separate |
| QP-03 / P1 | Regression/feature diagnostics: explicit feature/label table, pooled fit, conditioning and influence report | P1.5/P1.6; optional research dependency | Quant/research owner (domain review); implementing agent under owner task authority | Feature-validation and factor-attribution workflow | Research implementation complete locally 2026-12-31; Statsmodels-only pooled OLS, causal publication/purge boundary, training-only preprocessing/bins, explicit uncertainty and retained influence evidence; actual-corpus/statistical and production approvals remain separate |
| QP-04 / P1 | Streaming event bars: tick-count and volume reference builders with causal availability and bounded state | Existing resampling/factor interfaces; P1.5 availability contract | Data/native owner (domain review); implementing agent under owner task authority | Event-based sampling workflow; LAT-07 input extension | First slice implemented locally 2026-12-31; exact tick/whole-trade volume policies, bounded streaming, independent batch parity and source/config/availability-backed mapped VWAP reuse; measured lower RSS with higher wall time; advanced modes/observed feed latency/production approval remain separate |
| QP-05 / P1 | Quote-bearing replay inputs and deterministic event clock: offline corpus manifest, explicit source ordering, observed exchange/receive times | P1.2/LAT-01–02 contracts; P0.3 input limits | Data + native/performance owner; implementing agent under owner task authority | Before representative native replay/queue qualification | First slice implemented 2026-12-31 with labeled synthetic fixtures: typed journals, bounded deterministic merge/clocks/continuity and BOOK/QUEUE adapters; observed-corpus/venue qualification and LAT-09 remain open |
| QP-06 / P2, conditional | Queue/impact sensitivity: independent reference comparison of two named cancellation/impact assumptions | QP-05 approved quote corpus; P2.4 sensitivity runner | Quant/execution owner | Named workload needs queue-model sensitivity | Not started |
| QP-07 / P1 for financing-dependent strategies | Financing cash-flow ledger: one signed timestamped funding/borrow/holding-charge event type | P0.2/P0.8–P0.9; P1.5; accounting/schema contract | Quant/accounting + data owner | Before claiming financing-dependent strategy economics | Not started |
| QP-08 / P2 | Constant-correlation covariance shrinkage behind the existing covariance interface | Existing covariance model; P1.6 fit boundary | Quant/risk owner | Representative out-of-sample comparison justifies another estimator | Not started |
| QP-09 / P2, conditional | One depth-impact or signed-flow factor with a checked reference and measured optional native path | Existing factor DAG/cache; owned depth or aggressor-labelled inputs | Quant/data + native owner | Named experiment requires the factor | Not started |

Default research order: QP-01, QP-02, QP-03. Run QP-04/QP-05 as a separate
data/native track when replay qualification is the immediate objective. Move
QP-07 first when the selected strategy depends materially on financing costs.
QP-06/08/09 require a named workload before implementation. Preserve current
defaults until evidence supports an explicit adoption decision.

QP-01–QP-05's initial implementations are complete. QP-05's synthetic first
slice does not supply an approved observed quote/receive-time corpus for QP-06
or LAT-09. Actual corpus and venue qualification remain on the data/native
track. Prioritize QP-07 for a named
financing-dependent strategy; QP-06/08/09 retain their workload triggers.
QP-01 alone does not supply family/selection-adjusted p-values or
close the deferred CI stabilization and production gates.

### QP-01 — Reproducible strategy randomization tests

Source observations: `BaseAlpha.hypothesis_tests` in
[`alpha.py`](https://github.com/hangukquant/quantpylib/blob/b380ac98c0f3e6e4d75b8c6eca6cebccb82e2c41/quantpylib/simulator/alpha.py)
and eligibility-aware shufflers in
[`quant_stats.py`](https://github.com/hangukquant/quantpylib/blob/b380ac98c0f3e6e4d75b8c6eca6cebccb82e2c41/quantpylib/simulator/quant_stats.py)
separate timing, asset-selection, decision, and market-data randomization.
Gambit's performance metrics and bootstrap confidence helper do not supply a
declared strategy null test.

- [x] Add a research-only API over explicit timestamped inputs or an owned
  backtest factory; begin with one reviewed null and statistic. Distinguish
  fixed-position diagnostics from full strategy refits/reruns, including costs.
  Declare eligibility, cross-asset dependence, and block/session assumptions.
- [x] Derive deterministic trial seeds from a caller-owned generator/master seed
  and stable trial IDs. Bound trials, workers, memory, and cancellation time;
  reuse existing worker infrastructure. Persist input/model/strategy identities,
  null/statistic definitions, planned/completed trials, failures, and uncertainty.

Implemented 2026-12-31 under the owner's explicit QP-01 request. The owned
`LaggedSignReturnStrategy` recomputes one-bar-lag sign positions, equal-asset
weights, entry/flip costs and terminal liquidation on each synthetic return
history. One-sided mean net period return is tested against synchronized uniform
return-row permutations within predeclared contiguous blocks. Block eligibility
is constant, block/eligibility publication precedes decisions, and original
returns must be available at their declared closes. This is an explicit
return-rule rerun, not a fixed-position shortcut or general order-engine/refit API.

`RandomizationData`, `RandomizationConfig`, `StrategyRandomizationRunner` and
`RandomizationResult` retain owned snapshots and a complete stable-ID/seed trial
inventory. Exact enumeration is capped before construction; Monte Carlo uses
PCG64 per trial without global reseeding. Ties and the observed identity enter
the finite-sample p-value; any failed/cancelled/unstarted job suppresses inference.
The shared bounded POSIX worker path is also opt-in for finite non-adaptive
Optimizer runs. It enforces startup/trial/total deadlines, bounded in-flight
work and sampled owned-worker RSS, with bounded termination and retained errors.
Default optimizer scheduling is unchanged.

Version-1 atomic exclusive bundles contain canonical/checksummed JSON and bounded
numeric NPY snapshots, all configuration/environment/strategy/input identities,
outcomes and reconciled summaries. No pickle/model execution or archive extraction
is used. Tiny exact counts/costs, deterministic process/prefix equality,
availability/eligibility/mutation rejection, real crash/hang/RSS/cancellation
faults and malformed/partial persistence are verified. The owned two-asset
synthetic example retains all 99 null trials plus observed; its result is a
method demonstration, not a claim about a traded strategy.
See [QP-01 implementation and evidence](documentation/research/qp01_randomization_2026-12-31.md).

Acceptance: tiny enumerable cases match exact counts; finite Monte Carlo
correction includes the observed case; sequential/process results agree for the
same trial IDs; failures cannot be dropped silently; input mutation, future
leakage, and eligibility violations fail tests. Quant/domain review must accept
the null interpretation for any real owned strategy. Engineering completion does
not make arbitrary serially dependent rows exchangeable or correct strategy-family
selection; QP-02 remains separate. Do not inherit upstream global-random reseeding.

### QP-02 — Correction for testing a strategy family

Source observation: `marginal_family_test` and `stepdown_algorithm` in
[`quant_stats.py`](https://github.com/hangukquant/quantpylib/blob/b380ac98c0f3e6e4d75b8c6eca6cebccb82e2c41/quantpylib/simulator/quant_stats.py)
compare randomized criterion vectors across a strategy family. A selected
optimizer winner needs evidence distinct from a single predeclared test.

- [x] Persist the full declared candidate family, selection rule, failed
  candidates, and shared resampling design alongside P1.6 experiment evidence.
  Use synchronized null realizations where required by the reviewed method;
  keep untouched held-out evaluation separate from selection and inference.
- [x] Implement a reviewed correction with explicit dependence/exchangeability
  assumptions and expose adjusted results without claiming unsupported
  error-rate control.

Implemented 2026-12-31 under the owner's explicit QP-02 request. The owned finite
family varies lag, direction and turnover costs of equal-asset lagged-sign rules.
Each shared null realization permutes synchronized within-block return rows once
and recomputes every candidate's positions and costs. Stable trial seeds do not
depend on candidate order, family membership, worker count or later trial-budget
extension. Selection maximizes observed mean net return with lexical ID ties.
All member/trial outcomes, including failures and unstarted work, remain in a
complete rectangular inventory; any incomplete evaluation suppresses inference.

Holm's sequential Bonferroni adjusted p-values are independently checked against
closed testing over tiny-family intersection hypotheses and optional statsmodels.
Holm allows arbitrary between-test dependence provided each true-null marginal
p-value is valid. Marginal permutation validity still requires the declared
block-exchangeability null. No subset-pivotality, FDR or undeclared-search claim
is made. Monte Carlo tail bounds use simultaneous Hoeffding/union coverage.

Explicit selection-evidence SHA-256 references can bind the separate family
artifact alongside a P1.6 manifest without changing that experiment's trials or
failures. References attest provenance, not automatic verification that an
external family was complete. Inputs at/after an explicit untouched final held-out
boundary are rejected. Version-1 atomic bundles retain all declared members,
selection/held-out references, configuration/source/input identities and outcomes;
loading strictly reconciles inventories and summaries. QP-01 is unchanged.
See [QP-02 implementation and evidence](documentation/research/qp02_family_2026-12-31.md).
Independent quant/statistics approval of an actual complete family and its null
interpretation remains a domain gate; engineering/reference verification does
not grant that approval or production qualification.

Acceptance: independent tiny-family references; ties/constant statistics;
single-member reduction; family/order invariance; appropriate monotonic adjusted
values; explicit missing/failure handling; deterministic seed replay. The
inspected upstream default callback creates a permuted copy but runs the
original member: implement and test the intended experiment independently.

### QP-03 — Regression and feature diagnostics

Source observation:
[`GeneticRegression`](https://github.com/hangukquant/quantpylib/blob/b380ac98c0f3e6e4d75b8c6eca6cebccb82e2c41/quantpylib/simulator/models.py)
implements pooled OLS, binning, conditioning, variance-inflation, and influence
diagnostics. Gambit's K-ratio is not a general feature/forward-label workflow.

- [x] Accept explicit Polars feature/label columns through a numeric matrix
  boundary to the existing optional statsmodels dependency. Retain timestamp,
  symbol/row identity, feature availability, label horizon, fit cutoff, and
  missing-data decisions. Keep forward labels outside causal feature access.
- [x] Fit preprocessing/bin cutpoints only on training data; report coefficients,
  the uncertainty method, conditioning, leverage, and influence in a versioned
  research artifact. Review robust/HAC/clustered inference where appropriate.
  Outcome-based bins remain descriptive, not out-of-sample rule evidence.

Implemented 2026-12-31 under the owner's QP-03 request and explicit Statsmodels-
only statistics preference, guided by production-project-template's Python,
statistical-analysis and bounded verification guidance. The owned Polars snapshot
declares feature/label units, UTC clocks, publication/horizon columns and row/
symbol/source identities. Features cannot publish after their observation; only
complete labels published by the fit cutoff enter training. All purged, missing,
excluded, evaluation and unseen rows remain visible; feature-only access excludes
forward labels. Later rows use frozen training scaling, cutpoints, mean-response
baseline and OLS coefficients. Bins and label associations remain descriptive.

Statsmodels supplies OLS, covariance/tests/intervals, VIF and classical OLS
influence at an explicit NumPy design boundary. Coefficients/covariance return in
original units. Constants are explicitly dropped; nonunique singular fits and
unsupported uncertainty have no coefficient inference. HC3 requires independent
observations and is suppressed for overlapping serial labels; HAC is restricted
to one regular series with explicit adequate horizon lags; one-way cluster/t
inference declares group independence and small-sample corrections. No automatic
dependence proof, strategy-selection correction or final-assessment claim is made.

Version-1 atomic JSON/Arrow evidence retains original inputs, all row decisions,
plan/configuration/training/source identities, preprocessing, coefficients,
conditioning/VIF/correlations, influence and individual later predictions. It
loads without importing Statsmodels or reconstructing executable models. Analytic
coefficients, independent sandwich/QR/leave-one-out references, future mutation,
singularity/missing/overlap and hostile persistence cases pass. The owned synthetic
example exposes a planted influential row without deleting it and includes a
self-contained plot. See [QP-03 implementation and evidence](documentation/research/qp03_regression_2026-12-31.md).
Actual-data estimand, dependence, stability, independent quant/research review and
production promotion remain separate gates. Existing stabilization is deferred.

Acceptance: known-coefficient references; singular/constant regressors;
non-finite/missing data; overlapping labels; future-mutation tests; training-only
preprocessing; deterministic reports; a visible influential-observation example.
Upstream cross-sectional/time-series fit branches are placeholders and its
advertised factor-analysis call lacks the referenced implementation at this
snapshot; they are not completed functionality to adopt.

### QP-04 — Streaming event bars

Source observation:
[`bars.pyx`](https://github.com/hangukquant/quantpylib/blob/b380ac98c0f3e6e4d75b8c6eca6cebccb82e2c41/quantpylib/hft/bars.pyx)
implements streaming OHLC/count/volume/VWAP state and time, tick, volume,
notional, signed, adaptive, and distance triggers. Gambit's time resampling and
tick summaries do not provide this event-bar family.

- [x] Start with independent tick-count/volume reference builders; streaming
  and batch inputs must agree. Define threshold/overshoot, split-trade,
  partial-tail, empty-interval, duplicate, and late-event policies before adding
  signed/adaptive modes. Bound output retention and active-symbol state.
- [x] Use integer nanosecond timestamps and explicit completed-bar availability.
  A bar's opening time must not expose its eventual high/low/close early.
  Include source/configuration identities in existing factor-cache keys.

Implemented 2026-12-31 under the owner's QP-04 request. The owned first slice
uses positive integer price ticks, nonnegative quantity lots, declared scales,
global increasing source sequence and nondecreasing event/publication nanoseconds.
Equal times retain sequence order. Duplicate, late and backward-publication input
is rejected. Tick bars include zero-quantity records with nullable zero-volume
VWAP; volume bars ignore them for aggregation. Whole crossing trades retain
overshoot, never split and never carry excess into the next bar. No empty/session
bars are inferred. Exact quantity/notional sums define physical VWAP.

Completed availability is the closing input's publication. Explicitly emitted
incomplete tails are available only at terminal finish time; dropped tails retain
accounting. Source/configuration are fixed for a builder. Its all-seen symbol
registry and output queue are capped; a capacity/arithmetic/order rejection
does not consume that trade, and chunks expose their accepted prefix. Finish
preflights all tails atomically. Bounded frame adapters and an independent offline
partition/reduce reference agree across chunks, interleaving and equal times.
The existing FactorNodeIdentity/PolarsFactorDagExecutor path caches nonnull VWAP
with source/configuration and exact availability-axis fingerprints; integer
timestamps remain outside float-only mapped storage.

Hand/Fraction cases, overflow/backpressure retries, tail lifecycle, late/duplicate
input, churn/retention, prefix/future causality and actual cache reuse pass. Python
3.10–3.12/Linux and wheel/sdist evidence is retained. Controlled 200,000-event
synthetic and checksum-verified local BTC sample pipelines match exactly and show
about 48–52% lower peak RSS with 1.72–1.97x higher wall time for streaming versus
the offline reference. Timings cover fixed-point Parquet checksum/decode through
bars and a causal-axis feature; raw archive conversion/cold I/O are separate.
The trade-only sample uses an explicit zero-delay event-time publication convention,
not observed receive latency or QP-05/FIFO qualification. No raw market corpus is
committed. See [QP-04 implementation and evidence](documentation/research/qp04_event_bars_2026-12-31.md).
Actual source/publication assumptions, advanced sampling modes, predictive value,
native optimization and production promotion remain separate.

Acceptance: hand-derived threshold and VWAP cases; zero volume/large trades;
interleaved symbols/equal timestamps; chunk-size invariance; memory bounds;
prefix/future-mutation causality; measured whole-pipeline benefit on owned data.
Alternative sampling does not itself prove independence or predictive value.

### QP-05 — Quote-bearing replay and deterministic event time

Source observations:
[`QBNReplay` / `ReplayRuntime`](https://github.com/hangukquant/quantpylib/blob/b380ac98c0f3e6e4d75b8c6eca6cebccb82e2c41/quantpylib/hft/replay.py),
[`ReplayWrapper`](https://github.com/hangukquant/quantpylib/blob/b380ac98c0f3e6e4d75b8c6eca6cebccb82e2c41/quantpylib/hft/replay_wrapper.py),
and L0 archives distinguish exchange/client time, deterministic source/record
ordering, timers, and separate order/cancel/response/private-event latency paths.
Gambit's Binance trade-only benchmark cannot supply missing quotes or observed
receive latency for FIFO qualification.

- [x] Define an offline quote/trade corpus manifest with observed timestamps,
  source IDs/physical ordinals, scales, quality flags, and rights/retention
  metadata. Implement a reference merge/clock and snapshot/delta continuity
  checks. Missing fields must fail or remain explicitly unsupported.
- [x] Adapt matching semantics to existing `BOOK_DTYPE`/`QUEUE_DTYPE` interfaces;
  separate modeled latency paths where required. Keep any importer independent
  of live exchange wrappers. Choose existing Arrow storage or a typed journal
  from requirements, not by adopting upstream formats automatically.

Acceptance: stable multi-source/equal-time ordering; exchange/client causality;
gaps/duplicates/backward records; chunk/replay determinism; corrupt/truncated
inputs; cross-language golden cases if a binary format is selected; bounded
decompression, all buffering, and shutdown; cancel/fill races when modeled;
complete loader/replay measurements. Late drops must invalidate qualification
unless an explicit contract permits them. Bound projection/fanout retention as
well as reorder queues. LAT-09 remains experimental until its own gates pass.

Implemented 2026-12-31 under the owner task authority, using **labeled synthetic
fixtures** at the owner's explicit direction. Typed strict UTF-8 JSONL journals
and canonical versioned/checksummed manifests require explicit integer exchange
and receive nanoseconds, source priorities/physical ordinals, scales, quality
and rights metadata. No missing timestamp fallback or fabricated observed-corpus
claim is made. Deterministic receive-time merge and prefix clocks enforce strict
per-instrument snapshot/delta sequence continuity; atomic trade/post-book records
project one-to-one into the existing native ABI. All sources are verified on
retained descriptors before output and checked again at EOF. Early close, source
mutation or validation failure cannot publish successful qualification. Reader,
depth, output, file and native-audit budgets are explicit. The private-engine
runner returns native results only after complete validation. Nonzero
cancel/response/private-event latency, unpaired trades, compression, FX conversion
and sequence reset repair are explicitly unsupported. Independent references,
real native oracles and bounded whole-pipeline evidence are retained in
[QP-05 implementation and evidence](documentation/research/qp05_quote_replay_2026-12-31.md).
**Observed-corpus/clock validation and venue/LAT-09 approval remain open.**

### QP-06 — Queue and impact assumption sensitivity

Source observation:
[`ReplayOrderBook`](https://github.com/hangukquant/quantpylib/blob/b380ac98c0f3e6e4d75b8c6eca6cebccb82e2c41/quantpylib/hft/replay_orderbook.py)
makes public/private liquidity overlap and cancellation-location policies
explicit. Gambit's conservative FIFO default retains queue-ahead after quote
cancellations and supports one active order per instrument.

- [ ] On a QP-05-approved corpus, compare two named queue/impact assumptions in
  an independent small reference model. Reuse P2.4 to report fill, turnover,
  cost, and P&L sensitivity while retaining model/input/strategy identities.
  Keep the conservative default and distinguish assumptions from venue truth.

Acceptance: liquidity conservation, no double-counted depth or reused trade
volume, integer accounting, partial fills, modify/cancel sequences, same-time
races, and adversarial depth changes. Public L2 does not establish actual queue
position; greater model complexity is not independent execution evidence.

### QP-07 — Financing cash-flow ledger

Source observation: holding charges and historical funding inputs in
[`alpha.py`](https://github.com/hangukquant/quantpylib/blob/b380ac98c0f3e6e4d75b8c6eca6cebccb82e2c41/quantpylib/simulator/alpha.py)
address economics excluded by Gambit's automatic accounting. Fill-based charges
do not model a position accruing costs without a trade.

- [ ] Define one immutable signed cash-flow event type with account/instrument,
  currency, effective and publication times, rate basis, position eligibility,
  and source revision. Obtain the sign/calendar policy before implementation.
- [ ] Integrate events failure-atomically with account equity and a persisted,
  versioned ledger. Specify bundle migration; retain result compatibility.
  Do not represent financing as zero-quantity trades or duplicate slippage.

Acceptance: independent long/short payer/receiver ledgers; unchanged prices and
no trades with nonzero financing; payment-boundary position changes; weekends
and irregular intervals; missing/future/revised rates; FX/multipliers; rollback,
save/load, and equity reconciliation. Upstream's zero-return fee shortcut and
return-series funding adjustment are not accounting contracts to inherit.

### QP-08 — Alternative covariance shrinkage

Source observation:
[`quant_popt.ledoitwolf_cc`](https://github.com/hangukquant/quantpylib/blob/b380ac98c0f3e6e4d75b8c6eca6cebccb82e2c41/quantpylib/simulator/quant_popt.py)
targets constant correlation. Gambit already supports diagonal shrinkage.

- [ ] Add an optional independently validated estimator behind
  `CovarianceRiskModel` / immutable `CovarianceEstimate`, retaining symbol order,
  as-of/annualization, complete-case policy, and fit metadata. Preserve the
  existing default; select the new estimator through P1.6 training-only fits.

Acceptance: published-method reference; symmetry/PSD; single instrument, zero
variance, identical assets and short histories; no input mutation; causal fit;
out-of-sample risk calibration and turnover comparisons on a named workload.
Handle degenerate denominators explicitly rather than copying the upstream
input-mutating centering/estimation path.

### QP-09 — Depth-impact and signed-flow factors

Source observations:
[`cfeatures.pyx`](https://github.com/hangukquant/quantpylib/blob/b380ac98c0f3e6e4d75b8c6eca6cebccb82e2c41/quantpylib/hft/cfeatures.pyx)
and `features.py` extend summary tick statistics with depth-impact prices, VAMP,
worst consumed price, and signed trade imbalance.

- [ ] Select one demanded factor, implement a checked NumPy reference, and
  register it through the existing factor DAG/cache identity contract. Require
  owned depth inputs or explicit aggressor semantics. Add a native path only
  after correctness and whole-pipeline measurements justify it.

Acceptance: empty/one-sided books; zero/negative/non-finite values; sortedness
and duplicate levels; insufficient depth; exact partial-level consumption;
units; prefix causality; chunk/reference parity; bounded memory and measured
benefit. Insufficient depth cannot be reported as a fully executable price.

## Python and native speed improvement backlog — 2026-12-31

Added at the repository owner's request after a survey of the existing local
checkout, including its retained provenance/FIFO/input improvements. Profiles
covered accounting, example setup, and point-in-time reads. Separate Cython and
C++ prototypes were built outside the checkout; production source and the active
extensions were unchanged. Native microbenchmarks are not end-to-end speedups.

SP-01–SP-09 are **implemented and locally verified** as of 2026-12-31. SP-09's
numerical engineering and owned-profile prerequisites are complete within its
declared domain; independent financial/release and hosted gates remain separate.
The survey/prototype stage is
complete where stated; retained earlier optimizations are not new tasks. Proposed
owners for remaining work must be assigned before implementation. P1 applies to the affected
scaling/capacity boundary; these rows do not create universal release blockers.

### Speed backlog and adoption order

| ID / priority | Optimization | Current evidence | Proposed owner | Due/trigger | Implementation status |
|---|---|---|---|---|---|
| SP-01 / P1 | Group sorted trade batches once by timestamp | 1,024-fill complete admission 483.14 → 29.38 ms (93.92% reduction); frame parity and memory controls passed | Core/accounting owner (review); implementing agent under owner task authority | Before large historical fill batches meet a scaling budget | Implemented locally; platform CI and financial/release review remain separate |
| SP-02 / P1 | Journal affected accounting state instead of copying full histories | 500 streamed fills: 235.81 → 25.16 ms; admission RSS 324.84 → 72.70 MiB; candidate completed 8,000 fills within the same 512 MiB ceiling | Core/accounting owner (review); implementing agent under owner task authority | Before dense streamed execution meets time/memory budgets | Implemented locally; platform CI and financial/release review remain separate |
| SP-03 / P2 | Resolve bundled example input explicitly | Ten fresh-process root pairs: setup 81.62 → 13.23 ms (83.79% reduction); nine-frame parity, foreign CWD, missing-input and notebook controls passed | Examples/core owner (review); implementing agent under owner task authority | Example and optimization setup cleanup | Implemented locally; supported-platform CI and existing release review remain separate |
| SP-04 / P2 | Give the Cython FIFO append index a native type | Actual complete append-4,096 kernel 39.29 → 17.58 µs (55.25%); accounting 48.60 → 48.59 ms (0.03%); retained open-lot control −0.99% kernel / +0.02% accounting within 5% tolerance; allocation/cleanup prerequisite verified | Native/accounting owner (review); implementing agent under owner task authority | Representative FIFO workloads justify a full-extension experiment | Implemented locally; supported-platform CI and independent financial/release review remain separate |
| SP-05 / P1 for factor throughput | Reuse the existing tick instrument-map iterator | Actual 8-ID extension: complete pipeline time −3.55% direct / −5.41% original ring; exact snapshots, ASan/UBSan and SPSC TSan pass; one-ID control investigated | Native/performance owner (review); implementing agent under owner task authority | Improve a measured direct/ring factor-processing budget | Implemented locally; supported-platform CI and independent review remain separate |
| SP-06 / P1 for repeated causal reads | Fuse point-in-time lookups | 50 prior reads: 250 → 50 native collections; time −33.33% / −36.22% at 1k/10k rows; complete traded strategy −9.90% / −12.76%; exact/window/oracle/provenance and RSS controls pass | Data/core owner (review); implementing agent under owner task authority | Point-in-time callbacks become a repeated-read bottleneck | Implemented locally; supported-platform CI and independent financial/release review remain separate |
| SP-07 / P2 | Stream portfolio grids without dense cross-grid indexes | Complete disjoint portfolio time −79.39% at 32×512 / −89.49% at 64×1,024; large RSS −20.25%; overlap/aligned/single/bounded controls improve; exact tables/provenance/heartbeat traces pass | Portfolio/core owner (review); implementing agent under owner task authority | Owned many-strategy/sparse-grid workload shows index cost | Implemented locally; supported-platform CI and independent financial/release review remain separate |
| SP-08 / P2 | Reuse CSV scratch and resolve parser dispatch once per schema | Bundled 47,931-row actual-extension full CSV wall −11.18% primary / −9.99% confirmation, ZIP about −8%; C++ allocations 48,108 → 175; exact outputs, limits and cleanup verified | Native/data owner (review); implementing agent under owner task authority | Owned bundled CSV/ZIP parse/prepare profile completed | Implemented locally; hosted CI stabilization explicitly deferred, independent security/release review remains separate |
| SP-09 / P2 | Fuse option price/Greek batch calculations | Owned 47,812-option chain: complete final fused vs native unfused time −46.90%, CPU improved, RSS unchanged; original-API path −85.27%; independent numerical corpus, broadcast/ownership/allocation-failure and sanitizer controls pass | Native/quant-pricing owner (review); implementing agent under owner task authority | P1.4 numerical engineering slice and owned-chain profile completed | Implemented locally; options remain experimental, settlement approval and independent financial/hosted/release qualification remain open |

SP-01–SP-09 are implemented locally. SP-09 qualifies and profiles the declared
European positive-input pricing domain without approving settlement/lifecycle.
Existing CI stabilization remains deferred at the owner's request; its blockers
remain open. Retain
SP-04’s negative control and distinguish its native gain from negligible accounting
improvement. SP-06 query fusion meets its rubric; defer an index/cache until a
larger owned workload establishes a remaining bottleneck.

### SP-01 — One-pass timestamp grouping

Evidence: `ContractPNL._add_trades` scans every batch trade for each unique
timestamp after `Account.add_trades` has sorted the batch. Alternating constant-
price batches of 128/256/512/1,024 fills took median 10.60/35.28/123.24/464.40 ms.
The original 1,024-fill grouping comprehension consumed 461.75 ms of 511.09 ms
profiled admission time. This historical survey motivated the change below.

- [x] Group timestamp runs once while preserving stable within-time execution
  order and timestamp-unit equality/normalization. Retain public validation,
  exception behavior, and the existing FIFO kernel.

Implemented 2026-12-30 using adjacent-run grouping and the existing common-unit
NumPy ledger keys. The independent FIFO prefix corpus, repeated/mixed-unit
timestamps, interleaved symbols, signed fees/commissions, multipliers, late
multi-symbol error/interruption/overflow rollback, empty input and chronology
checks pass. The complexity regression fails on the original quadratic scan
and passes on the candidate. Full local suite: 2,361 passed; financial mutation
gate: 10/10 killed; remaining local quality and packaging gates passed.

Complete-admission bulk medians for 128/256/512/1,024 fills were
10.75/35.71/128.72/483.14 → 3.62/7.30/14.68/29.38 ms. At 1,024 fills,
admission high-water RSS was 73.62 → 73.68 MiB. Streamed controls retain SP-02's
snapshot cost; an additional ten-pair streamed-500 confirmation regressed only
0.46%, with comparable RSS. All accounting exports and nine AAPL replay frames
matched. The 512 MiB ceiling was unchanged; the survey's aborted streamed-1,000
case was not retried. See the
[complete report, raw timings/memory, frozen plan and verification record](documentation/performance/timestamp_grouping_2026-12-30.md).

Acceptance: independent accounting/FIFO oracle; repeated and mixed-unit
timestamps; interleaved symbols; fees/multipliers; numeric failure and rollback;
measured full-admission scaling and memory. Do not claim kernel-only savings as
complete backtest improvement. These local checks pass; supported-platform CI,
independent financial review and production/release approval are not inferred.

### SP-02 — Affected-state rollback journal

Evidence: `Account._snapshot_trade_state` copies prior account/date/cache state;
`ContractPNL._snapshot_state` copies complete affected contract histories and
lots. At 500 single-fill admissions, snapshotting consumed 162.86 of 261.45 ms
profiled time. Three-repetition worker peaks increased from 83.8 MiB at 125 fills
to 324.1 MiB at 500. A 1,000-fill diagnostic was stopped at 518.9 MiB sampled RSS;
it is not a completed timing case or a universal backtest memory claim.

- [x] Record appended lengths, new mappings/contracts, overwritten entries,
  affected cache suffixes, and prior lot state, then commit or restore only
  affected changes. Use ordered range operations for invalidation. Retain
  detached trade/order/property snapshots and all failure-atomic guarantees.

Implemented 2026-12-30 with append frontiers, first-touch ordered undo,
date/group/history lengths, new registrations and defensive FIFO lot copies.
Valuation reads through the account enlist affected ledgers; nested admission
is explicitly rejected. Mixed-unit undo preserves original key units, including
epoch hash collisions. Recoverable partial sorted-index allocation failures
receive failure-only index repair. Forty new regression cases cover callback,
interruption, arithmetic and allocation faults, expiry, partial fills, same-time
updates, cache gaps, detached terms and retry usability. Six seeded model cases
exercise 600 ordered-map traces. Full gate: 2,401 passed, 10/10 financial mutants
killed; lint/types/coverage/native warnings/docs/notebooks/package checks passed.

Final 86-worker campaign: streamed 125/250/500 admission medians
20.82/66.53/235.81 → 6.30/12.75/25.16 ms. At 500 fills, admission high-water
RSS fell 324.84 → 72.70 MiB (77.62%); wall time improved 89.33%. Candidate-only
1,000/2,000/4,000/8,000 fills completed at 49.52/101.55/210.45/449.12 ms;
8,000-fill median admission RSS was 147.63 MiB. All accounting exports and nine
AAPL frames matched, and extracted-wheel admission/rollback passed. Limits and
GC behavior were unchanged; the historical aborted 1,000-fill baseline was not
rerun. Bulk controls retain 1.59–3.29% median overhead. The initial existing-
ledger control's 6.07% regression, profile and source correction are retained
alongside the final measurements in the
[complete report and verification record](documentation/performance/rollback_journal_2026-12-30.md).

Acceptance: `Exception`/`BaseException`, callback/allocation failures,
multi-symbol and same-timestamp batches, cache restoration, expiry, partial fills,
and exact equity reconciliation. Measure time/RSS beyond the diagnostic sizes.
Do not suppress rollback/garbage collection or raise limits to manufacture a pass.
These local criteria pass; supported-platform CI, independent financial review
and release approval remain separate. Open-lot work and exceptional index repair
retain their documented scaling limits; this does not establish universal capacity.

### SP-03 — Explicit example input location

Evidence: `examples/notebooks/build_example_strategy.py` recursively discovers
the known bundled AAPL file. A process-only explicit-path prototype reduced
factory median 78.62 → 13.28 ms; complete factory-plus-run median was 125.17 →
59.96 ms, calculated per worker. All nine frame hashes matched across eight
ordinary/profile workers. Engine run medians remained about 46.6 ms.

- [x] Resolve from the example module's location, optionally accept an explicit
  input override, and update any canonical notebook/generated source together.

Implemented 2026-12-30 with a canonical module-relative `data/AAPL.csv.gz` path
and an explicit `FileNotFoundError` containing the intended filename. No new
override parameter was needed. The helper is the sole factory definition;
reporting/optimization notebooks import it. Generated-cell markers and bundled
input bytes remain unchanged. Three loader regressions fail on the original
helper and pass on the candidate, including a misleading CWD input and missing/
directory paths. Full gate: 2,404 tests passed, 10/10 financial mutants killed;
lint/types/coverage/native/docs/notebook/package gates passed.

The 35-worker bounded campaign retained all nine output frames at default and
two non-default parameter pairs (20/16/26 trades), plus foreign-CWD parity.
Repository-root setup median fell 81.62 → 13.23 ms (83.79%); per-worker complete
factory-plus-run median fell 127.21 → 58.49 ms. Notebook-directory setup remained
13.36 → 13.25 ms; engine and RSS controls passed. These are local discovery/setup
savings, not an execution-engine speedup or a universal startup guarantee.
See the [complete report, raw timings and verification record](documentation/performance/example_input_2026-12-30.md).

Acceptance: same input, parameters and result frames; correct behavior from
another working directory and on missing input; notebook/source cleanliness;
fresh-process setup measurements. Describe this as setup savings, not an engine
optimization, because directory contents affect recursive-search cost. Local
criteria pass; supported-platform CI and existing release approval remain separate.

### SP-04 — Typed Cython append indexing

Historical screen: generated C++ boxed/reconverted the untyped append index.
The isolated prototype gained 52.98% at 4,096 appends but its large-open/one-new-lot
control regressed 6.13%; that screen alone did not justify adoption.

- [x] Change only the append index declaration to `Py_ssize_t` in the actual
  extension; inspect generated C++; measure complete native calls, public
  accounting, sparse/dense/open-lot controls and process peak RSS.
- [x] Verify independent FIFO parity, numeric/index limits, both raw allocation
  failures, both output allocation failures, cleanup, Account rollback and retry.
  The tests exposed original null-allocation crashes and exception-path leaks;
  checked allocation/capacity, `LONG_MIN` rejection and unconditional cleanup are
  a separately recorded prerequisite shared by both measured variants.

Completed locally 2026-12-30: ten alternating fresh-process pairs per eight cases
(160 workers) give 39.29 → 17.58 µs for 4,096 appends (**55.25%**) but only
48.60 → 48.59 ms for complete accounting (**0.03%**). The retained 2,048-open/
one-new-lot control is **0.99% slower native / 0.02% faster accounting**, within
the predeclared 5% tolerance. The offset control is 3.09% slower; sparse accounting
is 2.22% slower. No median wall/CPU/RSS control exceeds 5%. All native/table
hashes agree, so the candidate is retained without claiming an accounting speedup.

Both full release variants pass 29 oracle/boundary tests. The actual ASan/UBSan
candidate passes 69 financial/native/rollback tests and ten instrumented
allocation/limit/rollback cases; release passes the same ten fault cases. Local
raw allocation counters balance; hosted Linux LSan qualification remains separate.
The full quality gate passes 2,427 tests, 10/10 financial mutation controls,
native warning audit and artifact checks; the wheel independently passes 29
oracle/boundary tests and its sdist source matches. See the
[SP-04 report and complete raw results](documentation/performance/fifo_index_2026-12-30.md).

Acceptance: independent FIFO/oracle parity, numeric/index boundaries, capacity
and allocation failure, exception cleanup, and complete-accounting time/RSS
nonregression within the declared tolerance. Local criteria pass; supported-platform
CI, independent native/accounting review (including explicit new limit errors)
and existing release approval remain separate. Workspace reuse and GIL changes
require separate evidence.

### SP-05 — Reuse the tick-factor lookup result

Evidence: `TickFactorProcessor::process` finds the previous instrument price,
then performs another lookup through `operator[]` to update it. An extracted
actual-loop prototype updated the found iterator, inserting only on a miss.
Five alternating pairs over 262,144 events gave 15.56%, 27.58%, and 21.97% median
paired reductions for 1/8/4,096 instrument IDs; aggregate and map state matched.
Those were extracted-loop observations; the actual extension results follow.

- [x] Validate the minimal iterator-update change through the actual direct-
  array and original-ring APIs. Preserve arbitrary instrument IDs, first/zero-
  price behavior, arithmetic ordering, sequence accounting, and C++11 support.

Implemented 2026-12-30: update the found iterator, `emplace` only on a miss.
Full before/after factor extensions were built with matching C++11/`-O3` flags;
only `tick_ring.cpp` differs in their native sources. Fourteen new direct/ring
cases cover independent prefix and hand-calculated snapshots, sparse/zero/max
IDs, map growth, per-instrument probes, zero/negative prices, sequence gaps/wrap
and numeric boundaries. Candidate and ASan/UBSan suites each pass 47 focused
tests; standalone original-SPSC TSan passes 1.8 million records. Full local gate:
2,418 tests, 10/10 financial mutants, remaining quality/packaging gates passed.
The built wheel passes all 14 new cases; hosted sanitizers include them.

An 80-worker, 1,048,576-event warm-file campaign measured complete load/hash/
replay/verification/output time, replay time, CPU, peak RSS and batch queue age.
At eight IDs, complete wall medians were 31.18 → 30.07 ms direct and
51.83 → 49.03 ms through the original ring (3.55%/5.41% reduction); loaded-input
replay improved 22.99%/12.34%. Ring batch-age p99 fell 180.74 → 167.69 µs;
memory remained comparable. All 40 paired snapshots and input identities match
exactly. The initial one-ID ring CPU regression (+9.46%) remains retained; a
single predeclared 20-pair confirmation did not reproduce it (complete CPU
−4.72%, complete wall −3.23%). The 512 MiB ceiling, original ring, waits and GC
were unchanged. See the [complete results, control investigation and sanitizer
evidence](documentation/performance/tick_iterator_2026-12-30.md).

Acceptance: complete snapshots and input identity, new/sparse/zero IDs, numeric
boundaries, ASan/UBSan/TSan where applicable, memory, and full replay throughput/
age/CPU measurements. A dense array indexed by unbounded IDs is not an equivalent
replacement. An extracted-loop gain is not a full pipeline gain. Local criteria
pass; source-matched supported-platform CI and independent review remain separate.
These short synthetic factor replays do not waive LAT-09 statistical/production
qualification, establish per-tick tail latency, or qualify a general strategy.

### SP-06 — Fewer point-in-time query operations

Historical diagnostic: `_eligible` eagerly filtered, sorted, resolved revisions
with `unique` and sorted again. Fifty prior reads triggered 250 collections and
took 26.84/28.32 ms at 1,000/10,000 rows; no candidate was measured in that screen.

- [x] Fuse filter/sort/ordered revision selection into one lazy query/collection.
  The final sort is redundant because ordered unique preserves the already
  sorted observation blocks. Prior reads omit an internal lower bound rather
  than querying the dataset-wide minimum on every call.
- [x] Verify exact/prior/window parity against an independent Python oracle,
  delayed/later revisions, shuffled and backward/repeated queries, missing/stale
  policies, input/result ownership and provenance; compare complete traded
  strategies and separately record setup, CPU and process peak RSS.
- [x] Evaluate whether an index or bounded adapter cache is necessary: fusion
  meets the declared rubric, so defer additional storage/state until an owned
  larger workload demonstrates a remaining cost.

Completed locally 2026-12-31. Ten alternating fresh-process pairs per eight cases
(160 workers) reduce 50-prior-read time **7.823 → 5.216 ms (33.33%)** at 1,000
rows and **9.111 → 5.810 ms (36.22%)** at 10,000 rows. Complete 24-heartbeat
traded strategies improve **9.90% / 12.76%**. Exact/window reads improve
10.93–14.41%; every operation wall/CPU median improves. Native collection count
is one/read, versus four exact/window or five prior. Maximum median RSS increase
is 0.313 MiB (0.392%); construction/setup controls pass. This matched campaign
uses different diagnostic fixtures from the earlier survey; absolute old/new
screen timings are not comparable.

Both original and candidate pass 33 causal tests. Full result tables, indicators,
counters and input/configuration identities agree. Execution provenance correctly
changes the class-source digest and resulting run fingerprint; all other
provenance differences are rejected. The wheel matches source and passes the
causal tests and full-strategy parity. The local full quality gate passes 2,438
tests and 10/10 financial mutation controls. See
[SP-06 evidence and complete measurements](documentation/performance/point_in_time_2026-12-31.md).

A prior-push CI diagnostic failure was reproduced in a clean frozen Python 3.12
environment: Cython/setuptools were absent from the developer environment.
They are now declared/locked development tools, with all pre-existing package
versions unchanged; the clean-environment sanitizer fault command passes ten
cases and CI retains failure logs. Hosted retest remains separate. The prior
runtime dependency audit also reports 12 advisories across bleach/soupsieve/
tornado; dependency/release owners must resolve that existing release blocker.
No audit suppression or unrelated runtime upgrade is part of SP-06.

Acceptance: later revisions, delayed publication, stale/missing policy, arbitrary
query order, exact/prior/window parity, input immutability and provenance. Never
replace the causal contract with a global newest-value cache or future revision
precomputation. Local repeated-read/full-strategy criteria pass; supported-platform
CI, independent financial review and existing release approval remain separate.

### SP-07 — Sparse portfolio time-grid merge

Original profile: repeated unions and a dense index array per strategy retain
O(strategies × union timestamps) storage and dispatch scans inactive strategies.
At 32 disjoint 512-point grids the actual helper allocates 4,325,376 array bytes;
most scheduler time is inactive-strategy checks, not useful callbacks.

- [x] Replace dense scheduling with stable heap events and an aligned-grid direct
  loop; retain every selected heartbeat, selected order at ties, date bounds,
  preparation before dispatch and final accounting. The private helper now
  returns `(strategy,index)` events; public operations remain unchanged.
- [x] Compare independent event/oracle traces, mixed units, lagged pending fills,
  fees/multipliers, selected/empty/invalid cases, no-event final valuation,
  preparation/dispatch exceptions, all output tables and provenance.
- [x] Measure full portfolio runs, setup, CPU, process RSS and scheduler storage
  across disjoint/overlapping/aligned/single/bounded controls before adoption.

Completed locally 2026-12-31. Ten alternating fresh-process pairs per six cases
(120 workers, 90.86 s) reduce complete disjoint portfolio time **386.830 → 79.738
ms (79.39%)** at 32×512 and **2,862.289 → 300.703 ms (89.49%)** at 64×1,024.
Large peak RSS falls **154.094 → 122.883 MiB (20.25%)**. Overlap/aligned/single/
bounded time improves 32.07%/14.85%/13.31%/80.09%; all wall/CPU controls improve
and no RSS/setup tolerance is exceeded. Primary retained scheduler allocations
fall from 4,332,568 to 8,784 traced bytes. Common-unit heap state is O(strategies);
mixed-unit normalization can allocate O(total input), never dense cross indexes.

Both frozen packages pass 49 independent-event/sparse-strategy tests; candidate
and wheel pass 57 focused tests. Initial full gate passes 2,474 tests. After the
separate dependency updates below, frozen full gate passes 2,448 with 26 optional
PyArrow replay tests skipped; those same 26 separately pass with PyArrow 25.0.1.
All financial mutations and quality/artifact checks pass. All campaign tables,
provenance and heartbeat hashes agree; wheel disjoint/aligned portfolios match.
Hosted follow-up adds an explicit `times` annotation required by modern NumPy
typing; mypy passes under Python 3.10/3.11/3.12, 57 focused tests pass and runtime
bytecode is unchanged. See [SP-07 evidence](documentation/performance/portfolio_merge_2026-12-31.md).

Acceptance: equal-time selected-strategy order, disjoint/overlapping grids,
date bounds, empty selections, final account calculation, output/provenance
parity, and measured whole-portfolio time/RSS. Local adoption criteria pass;
source-matched supported-platform CI, independent financial review and release
approval remain separate. Known starting-revision Linux tick-factor SIGSEGVs
remain native/release blockers; no native failure is bypassed in SP-07.

The user-linked dependency audit is separately remediated as far as compatible
releases allow: only Soup Sieve/Tornado package names change in the lock, after
the performance campaign. CI now explicitly audits Python 3.10/3.11/3.12 without
stopping after the first failure. Strict current audits retain **eight findings
on 3.10, one each on current 3.11/3.12**. Bleach has no patched release; older
compatible branches retain additional advisories. Dependency/release owners must
resolve these before release; no advisory suppression, dependency removal or
silent supported-Python change is authorized by this local speed adoption.

### SP-08 — CSV schema and scratch reuse

**Implemented and locally verified 2026-12-31** under the owner's explicit SP-08
request, with the implementing agent assigned the native/data implementation.

- [x] Profile the owned bundled options CSV/ZIP workload, then independently
  compare reusable scratch, known line lengths and schema-resolved conversion.
  Retain their measured combination; materialization is about 2% of instrumented
  full calls, so output ownership-transfer/direct buffers are not attempted.

The actual extension reuses one schema-sized selected-field pointer vector,
uses the line reader's byte length while preserving first-NUL termination, and
resolves unchanged numeric/string conversions once per read. NumPy owns returned
arrays as before. Independent variants, original source, identities and complete
campaigns are retained in the [SP-08 report](documentation/performance/csv_schema_2026-12-31.md).

Ten alternating fresh-process pairs per eight cases (160 workers) reduce full
CSV wall time 10.4165 → 9.2523 ms (11.18%), full ZIP by 8.02%, sparse CSV by
14.44% and one-column CSV by 20.86%, with effectively flat process RSS and exact
dtype/shape/byte parity. A corrected-loader confirmation repeats every case;
full CSV improves 9.99% and ZIP 7.94%. The primary meets the 10% adoption target,
but confirmation is strictly below it; do not claim a guaranteed minimum 10%
gain. Complete native C++ allocation calls fall 48,108 → 175.

Twenty new oracles plus existing budgets/cleanup tests pass: 96 focused tests
per Python 3.10/3.11/3.12 on macOS, ASan/UBSan replay and wide-schema failure
injection, existing 425 NumPy allocation failures, and Linux ASan/UBSan/LSan
10,000-execution CSV and ZIP campaigns. Full local suite passes 2,472 tests
with 26 optional skips and 86% coverage. Quality/component checks, wheel/sdist,
wheel oracles and independent all-row CSV comparison pass. Hosted CI
stabilization and same-commit platform checks are explicitly deferred, not cleared.

Acceptance: input/output limits, integer extrema, malformed fields, decimal/
thousands semantics, string padding, allocation-failure cleanup, sanitizer/fuzz
evidence and end-to-end time/RSS. Preserve failure-atomic ownership and the
unresolved ZIP resource finding; do not relax limits or validation for speed.

### SP-09 — Optional fused options batch

**Implemented and locally verified 2026-12-31** under the owner's explicit request,
with the implementing agent assigned the native/quant-pricing implementation.

- [x] Complete the P1.4 numerical engineering prerequisite with independently
  generated high-precision price/Greek/IV cases, declared tolerances, inverse
  conditioning and boundary/domain characterization; preserve experimental status.
- [x] Profile the owned bundled options data, retaining all workload assumptions
  and exclusions. 47,812 positive-IV rows are used; 119 zero-IV rows are excluded.
- [x] Compare `black_scholes_greeks`, sharing d1/d2, root time, discounts and
  normal probabilities/density, against both the unchanged original APIs and an
  otherwise-identical native unfused batch. Retain existing APIs/Greek units.
  Snapshot/broadcast and validate inputs before GIL-released native work.

Ten alternating fresh-process pairs across seven cases (210 workers) reduce
complete owned-chain calculation plus six exposure aggregates from 3.6578 to
1.9422 ms (46.90%) against the equivalent native unfused control. Original APIs,
including scalar-only vega, take 13.1885 ms (85.27% reduction). A four-chain case
improves 47.27%; strided inputs 45.82%; small/scalar/empty controls and memory
meet declared tolerances. Peak process RSS is unchanged. Outputs match the
unchanged APIs within the declared tolerances, with maximum observed price
difference 1.14e-12 on the owned campaign. No fast-math or IV solver change.

The new endpoint returns six independent NumPy-owned float64 arrays under NumPy
broadcasting, including scalar and empty shapes. It rejects expiry, zero
volatility, invalid/non-finite terms and nonrepresentable results without
publishing partial output. Forty-five NumPy allocation failures cover input
snapshots and output creation, with no retained buffers/policies. Focused
3.10/3.11/3.12 tests, Linux binding ASan/UBSan checks and 20,000-case native
ASan/UBSan probes on macOS/Linux (LSan on Linux) pass. Full local quality and
wheel/sdist evidence is retained in the [SP-09 report](documentation/performance/options_batch_2026-12-31.md).

Acceptance: independent price/Greek references, expiry/zero-volatility/extreme
domains, declared tolerances and error behavior, array broadcasting/ownership,
and measured complete-workload benefit. Do not use fast-math or change the
experimental options label to justify performance claims.

### Speed evidence and stopping rules

The survey used Python 3.10, NumPy 2.2.6, Cython 3.3.0 and Apple Clang 17 on the
existing M4/macOS host. Ordinary timings and cProfile attribution were separate.
Small samples do not qualify tails or production capacity. The accounting matrix
used three repetitions per fresh case process; native prototypes used five
alternating pairs per case. The main harness capped workers at 60 seconds and
512 MiB aggregate sampled RSS, with a five-minute total deadline. The stopped
larger case and revised smaller diagnostic matrix remain distinct evidence.

Before extended implementation experiments, retain a predeclared workload,
correctness oracle, timing boundary, resource ceilings, regression controls and
adopt/reject criteria. Run supported-platform and sanitizer checks appropriate
to the change. Preserve earlier rejected aggressor, state-cache, multiplication,
and ring-publication experiments; reopen only for a new measured hypothesis or
explicitly accepted tradeoff. Planning inclusion does not change LAT-09 status.

## External repository survey — disruptor_cpp

Reviewed all 15 files of
[`hangukquant/disruptor_cpp` at `09951cb3`](https://github.com/hangukquant/disruptor_cpp/tree/09951cb30c0a259493f0680e923ca32f9e14b152),
the `master` head dated 2025-09-10. It is a small header-only C++20 implementation
under the [MIT license](https://github.com/hangukquant/disruptor_cpp/blob/09951cb30c0a259493f0680e923ca32f9e14b152/LICENSE).
Preserve notices and perform normal dependency review for any direct reuse.
Gambit's native baseline remains C++11; importing the framework or raising the
language requirement is not necessary for the small technique experiments.

The upstream examples compiled and completed on the existing Clang/macOS host.
A separate bounded 50,000-record/64-byte-payload check passed sequence/payload,
wrap/gating, batch-callback, dependency-minimum, and consumer-alert checks. A zero
batch-size constructor was accepted; an alerted consumer barrier did not unblock
a deliberately full producer, which the external 0.3-second watchdog killed and
reaped. These are functional observations, not performance, sanitizer, or
supported-platform qualification. This source snapshot has no dedicated test/
benchmark suite or CI workflow and no completed multi-producer sequencer.

### Disruptor technique disposition

| ID / priority | Technique and first slice | Depends on / trigger | Proposed owner | Status |
|---|---|---|---|---|
| DQ-01 / P2 | CPU relaxation hint inside the existing bounded spin phase | Owned idle/sparse/saturated handoff CPU and wakeup measurements | Native/performance owner | Not started; conditional experiment |
| DQ-02 / P2, conditional | Producer-side reserved-span filling to remove an intermediate copy | Measured copy bottleneck in an owned normalization + ring workload; explicit reservation/lifetime contract | Native/data owner | Not started; requirement-gated |
| DQ-03 / P2, conditional | Immutable event fanout with dependency-sequence gating | Approved multi-consumer workload demonstrates copying/serialization cost | Native/platform owner | Deferred until requirement exists |

### DQ-01 — CPU relaxation within current wait bounds

Source:
[`wait_strategies.h`](https://github.com/hangukquant/disruptor_cpp/blob/09951cb30c0a259493f0680e923ca32f9e14b152/src/disruptor/wait_strategies.h)
uses ARM yield/x86 pause hints. Gambit already has bounded polling, periodic OS
yield, optional backoff, and condition-variable parking. A processor hint is not
an OS scheduler yield or a substitute for synchronization/parking.

- [ ] Compare only a C++11-compatible hint in the existing polling loop; retain
  atomic ordering, spin bounds, counter semantics, backoff/park, close and
  lost-wakeup protection. Keep the original ring and unchanged arrival schedules.

Acceptance: idle/sparse/saturated/burst/stalled-consumer controls; exact payloads
and counters; wall/CPU/RSS, scheduled admission/queue age, wakeup and shutdown
bounds. No benefit is established by source inspection. Busy-spin-only upstream
defaults are not an efficiency recommendation or a new production SLA.

### DQ-02 — Bounded producer reservation/filling

Sources:
[`sequencer.h`](https://github.com/hangukquant/disruptor_cpp/blob/09951cb30c0a259493f0680e923ca32f9e14b152/src/disruptor/sequencer.h)
and [`ring_buffer.h`](https://github.com/hangukquant/disruptor_cpp/blob/09951cb30c0a259493f0680e923ca32f9e14b152/src/disruptor/ring_buffer.h)
separate claim, in-place fill, and publication. Gambit already preallocates slots
and leases consumer spans; a native producer adapter could avoid one scratch-to-
ring copy only where a concurrent transport workload actually requires it.

- [ ] First prove copy cost matters relative to direct-array processing. Define
  bounded `try_claim`/deadline/cancel behavior, wrap spans, invisible unpublished
  state, single-writer ownership, abort/partial-fill policy, close/publication
  ordering, retained consumer leases, and maximum reservation lifetime.

Acceptance: exact accepted-prefix bytes, counters, GC/lifetime, competing calls,
abandoned/failed reservations, overload and close races, ASan/UBSan/TSan and
complete load/normalize/drain wall/CPU/RSS/age evidence. Upstream `next()` waits
without a producer cancellation/deadline check; it is not a drop-in admission
contract. Batch visibility must not reintroduce LAT-06's rejected age tradeoff.
This cannot be counted as speeding the direct FIFO scan, which bypasses the ring.

### DQ-03 — Requirement-gated dependency fanout

Source:
[`sequence_barrier.h`](https://github.com/hangukquant/disruptor_cpp/blob/09951cb30c0a259493f0680e923ca32f9e14b152/src/disruptor/sequence_barrier.h)
and the A/B → C example use minimum predecessor completion to gate downstream
work and safe slot reuse. The current Gambit handoff is SPSC; a factor DAG does
not itself establish a need for a concurrent multi-consumer graph.

- [ ] Reconsider only for a measured factor/archive/analytics fanout. Define
  immutable shared payloads, stage-owned outputs, stable order, required versus
  optional consumers, per-stage lag bounds, graph/Python-object lifetime, and
  failure/close behavior before comparing a small reference prototype.

Acceptance: delayed/stalled branches, no early slot reuse, failure propagation,
lease lifetime, shutdown, complete output parity, and end-to-end CPU/RSS/age
benefit. A slow required writer gates the whole graph; extra concurrency is not
automatically useful. Retain SPSC for the current workload.

### Techniques that do not create new work

Preallocation, power-of-two masking, aligned acquire/release cursors, templated
batch consumption and consumer leases already exist. Cached gating cursors and
bulk publication overlap the retained
[LAT-06 rejection evidence](documentation/performance/handoff_optimization_2026-09-20.md):
the cached-cursor/counter variant gained only 1.12% with an inconclusive interval
and regressed lease behavior; bulk publication raised saturated diagnostic p99
age from about 42 μs to 1.85 ms. Do not reopen those changes by renaming them as
Disruptor adoption. A new measured hypothesis or explicit acceptance of the
tradeoff remains required.

Any integration must also validate positive capacity/batch sizes, sequence
boundaries, claim/publication order, callback startup/shutdown failures and
abandoned reservations. Returning custom upstream exception handlers can advance
past failed events; Gambit's failure invalidation/audit rules remain mandatory.
SP-01/SP-02 and the actual-extension SP-05 experiment take precedence over
transport work. No dependency, replacement ring, or production promotion is
approved by this survey.

## Execution details

### Milestone 1 — Truthful scope and correctness gate

- [ ] Create `PROJECT_BRIEF.md` from the Python data/quant template and have the
  owner approve users, supported workflows, non-goals, financial consequence of
  error, data classification, platform matrix, calendar/timezone/units/rounding,
  look-ahead rules, reconciliation source, and recovery objectives. (Draft
  implemented 2026-09-12; owner approval remains open.)
- [x] Add one feature-status table shared by README, `API_STABILITY.md`, and
  `RELEASE_READINESS.md`; keep native replay and any unvalidated option APIs
  visibly experimental.
- [x] Replace the current stable classifier until P0 is complete. Add a policy
  test so metadata, README maturity, and release status cannot contradict one
  another.
- [x] Implement P0.7 position-cap enforcement and P0.8 decision snapshots, then
  include their regressions in the test suite (local evidence 2026-09-11).
- [ ] Run those regressions on the supported hosted matrix and obtain owner
  acceptance before promoting their local evidence to release qualification.
  ([CI run 34705121532](https://github.com/joshuamyers22/gambit/actions/runs/34705121532)
  passed Linux/macOS and CPython 3.10–3.12 on `22b75c6`; owner acceptance remains.)
- [ ] If options enter the supported release scope, complete P1.4 lifecycle and
  numerical qualification; otherwise preserve their experimental status.
- [ ] Create compact, reviewable golden cases from an implementation-independent
  oracle. Cover long/short, scale-in/out, cross-zero, partial fills, costs,
  multipliers, rolls, execution lag, VWAP causality, risk rejection, calendar
  boundaries, NaN/Inf, overflow, and persisted-result round trips. (Data-driven
  ledger, integration, partial-fill, roll, VWAP, persistence, five calendar
  boundaries, invalid numeric, and finite-overflow cases implemented 2026-09-12.)
- [x] Add seeded stateful/property tests for trade/order/account reconciliation
  and run targeted mutation testing on the highest-consequence policy modules.
  (Four replayable order/trade/account seeds and a 10/10 risk/P&L mutation gate
  implemented locally 2026-09-12; the mutation job passed in
  [CI run 34705121532](https://github.com/joshuamyers22/gambit/actions/runs/34705121532)).
- [ ] Record which historical outputs must be regenerated after the execution-lag,
  VWAP, sizing, callback, and numeric-admission fixes already in the changelog.
  (Seven correction families, exact commits, evidence, and conservative
  dispositions are recorded in `historical_output_corrections.json`; no bundles
  are tracked here, so the quant/domain owner must populate and approve the
  external `HISTORICAL_OUTPUT_REGISTER.csv` before this item can close.)

Exit: supported behavior has independent evidence on every supported interpreter
and platform, and unsupported behavior cannot be mistaken for supported behavior.

### Milestone 2 — Security, data, and native boundaries

- [x] Create draft `THREAT_MODEL.md` from the template (named-owner review and
  approval remain open). Include hostile local files,
  ZIP expansion, path/key handling, mapped writable cache roots and leases,
  result-bundle substitution, notebook content, dependency compromise, release
  credentials, denial of service, and accidental sensitive market-data capture.
- [x] Replace type-erased owning `vector<void*>` storage in the native CSV bridge
  with RAII ownership, or document and test an equivalently exception-safe owner.
- [ ] Make parser and persistence limits explicit and configurable where users
  need different safe ceilings. Fail before allocation or mutation when a limit
  is exceeded.
- [x] Implement P0.9 bounded result loading for the documented flat IPC profile
  (local evidence 2026-09-11; hosted/security review remains required).
- [x] Implement the additional P0.3 native ownership and input/output byte
  budgets described above (local evidence 2026-09-11; qualification remains open).
- [ ] Grow the current seeded crash probe into a checked-in malformed-input corpus
  plus coverage-guided fuzz targets. Run bounded corpus regression on every PR
  and longer fuzzing on a schedule under sanitizers.
- [ ] Define bundle/cache schema ownership, compatibility, atomicity, retention,
  deletion, backup, restore, and repair. Exercise interrupted write, corrupt
  metadata, mixed versions, concurrent access, and full-disk/permission failures.
  (The repository contract, bundle backup/corruption/restore and abrupt-death
  exercises, injected result/factor `ENOSPC` and `EACCES`, legacy result
  read/resave, factor migration, four publication-death stages, and concurrent
  lease/writer evidence are implemented. External-storage, retention,
  elapsed-RTO, and owner-approval work remains.)
- [ ] Expand `SECURITY.md` with supported versions, a concrete private route,
  acknowledgement/remediation targets, disclosure policy, and response owner.

Exit: the threat model has no unowned high-severity finding, hostile inputs fail
within bounded resources, and recovery procedures have executable evidence.

### Milestone 3 — Reproducible supply chain and CI governance

- [ ] Choose and enforce one frozen build path. Remove unbounded
  `pip install --upgrade build/packaging/twine` operations from release jobs and
  prevent isolated PEP 517 build requirements from drifting outside the reviewed
  dependency set.
- [ ] Pin or record all native inputs: compiler/linker, SDK/deployment target,
  cibuildwheel/manylinux image, architecture, and the resolved `libzip` package
  and libraries copied into repaired wheels.
- [ ] Generate CycloneDX or SPDX SBOMs and a SHA-256 manifest after wheel repair.
  Attach them to the GitHub release with build provenance and attestations.
- [ ] Replace the Dependabot `pip` entry with the template's `uv` ecosystem and
  keep action references at full commit SHAs.
- [ ] Add the template secret-scanning workflow and proportionate static analysis
  for Python and project-owned C++; keep sanitizer and deterministic benchmark
  correctness jobs required.
- [ ] Add `.github/PULL_REQUEST_TEMPLATE.md` and an ownership mechanism. Require
  risk, compatibility, evidence, and rollback notes for financial behavior.
- [ ] Extend `tests/test_delivery_policy.py` to enforce build-input constraints,
  SBOM/checksum generation, security jobs, job timeouts, and release ancestry.

Exit: a clean clone reproduces the release artifact set from declared inputs,
and CI policy prevents bypass of quality, security, and provenance gates.

### Milestone 4 — Hosted release qualification

- [ ] Verify GitHub branch/ruleset protection and required check names for `main`.
- [ ] Verify `testpypi`, `pypi`, and `github-pages` environment protection,
  maintainer approvals, and least-privilege Trusted Publisher records.
- [ ] Run the release workflow without publishing from the candidate SHA; retain
  the complete job/artifact evidence bundle.
- [ ] Publish that same reviewed version to TestPyPI and install platform wheels
  directly, without sdist fallback, in clean Linux and macOS environments.
- [ ] Verify package metadata, license/notices, dependencies/extras, native
  imports, CLI, docs version, hashes, SBOM, provenance, and attestations.
- [ ] Exercise a failed release and the documented recovery path. Because PyPI
  artifacts are immutable, recovery is a new corrective version, not overwrite.
- [ ] Update `RELEASE_READINESS.md` with the exact commit, run links, evidence,
  remaining owned risks, approvers, and decision. Only then restore a
  production/stable maturity classifier and create the signed production tag.

Exit: every P0 row is accepted with same-commit evidence and a named approver.

### Milestone 5 — Experimental native replay decision

- [x] Copy the template latency-budget structure into `LATENCY_BUDGET.md` and
  link it from the native replay ADR and performance reports. (Candidate budget
  implemented 2026-09-12; superseded by the approved synthetic engineering
  contract v1 on 2026-09-20.)
- [x] Define and approve the synthetic engineering workload, reference host,
  timer boundaries, sample counts, resource limits and failure rules (LAT-01,
  `gambit-fifo-latency-v1`, user-delegated approval 2026-09-20). This does not
  close the representative production-corpus or measured acceptance gates.
- [x] Implement the LAT-02 controlled runner, versioned workload/input manifests,
  isolated worker time/resource limits, multi-session and paired reports, and
  storage/failure smoke coverage (2026-09-20). See the runner evidence; full
  qualification and changed-build/production oracle gates remain below.
- [x] Complete LAT-03 diagnosis with separate FIFO and concurrent handoff profiles,
  Python attribution, 30 paired instrumentation comparisons per sparse/dense
  control, retained raw evidence and three ranked hypotheses (2026-09-20).
  Primary probe-overhead qualification remains inconclusive; see the profile report.
- [ ] Approve the representative strategy, order/fill rate, real or validated
  preprocessed corpus, execution semantics, hardware, compiler, repetition
  count, memory/audit capacities, overload policy, and measurement boundary.
- [ ] Implement the P1.2 capability gaps required by that approved workload and
  validate their complete order/fill traces before measuring performance.
- [ ] Measure cold load, preprocessing, warm-up, execution, result materialization,
  verification, and peak resources separately and end-to-end.
- [x] Run full-volume independent trace/accounting parity for approved synthetic
  v1 (LAT-04, 2026-09-20): three complete primary chunk variants plus scaling/dense
  controls, all audit fields and 3,230 portfolio checkpoints matched. Repeat for
  changed native builds and the eventual representative production workload;
  this does not complete production-corpus or performance qualification.
- [ ] Add a reproducible optimized profile and native static analysis. Retain the
  existing C++11/setuptools build if it satisfies the equivalent build contract;
  a CMake/C++ standard migration is not required merely to match the template.
- [x] Profile the FIFO path and retain one measured traversal optimization
  (LAT-03/LAT-05, 2026-09-20), with 30 full primary pairs, control distributions,
  renewed complete trace parity, native validation and preserved rollback builds.
  See the [optimization report](documentation/performance/fifo_optimization_2026-09-20.md),
  including the dense RSS outlier investigation. Keep the capability experimental;
  approved multi-session performance and production qualification remain open.

- [x] Complete LAT-09 evidence review and record **remain experimental** (2026-09-20),
  with source-matched local checks, explicit unmet qualification gates and a
  [rollback/reopening runbook](documentation/operations/replay_qualification.md).
  This is a negative engineering disposition; it is not production approval or
  independent reviewer signoff. The unchecked production and release gates above
  remain open.

Exit: an owner explicitly promotes, retargets, or retains the experimental
status based on production-like correctness and performance evidence. LAT-09's
engineering retention decision does not mark the production-like evidence complete.

### Milestone 6 — Research and portfolio workflow improvements

- [ ] Deliver P1.5 causal data access, then P1.6 walk-forward evaluation and
  P1.7 target-to-order construction using the existing data/risk/strategy APIs.
- [ ] Add P1.8 for the futures workflow, with separate research and execution
  price series and auditable roll costs.
- [ ] Demonstrate P2.3 forecast combination and P2.4 cost diagnostics in a
  small end-to-end example from training data through held-out results.
- [ ] Add P2.5 historical risk and P2.7 triggers where needed by that example;
  retain P2.6 as conditional on P1.4 options qualification.
- [ ] Persist experiment, model, target, and diagnostic identities through the
  existing versioned result/provenance system, with migration evidence for any
  newly stored fields.

Exit: each adopted survey row passes its stated acceptance tests and has one
offline reproducible example. The nine-item survey is a roadmap; capabilities
outside the approved release scope remain planned and do not hold up the core
release merely because another library offers them.

### Milestone 7 — QuantPyLib survey improvements

- [x] Assign QP-01 implementation under owner task authority and select its
  owned two-asset return-rule/corpus and null/statistic; retain predeclared
  objective, invariants, references, limits and stopping rules in the QP-01 evidence.
- [ ] Assign accountable owners and select owned strategies/corpora for remaining items;
  predeclare objective, invariants, independent reference, resource limits, and
  stopping rules. Preserve current feature labels and P0 release gates.
- [x] Deliver QP-01's single-null/statistic slice with deterministic bounded
  trial execution and a versioned complete evidence record:
  [QP-01 report](documentation/research/qp01_randomization_2026-12-31.md).
- [x] Deliver QP-02's family correction, verified against independent numerical
  references, with complete shared-path and selection evidence. Preserve an
  untouched held-out evaluation; actual-family/null review remains separate.
- [x] Deliver QP-03's explicit feature/label diagnostic report using training-only
  preprocessing, Statsmodels-only statistics and an offline known-coefficient/
  influence example; actual-corpus/statistical approval remains separate.
- [x] Deliver QP-04's first tick-count/volume reference and bounded streaming
  slice, causal availability, source/configuration-backed cache reuse and owned
  whole-pipeline CPU/RSS/parity evidence; retain its experimental boundary.
- [ ] Where native qualification is selected, deliver QP-05 quote/receive-time
  corpus and replay-ordering evidence before extending
  the native engine or rerunning production qualification.
- [ ] For financing-dependent research, prioritize QP-07's approved cash-flow
  contract, independent ledger, and result migration before claiming realistic
  net strategy economics.
- [ ] Select QP-06/08/09 only for a named workload; record measured adoption or
  rejection decisions while retaining current queue/covariance defaults.
- [ ] Persist adopted configuration/model/input identities and regression
  evidence; update `FEATURE_STATUS.md`, examples, and release notes to reflect
  actual implementation and acceptance, not completion of this planning step.

Exit: each selected QP row passes its own acceptance criteria, independent
domain/statistical review, and applicable supported-platform checks. Rows remain
optional outside their stated capability triggers. Planning inclusion grants no
production approval, source-reuse rights, or expansion into live trading; LAT-09
and existing approval gates remain separate.

### Milestone 8 — Measured Python/native speed improvements

- [ ] Assign owners, freeze representative workloads and baselines, and retain
  independent parity, resource limits, and stopping rules for each selected SP
  item. Keep existing local changes and evidence separate from new candidates.
- [x] Deliver SP-01 grouping first, with independent financial regressions,
  complete admission/CPU/RSS results and bounded control confirmation retained
  in the [SP-01 evidence](documentation/performance/timestamp_grouping_2026-12-30.md).
- [x] Deliver SP-02 journaling as a separate failure-atomic change with stronger
  rollback and memory validation, complete admission/CPU/RSS measurements through
  8,000 candidate fills, retained negative controls and allocation-fault evidence:
  [SP-02 report](documentation/performance/rollback_journal_2026-12-30.md).
- [x] Deliver SP-03 example setup independently, retaining default/non-default
  output parity, missing/foreign-CWD behavior, notebook checks and fresh-process
  setup/engine/RSS evidence in the [SP-03 report](documentation/performance/example_input_2026-12-30.md).
- [x] Compare and retain SP-05 in the actual extension with direct/original-ring
  complete pipelines, exact snapshot parity, CPU/RSS/age, sanitizer checks and
  the retained one-ID control investigation: [SP-05 evidence](documentation/performance/tick_iterator_2026-12-30.md).
- [x] Retain SP-04 after actual-extension/accounting measurement, its negative
  control and allocation/cleanup verification: [SP-04 evidence](documentation/performance/fifo_index_2026-12-30.md).
- [x] Retain SP-06 query fusion after causal/oracle, full traded-strategy and
  time/CPU/RSS verification: [SP-06 evidence](documentation/performance/point_in_time_2026-12-31.md).
- [x] Retain SP-07 after full-portfolio speed/RSS gains, independent heartbeat/
  financial/provenance parity and adverse controls: [SP-07 evidence](documentation/performance/portfolio_merge_2026-12-31.md).
- [x] Retain SP-08 after owned bundled CSV/ZIP profiling, independent source
  variants, complete extension time/CPU/RSS and exact output controls, allocation
  failures and sanitizer/fuzz checks: [SP-08 evidence](documentation/performance/csv_schema_2026-12-31.md).
- [x] Retain SP-09 after the scoped P1.4 numerical prerequisite, owned-chain
  profiling, equivalent native-unfused controls, complete batch/exposure gains,
  fault injection and sanitizer evidence: [SP-09 report](documentation/performance/options_batch_2026-12-31.md).
  Settlement/lifecycle, independent financial/release review and hosted gates
  remain separate; preserve experimental feature boundaries.
- [ ] If selected, compare DQ-01 inside the existing wait bounds; gate DQ-02/03
  on measured copy/fanout requirements. Retain the original ring and earlier
  LAT-06 rejection unless a new experiment passes its complete-workload gates.
- [ ] Record complete-workload wall time, CPU, peak RSS, relevant queue age and
  exact outputs; do not substitute kernel throughput for user-visible benefit.
- [ ] Retain each adoption/rejection decision and applicable supported-platform,
  sanitizer, fault-injection, and compatibility evidence before merging.

Exit: every adopted optimization improves its declared useful-work boundary and
meets correctness, failure, memory, latency/CPU, compatibility, and review gates.
Rejected or conditional rows may remain unimplemented; no existing safety check,
resource ceiling, original-ring decision, or production approval is waived.

## Deferred or explicitly non-applicable items

| Item | Current decision | Reconsideration trigger | Owner |
|---|---|---|---|
| Production service observability (health endpoint, request tracing, on-call service SLO) | Not applicable to the initial in-process library target | Gambit gains a long-running network service or independently operated worker | Product/operations owner |
| Docker image | Documented exception is preferred for an in-environment library utility | The factor-cache CLI is scheduled or deployed independently | Product/operations owner |
| Windows wheels | Outside the currently declared Linux/macOS matrix | User demand plus native dependency/toolchain support and CI ownership | Product/release owner |
| General native replacement for `Strategy` | Explicitly deferred | Representative strategy and parity contract are approved | Quant/native owner |
| Live execution | Out of scope | Separate product brief, threat model, regulatory/risk controls, operational SLOs, and owner approval | Product/risk owner |

## Release acceptance checklist

- [ ] All P0 rows have owners, evidence links, and approval dates.
- [ ] Clean checkout: frozen sync, `make check`, audit, and artifact verification pass.
- [ ] Supported feature corpus passes on CPython 3.10-3.12 on Linux and macOS.
- [ ] Position caps withstand possible pending-order fill sequences, and decision
  audit records remain unchanged after order/contract mutation (P0.7–P0.8).
- [ ] Native ingestion and supported result-bundle loading enforce resource
  limits and clean up partial failures (P0.3/P0.9).
- [ ] Options pass expiry/settlement and pricing/IV qualification if supported;
  native replay passes its separate gate if promoted (P1.4/P1.2).
- [ ] Threat model is approved and no release-blocking security finding is open.
- [ ] Release artifacts contain expected platform wheels/sdist, checksums, SBOM,
  provenance, attestations, licenses, and no source/development contamination.
- [ ] TestPyPI clean-install drill and failure-recovery drill pass.
- [ ] README, API policy, security policy, reproducibility guide, changelog,
  release guide, and maturity metadata describe the same release boundary.
- [ ] GitHub required checks, approvals, environments, and Trusted Publishers are
  verified for the exact release commit.
- [ ] Remaining risks have a named owner, due trigger, and explicit acceptance.
- [ ] `RELEASE_READINESS.md` records approve, approve-with-owned-risks, or block.

## Execution notes

### 2026-09-11 — First implementation slice (P0.7 and P0.8)

- Local full suite: **1,619 passed**, **85% aggregate coverage** on macOS /
  CPython 3.10.20; all six coverage floors passed. Ruff, mypy (53 source files),
  native warnings-as-errors, and Sphinx warnings-as-errors passed.
- Notebook cleanliness passed. Wheel/sdist builds, Twine metadata validation,
  and release-artifact inspection passed separately (`make build` used approved
  network access after sandbox DNS prevented resolving build dependencies).
- `make check` stopped at `tools/check_clean_paths.py documentation/source`
  because the intentionally edited risk guide is uncommitted. The Sphinx build
  itself passed. This is not a claim that the composite gate or hosted CI passed.
- The [changelog](CHANGELOG.md) calls for rerunning results affected by the
  corrected position admission. Old mutable decision identities cannot be
  reliably recovered from terminal orders.
- No commit, push, publication, hosted settings change, or production promotion
  is part of this slice. Other P0 gates remain open. Next implementation slice:
  P0.9 bounded result loading, retaining v2/v3/v4 compatibility.

### 2026-09-11 — Second implementation slice (P0.9)

- Local full suite: **1,731 passed**, **86% aggregate coverage**, macOS /
  CPython 3.10.20. All six coverage floors, lock validation, Ruff, mypy (55 source
  files), native warnings-as-errors, and notebook cleanliness passed.
- Sphinx warnings-as-errors, wheel/sdist builds, Twine checks, and artifact
  inspection passed separately. The combined `make check` is not claimed green:
  its existing clean-docs guard rejects the intentional uncommitted guide edits.
- The first full run caught an optimizable runtime assertion in the new
  preflight. It was replaced with an explicit exception and the full suite rerun.
  The editable rebuild needed approved network access after sandbox DNS failed.
- The parser follows the linked Apache Arrow format specifications. Tests are
  deterministic local preflight checks, not a claim of native coverage-guided
  fuzzing, cross-platform qualification, or total process-memory containment.
- No commit, push, publication, or production promotion. Next implementation
  slice: P0.3 native ingestion ownership and total-allocation controls.

### 2026-09-11 — Third implementation slice (P0.3 native ownership/budgets)

- Local full suite: **1,774 passed**, **86% aggregate coverage**, macOS /
  CPython 3.10.20. All coverage floors, lock validation, Ruff, mypy (55 source
  files), native warnings-as-errors, and notebook cleanliness passed.
- Sphinx warnings-as-errors, wheel/sdist builds, Twine checks, and artifact
  inspection passed. The known clean-docs guard still prevents claiming the
  uncommitted worktree passes the composite `make check` target.
- Standalone CSV/ZIP allocation-failure probes passed with ASan and UBSan.
  LeakSanitizer was not available in that local macOS probe; Linux leak checking
  remains a hosted gate. The extended Python memory-stress probe also passed
  locally without a sanitizer runtime (not leak qualification).
- Rebuilt the native extension through the isolated frozen workflow, using
  approved network access after sandbox DNS prevented resolving build tools.
  No commit, push, publication, or production promotion was performed.
- Next: finish the P0.3 threat model and bounded fuzz/allocator-failure coverage;
  archive-wide work, process limits, and hosted qualification remain explicit gaps.

### 2026-09-11 — Fourth implementation slice (P0.3 threat model/fuzz boundary)

- Added the template-based [draft threat model](THREAT_MODEL.md), including
  explicit unassigned owner/reviewer gates. Updated the security policy and
  corrected stale bundle-version language in the API policy (v4 writes/v2–4 reads).
- Reproduced native signed integer overflow under UBSan and six failing Python
  CSV/ZIP cases, then fixed checked i4/i8/datetime range handling. Valid extrema,
  recovery after rejection and legacy in-range prefixes pass regression tests.
- Added a standalone CSV/ZIP libFuzzer target, bounded runner, synthetic seeds,
  required CI matrix, failure-artifact retention and delivery-policy regression.
  Local Apple Clang lacks the libFuzzer runtime; both formats instead passed
  explicitly labeled ASan/UBSan seed replay. This is not a hosted campaign or
  local LeakSanitizer pass. System libzip remains uninstrumented by this target.
- Local full suite: **1,785 passed**, **86% aggregate coverage**, macOS /
  CPython 3.10.20. Lock, Ruff, mypy (55 source files), all six coverage floors,
  native warnings-as-errors, notebook cleanliness, Sphinx warnings-as-errors,
  wheel/sdist, Twine and artifact inspection passed. Memory-stress probe passed
  without a sanitizer runtime; no leak qualification is inferred from it.
- The existing clean-docs guard still prevents claiming the intentionally dirty
  worktree passes composite `make check`. No commit, push, hosted run, publication
  or security approval occurred. Native editable rebuild used approved network
  access after the sandbox dependency lookup failed.
- Next: test injected NumPy allocator failures; expand HDF5/IPC and scheduled
  coverage-guided campaigns. Hosted sanitizer evidence, archive-wide/process
  containment and named security review remain required before closing P0.3.

### 2026-09-11 — Fifth implementation slice (P0.3 NumPy allocation failures)

- Added a test-only NEP 49 memory handler and isolated Python probe. It forces
  **425 native array-data failures** across four-column plain/ZIP reads, empty
  arrays and datetime conversion; all earlier columns/buffers/policies unwind.
  Retries and retained-view lifetimes pass. Independent allocation controls
  demonstrate that the hook observes live buffers and actually injects failures.
- Existing production ownership code passed without modification. This closes
  the local array-data injection gap, not every Python-object/descriptor or
  dependency allocation path. The probe does not alter the installed extension.
- Added an ASan/UBSan and **unsuppressed** Linux leak-check CI step and a policy
  test protecting it. Broad existing NumPy-stack suppressions are not reused.
  Hosted execution is pending; local `--leak-check` correctly fails when the
  runtime is absent instead of silently presenting ordinary execution as LSan.
- Local full suite: **1,787 passed**, **86% aggregate coverage**, macOS /
  CPython 3.10.20 / NumPy 2.2.6. Lock, Ruff, mypy (55 source files), coverage
  floors, native warnings-as-errors, notebook cleanliness and Sphinx passed.
  The final delivery-policy assertion was also rerun after removing suppressions.
- Wheel/sdist builds, Twine and artifact inspection passed, confirming test
  tooling is excluded. The build used approved network access after sandbox DNS
  blocked dependency resolution.
- No commit, push, hosted run, release or security approval. The existing
  clean-docs guard still prevents claiming composite `make check` passes with
  intentional uncommitted documentation changes.
- Next: broader malformed HDF5/IPC coverage and longer scheduled fuzz campaigns;
  then collect hosted qualification and owner review. Independent financial
  correctness and recovery drills remain separate production gates.

### 2026-09-11 — GitHub push and sixth slice (HDF5 admission)

- At the user's request, committed the first five slices as
  [`ec7390b`](https://github.com/joshuamyers22/gambit/commit/ec7390bbc863f4907e2867c04ff62e448dc5c741)
  and pushed `codex/production-readiness-hardening`. No merge or publication.
- The pushed commit passed all local `make check` stages through documentation
  cleanliness/notebooks. Its build dependency lookup failed under sandbox DNS;
  the build, Twine and artifact checks subsequently passed with approved access.
- [Hosted run 34655051297](https://github.com/joshuamyers22/gambit/actions/runs/34655051297)
  passed both CSV/ZIP coverage-guided fuzz jobs and all 187 native ASan/UBSan
  boundary tests. **Native sanitizer job failed** in the existing memory-stress
  probe: LSan reported one 16-byte allocation from NumPy `default_malloc`.
  The dedicated unsuppressed NumPy allocation leak step was consequently skipped.
  The overall hosted run has completed with a failing conclusion.
  This is unresolved evidence, not a confirmed false positive. No suppression
  was added; investigate it before merge or claiming P0.3 qualification.
- Continued locally with HDF5 admission. Thirty new cases reproduced late
  rejection/unsafe coercion/link/storage/Unicode-budget gaps. The reader now
  completes all-column preflight before payload reads and refuses external
  indirection; fixed-width/legacy/backup/hard-link behavior is preserved.
  Added 38 regression cases and expanded seeded HDF5 rejection smoke coverage.
- Local full suite: **1,825 passed**, **86% aggregate coverage**; Ruff, mypy,
  coverage floors, native warnings, notebook cleanliness, Sphinx, wheel/sdist,
  Twine and artifact inspection passed. These
  follow-up HDF5 changes are not part of the pushed `ec7390b` snapshot.
- Next: investigate the hosted LSan report, then extend IPC/HDF5 coverage-guided
  testing and scheduled campaigns. Archive/file metadata, process isolation and
  security-owner approval remain open. Production promotion is blocked.

### 2026-09-11 — Seventh slice (leak-probe lifetime diagnosis)

- Reproduced the hosted **16-byte NumPy allocation report** in a disposable
  x86-64 Linux container using the pushed `ec7390b` source and NumPy 2.5.2.
  A deeper unsuppressed stack identified `numpy_array` / `read_file_impl` as the
  allocation path. The original stress probe retained its final CSV/ZIP arrays
  at the leak check. Running the workload in its own scope and returning before
  checking removes that specific report; production deallocation code is unchanged.
- Five new probe regressions verify result destruction and checker ordering,
  required-runtime failure, and iteration validation. The ordering regression
  was also exercised against the original probe and fails as expected. CI now
  uses `--require-lsan` and runs the independent NumPy probe after a successful
  build even when the preceding stress probe fails. No suppression was added.
- Local macOS full suite: **1,831 passed**, **86% aggregate coverage**. Lock,
  Ruff, mypy, coverage floors, native warnings and notebook cleanliness passed.
  The x86-64 container passed **79 native I/O/lifetime tests under ASan/UBSan**;
  two separate Clang fuzz-replay tests were deselected because that diagnostic
  image only installed GCC. Leak detection was off for this pytest run.
- Container limitations: Debian/GCC 12/CPython 3.12.11 differs from hosted
  GCC 13/CPython 3.12.14; x86 emulation required the same-version Polars
  compatibility runtime. Neither the lockfile nor the local environment was
  changed for that diagnostic substitution. ARM Linux did not reproduce the
  same 16-byte stack. Both architectures' stripped Python libraries produced
  separate interpreter-retention reports; the independent unsuppressed NumPy
  probe's allocation counters pass but its container LSan report is not clean.
- Evidence logs retained locally in `/private/tmp/gambit-leak-evidence.jE7t12`
  (`x86-original.log`, `x86-scoped.log`, `x86-deep.log`); synthetic test inputs only.
  See [probe documentation](tests/NATIVE_FUZZING.md). These changes and the HDF5
  follow-up remain uncommitted/unpushed; the recorded GitHub run is still failed.
- Next: run the revised checks in the hosted environment and triage remaining
  unsuppressed interpreter allocations. Do not declare all LSan checks clean or
  close P0.3 from removal of a single report. No merge, release or promotion.

### 2026-09-11 — Eighth slice (pre-interpreter leak-check scope)

- At the user's request, pushed the HDF5 and lifetime-probe updates as
  [`aaf5ed0`](https://github.com/joshuamyers22/gambit/commit/aaf5ed078f2fdac2917e07927f159eae0dbea66b).
  [Hosted run 34658154517](https://github.com/joshuamyers22/gambit/actions/runs/34658154517)
  passed every job except native-sanitizers. Its corrected general lifetime probe
  passed; the independent NumPy probe passed all 425 failure counters but reported
  **1,086,365 bytes in 941 interpreter allocations**. No new production leak was
  established by that report.
- Reproduced the old probe's startup-allocation reports on ARM64 Linux
  (1,092,763 bytes / 948 allocations). Python-level `__lsan_disable` occurred after
  initialization. Added a test-only embedded launcher that scopes tracking before
  Python starts, preserves the active venv, and requires balanced enable/disable
  around native calls. No production code, dependency lock or suppression changed.
- The revised Linux probe passed **425 injected failures with LSan result zero**.
  An independent deliberate-leak control through the same native reader produced
  exactly the expected **16-byte NumPy buffer leak**. CI now requires both results
  and retains their logs for seven days. Missing scope/runtime, inactive tracking,
  unrelated leaks and crashes cannot count as successful controls.
- Added 17 regression cases for launcher admission, nesting, error propagation,
  result validation, mandatory controls and diagnostic retention. Full macOS
  suite: **1,848 passed**, **86% coverage**; lock, Ruff, mypy, all coverage floors,
  native warnings and notebook cleanliness passed. The Linux evidence uses
  Debian/GCC 12/CPython 3.12.11/NumPy 2.5.2 on ARM64, not the hosted x86-64 image.
  Sphinx warnings-as-errors also passed. Probe/control logs are preserved at
  `/private/tmp/gambit-lsan-scope-evidence.hVnyS3`; the disposable container was
  removed after copying them. No application data was removed.
- These eighth-slice changes are local/uncommitted. Next: push when requested and
  verify the revised hosted sanitizer gate, then resume HDF5/IPC coverage-guided
  targets and scheduled campaigns. P0.3, owner review and production promotion
  remain open; scoped workload qualification does not establish whole-process
  or dependency leak freedom.

### 2026-09-11 — Main merge and ninth slice (extended native fuzzing)

- Committed the scoped leak-check fix as `c742dd5` and, at the user's request,
  merged [PR #31](https://github.com/joshuamyers22/gambit/pull/31) into `main` as
  [`f795383`](https://github.com/joshuamyers22/gambit/commit/f79538388c6923eb682920fc805751d775a6122e).
  The [CI run](https://github.com/joshuamyers22/gambit/actions/runs/34659756969)
  and [documentation run](https://github.com/joshuamyers22/gambit/actions/runs/34659756907)
  passed before merging, including the previously failing Linux NumPy leak probe
  and its deliberate-leak control. No protection bypass, release or production
  approval. Post-merge checks are separate from these pre-merge results.
- Continued locally with a weekly/manual CSV/ZIP fuzz workflow: one million
  executions or 600 seconds per format, fifteen-minute job limits, the existing
  per-input/RSS limits, changing recorded seeds and seven-day synthetic evidence
  retention. Existing per-change required fuzz jobs remain unchanged.
- Added `run.json` provenance (source SHA when supplied, commands, format, seed,
  limits, sanitizer settings) and retained/printed partial logs on parent timeout.
  Three new campaign tests fail against the prior runner's missing metadata and
  pass after the change; invalid-budget controls also pass. These mocked runner
  checks are not themselves coverage-guided execution.
- Full local suite: **1,857 passed**, **86% coverage**. Lock, Ruff, mypy, coverage
  floors, native warnings, notebook cleanliness and Sphinx passed. Real CSV/ZIP
  ASan/UBSan seed replay passed locally (Apple compiler lacks libFuzzer).
  Wheel/sdist builds, Twine and artifact inspection passed after approved network
  access resolved the sandbox's build-dependency DNS failure.
- Ninth-slice changes remain local/uncommitted on `main`; the weekly workflow has
  not been pushed or executed. Next: land and run the scheduled campaign, then
  add coverage-guided HDF5/IPC targets. P0.3 still requires those targets, broader
  resource containment, and named security review; passing CSV/ZIP/NumPy checks
  does not establish whole-process/dependency leak freedom or production readiness.

### 2026-09-11 — Tenth slice (Python IPC coverage-guided target)

- At the user's request, committed the weekly fuzzing work as `b77e1d7`, pushed
  `production-fuzz-campaigns`, and opened [PR #32](https://github.com/joshuamyers22/gambit/pull/32)
  for protected `main`. After the queued macOS checks completed, all required
  checks passed and the PR merged as
  [`c3c1864`](https://github.com/joshuamyers22/gambit/commit/c3c1864b7bc7d9d28293a213d91cf38aae0fe79f).
  [CI](https://github.com/joshuamyers22/gambit/actions/runs/34660433682) and
  [documentation](https://github.com/joshuamyers22/gambit/actions/runs/34660433572)
  passed before merge; no protection bypass or package release occurred.
- Added a bounded IPC-preflight Atheris target with nineteen generated seeds,
  fixed manifest profiles, old/new Polars layouts, empty/multi-batch data and
  expected-rejection handling. Native decoding of mutated inputs is prohibited.
  The CPython 3.12 Linux x86-64 engine is version/hash-pinned separately from
  runtime dependencies; the runtime dependency lock did not change.
- Verified a real campaign in disposable x86-64 Linux: **100,000 executions**,
  **167 to 207 coverage edges**, **120 MiB peak reported RSS**, no unexpected
  exception. Instrumentation is explicitly limited to twenty validator/target
  functions and accessors. A first import-hook experiment instrumented more of
  Gambit than intended, so it was replaced with direct function instrumentation.
- Diagnostic environment: Debian/CPython 3.12.11, Atheris 3.1.0, Polars 1.44.1.
  x86 emulation required the matching Polars compatibility runtime only inside
  the container; the project lock/local environment was unchanged. No ASan,
  UBSan, LSan or native decoder qualification is inferred from this Python run.
  Evidence and evolved synthetic corpus are preserved in
  `/private/tmp/gambit-ipc-fuzz-evidence.3AD2fe/focused`; the container was removed
  after copying them, without removing application data.
- Added twenty tests including CI policy, admission/budget controls, unexpected
  exception propagation, selective instrumentation, missing-engine/empty-replay
  rejection, subprocess bounds and crash/timeout/no-coverage diagnostics.
  Full local suite: **1,877 passed**, **86% coverage**. Lock, Ruff, mypy, coverage
  floors, native warnings, notebook cleanliness and Sphinx passed. Wheel/sdist,
  Twine and artifact inspection also passed with approved build network access,
  confirming fuzz tooling remains outside release artifacts.
- Tenth-slice changes remain local/uncommitted on `main`. Next: run the merged
  extended CSV/ZIP workflow; then land/verify the IPC job and
  add HDF5/native-decoder coverage-guided targets. P0.3 remains open for those
  campaigns, broader containment and named security review.

### 2026-09-11 — Eleventh slice (HDF5 manifest admission and extended fuzz evidence)

- Added strict scalar text admission for HDF5 type/format/state markers and
  versioned/legacy manifests, with UTF-8 byte-scalar compatibility. Missing
  required attributes, malformed text/JSON and excessive nesting now fail with
  `ValueError`; optional UTF-8 manifests retain their empty defaults.
- Added an array-reader-only `max_manifest_bytes` option (default 1 MiB) for
  the combined UTF-8 size of both manifests before JSON parsing or legacy
  splitting. Both manifest lists are count-bounded before name validation.
  This intentionally does not claim to bound h5py's prior attribute allocation,
  native metadata loading or process RSS. Trusted larger manifests require an
  explicit reader override; writer format/schema is unchanged.
- Initial regressions reproduced **20 failures** against the previous reader.
  Added **36 tests** in total, including default/exact combined-byte limits,
  multi-byte text, nesting, missing/non-scalar attributes, fixed-byte compatibility
  and no-parse/no-payload controls. HDF5 suite: **85 passed**. Full local suite:
  **1,913 passed**, **86% coverage**. Lock, Ruff, mypy, coverage floors, native
  warnings and notebook cleanliness passed. Sphinx warnings-as-errors passed;
  the tracked documentation source is intentionally edited, so its clean-tree
  guard awaits commit. Wheel/sdist, Twine and artifact inspection passed after
  approved network access resolved build-dependency DNS failure.
- Ran the merged extended CSV/ZIP workflow on `c3c1864`, seed `302323349`:
  [run 34662061708](https://github.com/joshuamyers22/gambit/actions/runs/34662061708).
  CSV passed **285,903 executions / 601 seconds / 439 MiB peak reported RSS**.
  ZIP failed after **223,457 executions**, reaching **519 MiB** against its
  **512 MiB** threshold (exit 71). This is an unresolved resource failure, not
  proof of a leak, corruption, or a harmless sanitizer artifact.
- Saved both campaigns' synthetic corpora, logs and metadata under
  `/private/tmp/gambit-extended-fuzz-evidence.ON0HDn`; the ZIP artifact is
  `oom-cb7473d757121c8a6909a48840090f8044813fea`. Hosted artifacts expire after
  seven days. **Next priority:** reproduce the ZIP failure in equivalent Linux,
  separate single-input allocation from cumulative retention/sanitizer overhead,
  add a regression and verify the correction without relaxing the safety gate.
- HDF5 and the preceding IPC changes remain local/uncommitted on `main`; no
  push, release, production approval or protection change occurred this turn.
  P0.3 remains open, including the ZIP finding, hosted IPC qualification,
  HDF5/native-decoder fuzz targets, broader containment and named security review.

### 2026-09-12 — Twelfth slice (truthful product scope and maturity)

- Surveyed all open roadmap items and selected P0.1 as the first
  non-cybersecurity slice because inconsistent production claims block the core
  release boundary. No hostile-input, secret-scanning, SAST, threat-model, or
  security-governance work is included in this slice.
- Added a template-derived `PROJECT_BRIEF.md` covering users, supported workflow,
  non-goals, financial failure cost, platforms, data ownership, time/units,
  accounting, causality, recovery assumptions, invariants, owners, and open
  decisions. It remains explicitly unapproved and cannot close P0.1 alone.
- Added `FEATURE_STATUS.md` as the canonical posture matrix. README, API policy,
  and release readiness now reference it; option lifecycle and native replay are
  experimental, the factor CLI is an in-environment utility, and live trading is
  out of scope. Corrected README's stale bundle-v3 wording to v4 writes/v2-v4 reads.
- Replaced the premature `Production/Stable` classifier with `Beta` and added a
  delivery-policy regression that enforces the pre-production classifier,
  canonical links, draft approval state, and key experimental/out-of-scope rows.
- Local evidence: **1,914 passed**, **86% aggregate coverage**, all six focused
  coverage floors, frozen-lock validation, Ruff, mypy (55 source files), strict
  Sphinx, notebook cleanliness, wheel/sdist builds, Twine, and artifact inspection
  passed on macOS / CPython 3.10.20. Owner approval and hosted matrix evidence
  remain open; no production promotion or package publication occurred.

### 2026-09-12 — Thirteenth slice (initial financial acceptance corpus)

- Added a versioned JSON acceptance corpus whose expected values are stored
  independently of Gambit's output. Two manually derived ledgers cover long and
  short entry, scale-out, cross-zero reversal, contract multipliers, and separate
  fee/commission accumulation. Exact expected positions and a fixed `1e-9`
  absolute currency tolerance are documented beside the fixtures.
- Added an end-to-end strategy case covering one-heartbeat execution lag,
  multiplier-aware realized/unrealized P&L, per-unit commissions, a safe
  cross-zero order, a rejected position-limit breach, and exact v4 result-bundle
  frame/provenance/telemetry round trips. Fill and submission timestamps are
  asserted separately so same-bar execution cannot satisfy the case.
- Added a short manually reviewable NYSE Independence Day case covering adjacent
  trading/weekend dates, inclusive enumeration, and holiday rolling. This binds
  the locked calendar adapter to known expected behavior without using a broad
  mutable vendor date range as its own oracle.
- Added a dedicated `acceptance` pytest marker. The supported Linux/macOS and
  CPython 3.10-3.12 test matrix now runs `unit or acceptance`; a delivery-policy
  regression protects the matrix and command. The corpus also remains in the
  separate integration suite.
- Local evidence: **1,919 passed**, **86% aggregate coverage**, all six focused
  coverage floors, frozen-lock validation, Ruff, and mypy (55 source files)
  passed on macOS / CPython 3.10.20. Hosted matrix execution, independent owner
  review, partial-fill/roll/VWAP/numeric-failure corpus rows, seeded stateful
  reconciliation, and mutation testing remain open; P0.2 is not closed.

### 2026-09-12 — Fourteenth slice (fill, roll, and causal VWAP acceptance)

- Bumped the independently versioned financial corpus to schema 2 and added a
  three-heartbeat GTC fill case. Its manually derived ledger checks each
  partial/terminal status and remaining quantity, then reconciles three FIFO
  lots, multiplier-aware final marking, per-fill commissions, net P&L, and equity.
  The first test run correctly exposed that an unspecified lifetime defaulted to
  FOK and cancelled after one fill; the fixture now names GTC explicitly.
- Added a complete roll case: buy two outgoing multiplier-50 contracts, close
  them five points higher, and open three multiplier-25 contracts before a
  two-point final mark. The expected per-contract ledgers independently reconcile
  `496 + 147 = 643` net P&L after seven units of commission. Tests also require
  close/reopen leg order, shared roll identity, statuses, positions, and aggregate
  equity; this does not claim cross-simulator roll atomicity beyond the built-in path.
- Added a day-boundary VWAP acceptance case for both trade sides. Extreme changes
  to later price and volume values leave the earlier `103` volume-weighted fill,
  quantity, timestamp, and terminal status unchanged, making causality part of
  the release corpus rather than only an isolated regression.
- Local evidence: **1,922 passed**, **86% aggregate coverage**, all six focused
  coverage floors, frozen-lock validation, Ruff, and mypy (55 source files)
  passed on macOS / CPython 3.10.20. Invalid-numeric/overflow corpus rows, seeded
  stateful reconciliation, mutation testing, owner review, and hosted matrix
  evidence remain open; P0.2 is not closed.

### 2026-09-12 — Fifteenth slice (numeric failure and overflow acceptance)

- Bumped the financial corpus to schema 3 and made the numeric policy
  reviewable as data. Representative NaN/Inf rows cover order construction,
  mutated trade import, and account marks; a separate NaN-mark case proves the
  documented carry-forward behavior instead of treating missing data as an
  invalid infinity.
- Reproduced six previously unqualified finite-input failures: quantities above
  the native signed-integer range were admitted, while unrealized and realized
  price differences, cumulative fees, multi-contract net P&L, and equity
  addition could publish infinity. Each is now an acceptance row with an
  explicit failure boundary and rollback or repeat-read assertion.
- Whole-unit quantities now reject values outside the platform integer used by
  the FIFO kernel. Shared checked-binary64 helpers cover stable weighted-open
  prices, realized/unrealized/net P&L, cumulative costs, account aggregation,
  tabular account output, and equity. Contract-level overflow during trade
  ingestion restores the prior ledger; aggregate/equity overflow is never
  cached as a valid public result.
- Local evidence: **1,935 passed**, **86% aggregate coverage**, all six focused
  coverage floors, frozen-lock validation, Ruff, mypy (55 source files), strict
  Sphinx, notebook cleanliness, wheel/sdist builds, Twine, and artifact
  inspection passed on macOS / CPython 3.10.20. Stateful reconciliation,
  mutation testing, owner review, and supported hosted-matrix evidence remain
  open; P0.2 is not closed.

### 2026-09-12 — Sixteenth slice (seeded stateful financial reconciliation)

- Added a separately versioned stateful acceptance corpus with four fixed,
  reviewable seeds. Each replay runs 48 steps across two contract multipliers,
  bounded proposals, fills, cancellations, costs, rebates, and execution lags
  from zero through two heartbeats; CI does not choose random seeds.
- Added an independent deque-based FIFO reference ledger and exercised the full
  strategy path. Every run reconciles original, filled, and remaining order
  quantities; partial and terminal statuses; decision-time quantities; exact
  trade history; every timestamp's contract ledger; group position and equity;
  and telemetry. Failures report the seed and lag, plus the step and timestamp
  for ledger mismatches.
- Two initial focused failures corrected acceptance-test assumptions rather than
  product code: proposed quantity belongs to the decision rather than its risk
  snapshot, and a partial-fill transition need not remain partial at the end of
  a run. The corrected assertions preserve both lifecycle requirements.
- Local evidence: **1,939 passed**, **86% aggregate coverage**, all six focused
  coverage floors, frozen-lock validation, Ruff, mypy (55 source files), native
  warning checks, strict Sphinx, notebook cleanliness, wheel/sdist builds,
  Twine, and artifact inspection passed on macOS / CPython 3.10.20. Mutation
  testing, owner review, and supported hosted-matrix evidence remain open;
  P0.2 is not closed.

### 2026-09-12 — Seventeenth slice (calendar-boundary acceptance)

- Bumped the independently versioned financial corpus to schema 4 and expanded
  its single NYSE holiday example to five compact, manually listed boundaries:
  midweek Independence Day, exchange-only Good Friday, weekend-observed
  Christmas, Thanksgiving and its early-close Friday, and New Year across a
  calendar-year transition.
- Each case checks adjacent open and closed dates, an inclusive expected range,
  agreement between enumeration and count, and offsets across the closure.
  Good Friday also checks preceding and following rolls. The Thanksgiving case
  explicitly treats its Friday as a trading day without claiming session-hour
  support from Gambit's day-level calendar API.
- Local evidence: **1,943 passed**, **86% aggregate coverage**, all six focused
  coverage floors, frozen-lock validation, Ruff, mypy (55 source files), native
  warning checks, strict Sphinx, notebook cleanliness, wheel/sdist builds,
  Twine, and artifact inspection passed on macOS / CPython 3.10.20. Mutation
  testing, owner review, and supported hosted-matrix qualification remain open;
  P0.2 is not closed.

### 2026-09-12 — Eighteenth slice (targeted financial mutation gate)

- Added a dependency-free mutation runner with ten explicit semantic changes
  across `risk.py` and `contract_pnl.py`: inclusive order and position caps,
  pending exposure, accepted/rejected policy handling, realized and unrealized
  multipliers, fee and commission signs, and missing-mark carry-forward.
- Each mutant runs from an isolated temporary package against focused risk and
  independent accounting acceptance tests. Mutation anchors must match exactly
  once, mutated source must compile, and the gate distinguishes a killed mutant
  (ordinary pytest test failure) from a survivor or infrastructure/collection
  failure. Tests protect the runner definition and its two-module scope.
- The initial campaign scored **9/10** and exposed missing exact-boundary
  evidence for `MaxOrderQuantity`; a new regression now proves both `-maximum`
  and `maximum` are accepted. Review then found and fixed cross-mutant temporary-
  package contamination before the isolated rerun scored **10/10 killed**.
- `make check` now includes the mutation gate. The reusable CI workflow has a
  required, ten-minute Linux / CPython 3.12 mutation job, and delivery-policy
  tests prevent its removal or conversion to a conditional/non-blocking job.
- Local evidence: **1,950 passed**, **86% aggregate coverage**, **10/10 isolated
  mutants killed**, all six focused coverage floors, frozen-lock validation,
  Ruff, mypy (55 source files), native warning checks, strict Sphinx, notebook
  cleanliness, wheel/sdist builds, Twine, and artifact inspection passed on
  macOS / CPython 3.10.20. Hosted
  [CI run 34705121532](https://github.com/joshuamyers22/gambit/actions/runs/34705121532)
  then passed the mutation gate and the required Linux/macOS CPython 3.10–3.12
  matrix at `22b75c6`. Owner approval and historical-output disposition still
  keep P0.2 open.

### 2026-09-12 — Nineteenth slice (historical-output disposition)

- Confirmed that the repository tracks no Gambit result bundles or external
  output catalog. Added an explicitly empty owner register template rather than
  treating repository absence as proof that no affected outputs exist.
- Added a schema-1 machine-readable ledger covering seven correction families:
  pending-position caps, heartbeat lag, multiplier-aware sizing, causal VWAP,
  invalid VWAP terms, callback/fill integrity, and numeric admission/overflow.
  Each rule names exact correction commits, its trigger, rerun or invalidation
  disposition, rationale, and existing regression evidence.
- Added the canonical policy for inventory, commit/provenance comparison,
  conservative unknown handling, precedence, rerun reconciliation, downstream
  report withdrawal, and owner sign-off. Package version 1.1.0 alone is not a
  safe cutoff because the corrections remain unreleased development commits.
  API stability, project scope, release readiness, and acceptance documentation
  link the policy.
- Acceptance tests validate rule-family completeness, full commit identities,
  allowed dispositions, live evidence paths, conservative wording, the exact
  empty-register schema, and product-contract links. Local evidence passed with
  **1,957 tests**, **86% aggregate coverage**, all six focused coverage floors,
  **10/10 financial mutants killed**, frozen-lock, Ruff, mypy over 55 source
  files, native-warning, strict-Sphinx, notebook, wheel/sdist, Twine, and artifact
  inspection gates on macOS / CPython 3.10.20. Hosted
  [CI run 34706032394](https://github.com/joshuamyers22/gambit/actions/runs/34706032394)
  then passed the complete push workflow, including the required Linux/macOS
  CPython 3.10–3.12 matrix, at `888e670`. The pull-request CI and documentation
  workflows also passed at the same SHA. External inventory and
  quant/domain-owner approval remain required, so P0.2 is not closed.

### 2026-09-12 — Twentieth slice (data lifecycle and recovery)

- Consolidated result-bundle and factor-cache authority, format ownership,
  compatibility, migration, retention/deletion, backup/restore, corruption,
  partial-publication, and rebuild rules into a user-facing lifecycle contract.
  Result bundles are immutable derived audit artifacts; factor stores remain
  experimental disposable caches and are explicitly excluded from backup/RPO
  claims.
- Defined the repository RPO as the last externally retained source input or
  independently retained verified result, and RTO as the caller's measured time
  to restore or rerun. Gambit makes no fixed duration or external-storage
  durability claim. Data/storage-owner approval and a drill on owner-controlled
  storage remain required.
- Added cross-process acceptance exercises for a verified backup, corrupted
  primary, restore to a new path, and process death after staging is durable but
  before the atomic bundle rename. The death case proves no partial destination
  is published, then follows the documented orphan cleanup and rerun procedure.
  Existing tests retain result version-2/3 read/resave, factor segment migration,
  concurrent lease/writer, and four-stage factor-publication death evidence.
- Focused local evidence passed **23 tests**. Full local evidence passed **1,960
  tests**, **86% aggregate coverage**, all six focused coverage floors, **10/10
  financial mutants killed**, frozen-lock, Ruff, mypy over 55 source files,
  native-warning, strict-Sphinx, documentation-source, notebook, wheel/sdist,
  Twine, and artifact-inspection gates on macOS / CPython 3.10.20. Hosted
  [CI run 34712649385](https://github.com/joshuamyers22/gambit/actions/runs/34712649385)
  then passed the complete push workflow, including the required Linux/macOS
  CPython 3.10–3.12 matrix, at `670d540`; pull-request CI and documentation also
  passed at that SHA. External retention configuration, full-disk/permission
  drills, elapsed RTO, and owner approval keep P1.1 open.

### 2026-09-12 — Twenty-first slice (storage-failure preservation)

- Added deterministic POSIX `ENOSPC` and `EACCES` injection after result-bundle
  staging begins. Both failures propagate their original error, publish no
  destination, and remove all staging members instead of reporting a partial
  result.
- Added factor-store failure drills at two distinct durability boundaries. A
  no-space failure during column creation cleans staging and preserves the prior
  `CURRENT` generation. Permission denial during the final pointer replacement
  also preserves the prior readable generation, removes its temporary pointer,
  and leaves the complete invisible generation reclaimable by the lease-aware
  collector.
- Expanded the lifecycle contract to distinguish deterministic library fault
  injection from the required owner exercise of the actual filesystem, quota,
  mount, backup product, and account permissions. Remote filesystems do not gain
  an untested local atomic-rename or directory-flush guarantee.
- Focused local evidence passed **5 lifecycle tests** and **36 factor-store
  tests**. Full local evidence on macOS / CPython 3.10.20 passed **1,964 tests**
  at **86% aggregate coverage**, all six module coverage floors, **10/10**
  financial mutation checks, frozen-lock, Ruff, mypy, native-warning,
  notebook-cleanliness, strict Sphinx, wheel/sdist, Twine, and release-artifact
  verification gates. Hosted push
  [CI run 34713954187](https://github.com/joshuamyers22/gambit/actions/runs/34713954187)
  passed the full Linux/macOS and CPython 3.10–3.12 matrix at `1942e8d`; the
  same-SHA pull-request CI and documentation workflows also passed. The external
  storage/retention exercise, elapsed RTO, and data/storage-owner approval keep
  P1.1 open.

### 2026-09-12 — Twenty-second slice (native replay measurement contract)

- Added the template-derived `LATENCY_BUDGET.md` for the experimental native
  replay path. It names the candidate timer boundary, monotonic clock, proposed
  load objective, stage allowances, causal/ordering invariants, bounded failure
  behavior, resource assumptions, evidence identity, and rollback conditions.
- Classified the existing measurements without inflating them into acceptance:
  the three FIFO trials span 9.084–9.150 seconds and miss the proposed five-second
  objective; the 1.312-second market-model result uses different semantics; and
  factor-only parity is not order-to-P&L evidence. Three trials do not establish
  p95, p99, or worst-case behavior.
- Linked the candidate budget from the native replay ADR, acceptance brief, and
  all three characterization reports. New policy tests require the template
  sections, raw artifacts, cross-document links, zero-loss/correctness boundary,
  explicit unapproved status, and final promote/retarget/remain-experimental
  decision.
- Focused local evidence passed **32 tests**. Full local evidence on macOS /
  CPython 3.10.20 passed **1,967 tests** at **86% aggregate coverage**, all six
  module coverage floors, **10/10** financial mutation checks, frozen-lock,
  Ruff, mypy, native-warning, notebook-cleanliness, strict Sphinx,
  documentation-source, wheel/sdist, Twine, and release-artifact verification
  gates. Hosted push
  [CI run 34715052837](https://github.com/joshuamyers22/gambit/actions/runs/34715052837)
  passed the full Linux/macOS and CPython 3.10–3.12 matrix at `61a052a`; the
  same-SHA pull-request CI and documentation workflows also passed.
  Representative strategy/data, reference host, measurement boundary,
  capacities, repetition count, threshold, and native/performance-owner approval
  keep P1.2 open.

### 2026-09-12 — Twenty-third slice (causal expiry cutoff)

- Replaced the acknowledged first-post-expiry valuation behavior with an
  inclusive expiry boundary. Terminal P&L now uses the last account-grid mark at
  or before expiry and never requests a later price; expiry between heartbeats
  conservatively uses the preceding heartbeat without interpolation.
- Rejects executions after expiry at both trade construction and mutable account
  ingestion. Exact-expiry trades remain admissible and invalidate a previously
  cached terminal value so a legal closing fill is reflected atomically.
- Added versioned, hand-calculated acceptance cases for exact and between-grid
  expiry, plus lifecycle regressions for exact-expiry recalculation,
  constructor rejection, and atomic rejection of a mutated mixed trade batch.
  The accounting contract explicitly leaves positions open and disclaims cash
  or physical settlement, exercise, assignment, delivery, liquidation, exchange
  calendars, and timezone inference.
- Focused local evidence passed **96 tests**. Full local evidence on macOS /
  CPython 3.10.20 passed **1,974 tests** at **86% aggregate coverage**, all six
  module coverage floors, **10/10** financial mutation checks, frozen-lock,
  Ruff, mypy over 55 source files, native-warning, notebook-cleanliness, strict
  Sphinx, wheel/sdist, Twine, and release-artifact verification gates. Hosted
  push [CI run 34716269837](https://github.com/joshuamyers22/gambit/actions/runs/34716269837)
  passed the full Linux/macOS and CPython 3.10–3.12 matrix at `c8e07e1`; the
  same-SHA pull-request CI and documentation workflows also passed.
  Quant/accounting-owner approval is still pending, and P1.4 remains open for a
  settlement-model decision and independent option pricing/implied-volatility
  validation.

### 2026-09-12 — Twenty-fourth slice (point-in-time data access)

- Added an immutable, revision-aware market-data owner with causal scalar and
  window reads. Observation time and availability time are separate, the
  current heartbeat is an inclusive upper bound, and a later available revision
  supersedes an earlier revision only after its release.
- Added explicit error, warning, and skip behavior for missing and stale values,
  plus age-limited prior-value use. Future observation requests, future-assisted
  interpolation, timezone-aware columns without caller normalization, malformed
  schemas, non-finite values, and duplicate availability identities are
  rejected.
- Added a strategy price adapter whose dataset fingerprint is automatically
  retained in run provenance. Dataset revisions also change factor-node
  identity, while mutation of the caller's original frame cannot alter the
  owned snapshot. The stable market-data kernel remains free of outer-package
  dependencies.
- Acceptance evidence proves that future values and later dataset revisions do
  not alter earlier reads, delayed publications remain hidden until release,
  exact-heartbeat publication is available, and basket pricing follows the same
  boundary. Arbitrary callbacks retaining external arrays remain explicitly
  outside this enforcement boundary.
- Focused local evidence passed **74 tests**. Full local evidence on macOS /
  CPython 3.10.20 passed **1,993 tests** at **86% aggregate coverage**, all six
  module coverage floors, **10/10** financial mutation checks, frozen-lock,
  Ruff, mypy over 55 source files, native-warning, strict-Sphinx, wheel/sdist,
  Twine, and release-artifact verification gates. Hosted push
  [CI run 34718164707](https://github.com/joshuamyers22/gambit/actions/runs/34718164707)
  passed the full Linux/macOS and CPython 3.10–3.12 matrix at `6f85970`; the
  same-SHA pull-request CI and documentation workflows also passed. Built-in
  example/stage adoption and data/core-owner approval keep P1.5 open.

### 2026-09-12 — Twenty-fifth slice (causal built-in indicator adoption)

- Added a built-in point-in-time indicator stage that resolves every output
  independently with its strategy heartbeat as both the observation cutoff and
  availability boundary. It uses the same explicit missing, stale, prior-value,
  and maximum-age policies as the price adapter.
- Registering the stage automatically retains its dataset fingerprint in run
  provenance. A price adapter and indicator using different datasets under the
  same provenance name now fail during registration without partially adding
  the stage or replacing the existing identity.
- Added an executable strategy recipe using one owned dataset for price and
  indicator access. Acceptance coverage runs the recipe, verifies delayed
  publication produces `[100.0, 100.0, 102.0]`, and confirms the owned dataset
  exposes no public full-frame accessor. Documentation explicitly retains the
  boundary that custom vectorized consumers can combine future output elements
  or retain external arrays and therefore remain outside enforcement.
- Focused local evidence passed **57 tests**. Full local evidence on macOS /
  CPython 3.10.20 passed **1,996 tests** at **86% aggregate coverage**, all six
  module coverage floors, **10/10** financial mutation checks, frozen-lock,
  Ruff, mypy over 55 source files, native-warning, notebook-cleanliness, strict
  Sphinx, wheel/sdist, Twine, and release-artifact verification gates. Hosted
  push [CI run 34719511839](https://github.com/joshuamyers22/gambit/actions/runs/34719511839)
  passed the full Linux/macOS and CPython 3.10–3.12 matrix at `cc5d276`; the
  same-SHA pull-request CI and documentation workflows also passed. All
  repository implementation checkboxes for P1.5 are complete; representative
  owner-data qualification and data/core-owner approval keep the item open.

### 2026-09-12 — Twenty-sixth slice (owned walk-forward split boundary)

- Added an experimental walk-forward schedule and sequential runner with
  explicit warm-up, fit, validation, and held-out intervals; fixed rolling or
  growing expanding fits; two configurable purge gaps; and non-overlapping
  held-out refit intervals. Too-short, null, unordered, duplicate, or
  timezone-aware timelines fail before any callback runs, and incomplete final
  folds are not reported.
- The runner owns its normalized input snapshot and gives the fit callback only
  separate warm-up and fit frames. Stable SHA-256 split identities bind the
  complete timestamp grid, schedule configuration, fold index, and interval
  bounds. Validation and held-out metrics must be finite and are detached from
  callback-owned mappings.
- Acceptance coverage proves exact rolling/expanding boundaries, purge
  exclusion, identity sensitivity, caller-input ownership, callback frame
  separation, and that perturbing held-out targets cannot alter fitted or
  validation values. Public documentation retains the limits around semantic
  future-derived columns, retained callback state, and scoring-time model
  mutation; the remaining training-only optimizer, persistence/equity, seeded
  parity, and owner-approval work keeps P1.6 open.
- Focused local evidence passed **179 tests**. Full local evidence on macOS /
  CPython 3.10.20 passed **2,011 tests** at **86% aggregate coverage**, all six
  module coverage floors, **10/10** financial mutation checks, frozen-lock,
  Ruff, mypy over 55 source files, native-warning, notebook-cleanliness, strict
  Sphinx, wheel/sdist, Twine, and release-artifact verification gates. Hosted
  push [CI run 34721493644](https://github.com/joshuamyers22/gambit/actions/runs/34721493644)
  passed the full Linux/macOS and CPython 3.10–3.12 matrix at `ba44fdf`;
  same-SHA pull-request
  [CI run 34721478366](https://github.com/joshuamyers22/gambit/actions/runs/34721478366)
  and [documentation run 34721478371](https://github.com/joshuamyers22/gambit/actions/runs/34721478371)
  also passed.

### 2026-09-12 — Twenty-seventh slice (walk-forward optimizer isolation)

- Added parameter selection to the owned walk-forward runner by constructing
  one existing `Optimizer` per fold. Candidate fitting and the selected-
  parameter refit receive only the exact declared fit-column allowlist over
  warm-up and fit intervals; candidates are ranked on validation cost before
  the selected model can receive held-out rows. No second process scheduler was
  introduced.
- Derived a reproducible uint64 seed from the caller seed and split identity for
  every fold. Candidate parameters are detached finite scalar mappings,
  validation costs and metrics must be finite, and equal-cost candidates use a
  canonical parameter identity rather than nondeterministic completion order.
  In-memory trial and selected-fold results keep validation and held-out metrics
  visibly separate.
- Acceptance coverage excludes a deliberately predictive undeclared column from
  all fits, proves held-out perturbation leaves trials, selected parameters, and
  validation metrics unchanged, and compares exact seeded results between one
  process and the existing spawn-based process pool. Documentation retains that
  allowed columns can still be improperly precomputed and closures can retain
  external data; built-in estimator adapters and persisted/OOS artifacts remain
  open under P1.6.
- Focused local evidence passed **184 tests**. Full local evidence on macOS /
  CPython 3.10.20 passed **2,016 tests** at **86% aggregate coverage**, all six
  module coverage floors, **10/10** financial mutation checks, frozen-lock,
  Ruff, mypy over 55 source files, native-warning, notebook-cleanliness, strict
  Sphinx, wheel/sdist, Twine, and release-artifact verification gates. Hosted
  push [CI run 34723920455](https://github.com/joshuamyers22/gambit/actions/runs/34723920455)
  passed the full Linux/macOS and CPython 3.10–3.12 matrix at `f9f9f48`;
  same-SHA pull-request
  [CI run 34723921716](https://github.com/joshuamyers22/gambit/actions/runs/34723921716)
  and [documentation run 34723921710](https://github.com/joshuamyers22/gambit/actions/runs/34723921710)
  also passed.

### 2026-09-12 — Twenty-eighth slice (training-only estimator adapters)

- Replaced raw optimized-fit frames with an owned `WalkForwardTrainingSet`.
  Its public frame accessors return detached clones, the exact fit allowlist must
  include the schedule timestamp, and warm-up data remains separately available
  for causal initialization without entering estimator fitting.
- Added a generic fit-only estimator hook plus built-in covariance and tail-risk
  adapters. Both risk adapters receive only fit rows and force their `as_of` to
  the final fit timestamp, preventing a callback from accidentally extending
  the existing model cutoffs into validation or held-out intervals.
- Acceptance coverage fits all three adapter forms, verifies covariance and
  tail-risk cutoffs stop at the final fit row, proves mutation of a returned fit
  frame cannot alter the owned snapshot, and retains exact seeded process-pool
  parity. Gambit has no forecast-scalar estimator yet; that P2.3 dependency and
  persistence/OOS artifacts keep the broader P1.6 estimator item open.
- Focused local evidence passed **199 tests**. Full local evidence on macOS /
  CPython 3.10.20 passed **2,017 tests** at **86% aggregate coverage**, all six
  module coverage floors, **10/10** financial mutation checks, frozen-lock,
  Ruff, mypy over 55 source files, native-warning, notebook-cleanliness, strict
  Sphinx, wheel/sdist, Twine, and release-artifact verification gates. Hosted
  evidence remains pending because this local commit was intentionally removed
  from the remote branch at user direction.

### 2026-09-12 — Twenty-ninth slice (walk-forward experiment evidence)

- Added an immutable optimized-experiment result that carries the deterministic
  fingerprint of the runner's complete owned input and a caller-supplied
  lowercase SHA-256 identity of every selected refitted model. Input changes are
  now visible even when held-out perturbations correctly leave selection and
  the fitted model unchanged.
- Required optimized held-out callbacks to bind finite metrics to exactly one
  numeric equity observation per held-out timestamp. Per-fold frames and the
  combined strictly chronological, non-overlapping out-of-sample series are
  returned as detached clones, while validation metrics remain visibly
  separate.
- Extended the existing optimizer scheduler to retain failed suggestion
  parameters and exception summaries in both sequential and process-pool
  execution. Walk-forward results sort those records deterministically and
  continue when other candidates produce valid validation evidence; an
  all-failed fold stops clearly before held-out evaluation.
- Focused local evidence passed **25 walk-forward tests**. Full local evidence
  on macOS / CPython 3.10.20 passed **2,021 tests** at **86% aggregate
  coverage**, all six module coverage floors including **83.93%** for the
  optimizer, **10/10** financial mutation checks, frozen-lock, Ruff, mypy over
  55 source files, native-warning, notebook-cleanliness, strict Sphinx,
  wheel/sdist, Twine, and release-artifact verification gates. The isolated
  build initially lacked sandbox DNS and passed unchanged when rerun with
  approved network access. Durable experiment persistence, forecast-scalar
  integration, hosted evidence, and quant/research-owner approval keep P1.6
  open. This work remains local and will not be pushed unless explicitly
  requested.

### 2026-09-12 — Thirtieth slice (durable walk-forward experiment format)

- Added a dedicated version-one walk-forward artifact, separate from the
  backtest result bundle. Atomic publication writes a canonical manifest for
  every split interval, seed, selected parameter, successful/failed trial,
  metric, and model/input SHA-256 identity plus a checksummed uncompressed Arrow
  table for chronological out-of-sample equity.
- Added reconstruction through ``WalkForwardExperimentResult.load`` with format,
  checksum, exact Datetime(ns)/Float64 schema, row-count, fold-offset, interval,
  finite-value, identity, and chronological-order validation. Fitted executable
  model objects remain outside the artifact; only their reproducible identities
  are retained.
- Acceptance coverage round-trips every evidence category, rejects replacement
  of an existing destination, and rejects modified equity or an unsupported
  artifact version. Focused local evidence passed **27 walk-forward tests**.
  Full local evidence on macOS / CPython 3.10.20 passed **2,023 tests** at
  **86% aggregate coverage**, all six module coverage floors including
  **83.42%** for the optimizer, **10/10** financial mutation checks,
  frozen-lock, Ruff, mypy over 55 source files, native-warning,
  notebook-cleanliness, strict Sphinx, wheel/sdist, Twine, and release-artifact
  verification gates. Forecast-scalar integration, hosted evidence, and
  quant/research-owner approval keep P1.6 open. This work remains local and
  will not be pushed unless explicitly requested.

### 2026-09-12 — Thirty-first slice (fixed forecast scale/cap/combine)

- Added long-form Polars forecast stages keyed by normalized timestamp, symbol,
  and rule. Fixed positive per-rule scalars feed a symmetric cap while preserving
  detached raw, scaled, capped, and availability columns.
- Added fixed and equal-weight combination with a complete rule contribution
  table and one combined ``raw_forecast`` per timestamp/symbol. Fixed weights
  sum to one, so duplicated identical rules receive no implicit diversification
  multiplier. Missing configured rules fail by default; the explicit zero policy
  retains an unavailable row with zero contribution and does not silently
  renormalize remaining rules.
- Acceptance coverage matches manual scale/cap/weight calculations, proves
  future rows cannot change earlier fixed output, confirms returned audit frames
  are detached, and feeds the combined output directly into the existing
  volatility-target sizer. The documented offline example and consolidated local
  gates recorded in the next slice passed. Historical weights/correlation,
  durable contribution evidence, diversification scaling, and
  quant/research-owner approval keep P2.3 open. This work remains local and will
  not be pushed unless explicitly requested.

### 2026-09-12 — Thirty-fourth slice (durable forecast contribution evidence)

- Added a separate version-one ``gambit.forecast-combination`` artifact. Atomic
  publication writes a canonical manifest plus uncompressed Arrow tables for
  combined forecasts and the complete rule-contribution ledger, fsyncs files and
  directories, refuses to overwrite an existing destination, and records each
  table's SHA-256 digest and row count.
- Loading admits only the declared filenames, exact schemas, bounded files,
  checksums, row counts, sorted unique identities, coherent availability/null
  state, finite numeric values, valid weights/scales, and contributions matching
  ``capped_forecast * effective_weight * diversification_multiplier``. Combined
  forecasts and available-rule counts must reconcile exactly to their ledger.
- Added ``ForecastCombinationResult.save/load`` and the public
  ``ForecastCombinationResultError``. Round-trip coverage preserves both
  detached tables and rejects overwrite, corruption, unsupported versions, and
  unreconciled output. API stability, feature posture, risk guidance, and the
  changelog describe this durable evidence boundary.
- Focused local evidence passed **32 forecast, public-API, and executable-example
  tests**, plus Ruff, mypy, and strict Sphinx. Full local evidence on macOS /
  CPython 3.10.20 passed **2,042 tests** at **86% aggregate coverage**, with
  **81%** forecasting-module, **78%** forecast-persistence-module, and **83.36%**
  optimizer coverage, all six enforced module floors, **10/10** financial
  mutation checks, frozen-lock, Ruff, mypy over 55 source files,
  native-warning, notebook-cleanliness, strict Sphinx, wheel/sdist, Twine, and
  release-artifact verification gates. The isolated build initially lacked
  sandbox DNS and passed unchanged with approved network access.
  Quant/research-owner approval is the remaining P2.3 gate. This work remains
  local and will not be pushed unless explicitly requested.

### 2026-09-12 — Thirty-second slice (training-only forecast scalars)

- Added a historical scalar estimator for wide rule-forecast columns. Each
  positive scalar targets a configured mean absolute forecast using only finite
  observations at or before a declared cutoff; insufficient history, duplicate
  rule columns, non-chronological timestamps, and all-zero history fail
  explicitly.
- Added immutable fitted scalar evidence with per-rule observation counts and an
  ``as_of`` timestamp. The fitted result constructs the fixed scale/cap stage
  without discarding its estimated values.
- Integrated the estimator through
  ``WalkForwardTrainingSet.fit_forecast_scalars``. The adapter passes only the
  fit frame and forces the cutoff to the final fit timestamp alongside the
  existing covariance and tail-risk adapters, completing the remaining P1.6
  implementation checklist item.
- Focused local evidence passed **43 forecast, walk-forward, and public-API
  tests**, plus the documented offline example. Full local evidence on macOS /
  CPython 3.10.20 passed **2,035 tests** at **86% aggregate coverage**, with
  **81%** forecasting-module coverage, all six enforced module floors,
  **10/10** financial mutation checks, frozen-lock, Ruff, mypy over 55 source
  files, native-warning, notebook-cleanliness, strict Sphinx, wheel/sdist,
  Twine, and release-artifact verification gates. The isolated build initially
  lacked sandbox DNS and passed unchanged with approved network access.
  Quant/research-owner approval still gates P1.6. Estimated weights/correlation,
  diversification scaling, durable contribution evidence, and owner approval
  keep P2.3 open. This work remains local and will not be pushed unless
  explicitly requested.

### 2026-09-12 — Thirty-third slice (training-only forecast combination estimates)

- Added a historical combination estimator for wide scaled/capped rule columns.
  It uses complete rows through a declared cutoff, requires a configurable
  minimum history, derives normalized inverse-volatility weights and empirical
  correlation, and fails explicitly for constant or non-finite rule history.
- Added bounded diversification scaling from ``1 / sqrt(w' C w)``. The fitted
  artifact retains detached weights, correlation, observation count, cutoff,
  realized multiplier, and configured maximum. Perfectly duplicated rules have
  a multiplier of one and therefore receive no unwarranted diversification
  credit.
- Added explicit missing-rule renormalization alongside the existing fail and
  zero policies. Contribution rows retain base weight, effective weight, and
  diversification multiplier, and an entirely unavailable group fails instead
  of producing an invented forecast.
- Added ``WalkForwardTrainingSet.fit_forecast_combination`` so the estimator sees
  only owned fit rows and uses the final fit timestamp as its cutoff. Public API,
  feature posture, strategy/risk guidance, changelog, and the executable offline
  example describe the boundary.
- Focused local evidence passed **48 forecast, walk-forward, and public-API
  tests**, Ruff, mypy, and the documented offline example. Full local evidence
  on macOS / CPython 3.10.20 passed **2,040 tests** at **86% aggregate
  coverage**, with **80%** forecasting-module and **83.36%** optimizer coverage,
  all six enforced module floors, **10/10** financial mutation checks,
  frozen-lock, Ruff, mypy over 55 source files, native-warning,
  notebook-cleanliness, strict Sphinx, wheel/sdist, Twine, and release-artifact
  verification gates. The isolated build initially lacked sandbox DNS and passed
  unchanged with approved network access. Durable contribution persistence and
  quant/research-owner approval keep P2.3 open. This work remains local and will
  not be pushed unless explicitly requested.

### 2026-09-12 — Thirty-fifth slice (reconciled cost and turnover diagnostics)

- Added a Polars cost/turnover analyzer over explicitly attributed incremental
  P&L and executed-trade rows. Daily, weekly, or monthly output is keyed by
  period, instrument, and rule and retains the fixed capital/bucket assumptions,
  gross/net P&L and returns, signed fee and commission totals, explicit cost
  drag, absolute traded notional, capital-normalized turnover, and trade count.
- The analyzer requires gross minus net P&L to reconcile to the actual trade
  ledger's fees and commissions within a declared tolerance. Gross P&L is
  defined after fill-price effects, so slippage is never added again as an
  invented fee. Numeric types, finite values, positive multipliers, nonzero
  quantities, and non-empty attribution identities fail explicitly.
- Added manual zero-cost, controlled high-turnover/cost-drag, multi-rule,
  malformed-input, and detached-result acceptance coverage plus an executable
  offline example. Public API, feature posture, risk guidance, and changelog
  describe that caller-supplied rule attribution is required; shared-position
  ownership is not guessed.
- Focused local evidence passed **19 cost-diagnostic, public-API, and executable
  risk-example tests**, plus Ruff, mypy, the standalone example, and strict
  Sphinx. Full local evidence on macOS / CPython 3.10.20 passed **2,048 tests**
  at **86% aggregate coverage**, with **86%** cost-diagnostics-module coverage,
  all six enforced module floors, **10/10** financial mutation checks,
  frozen-lock, Ruff, mypy over 55 source files, native-warning,
  notebook-cleanliness, strict Sphinx, wheel/sdist, Twine, and release-artifact
  verification gates. The isolated build initially lacked sandbox DNS and
  passed unchanged with approved network access. Immutable pre-cost references,
  slippage/impact decomposition, sensitivity sweeps, buffered comparisons, and
  quant/analytics-owner approval keep P2.4 open. This work remains local and
  will not be pushed unless explicitly requested.

### 2026-09-12 — Thirty-sixth slice (immutable execution-price attribution)

- Added an immutable execution-price diagnostic to built-in simple-simulator
  fills. It preserves the pre-cost reference price, the slippage/impact model
  name and adjustment, a separate rounding adjustment, and the final fill price;
  construction, callback admission, and account ingestion require the
  decomposition to reconcile after mutable trade callbacks.
- Account trade exports retain nullable diagnostic columns and a signed monetary
  price effect, where positive is adverse and negative is price improvement.
  Custom simulator fills remain supported, but their missing evidence is
  explicit rather than reconstructed from an unknowable reference price.
- Extended cost reports with attributed/missing fill counts and a detached
  model-level price-effects table separating modeled and rounding contributions.
  These values decompose gross P&L and never enter the existing fee/commission
  reconciliation, preventing a second slippage charge.
- Focused local evidence passed **117 execution-cost, boundary, cost-diagnostic,
  public-API, and executable risk-example tests**, plus Ruff, mypy, the standalone
  example, and strict Sphinx. Full local evidence on macOS / CPython 3.10.20
  passed **2,054 tests** at **86% aggregate coverage**, with **85%**
  cost-diagnostics-module coverage, all six enforced module floors, **10/10**
  financial mutation checks, frozen-lock, Ruff, mypy over 55 source files,
  native-warning, notebook-cleanliness, strict Sphinx, wheel/sdist, Twine, and
  release-artifact verification gates. The isolated build initially lacked
  sandbox DNS and passed unchanged with approved network access. Sensitivity
  sweeps, buffered comparisons, representative evidence, and
  quant/analytics-owner approval keep P2.4 open. This work remains local and
  will not be pushed unless explicitly requested.

### 2026-09-12 — Thirty-seventh slice (repeatable cost-sensitivity boundary)

- Added immutable cost-sensitivity cases with canonical JSON-scalar assumptions,
  unsigned seeds, buffered/unbuffered labels, and deterministic case SHA-256
  identities. A runner binds the surface to explicit input and strategy
  fingerprints, executes cases once in declared order, and requires the same
  finite named metrics from every independent path.
- Added detached long-form results that repeat the complete assumptions and all
  fingerprints on every metric row. Exact case failures retain their identity
  and original cause; malformed result schemas, fingerprints, ordering,
  metadata, assumptions, and incomparable metric sets fail explicitly.
- Added paired buffering comparisons keyed by a caller-declared comparison
  identity. They report only the observed ``buffered - unbuffered`` difference
  and deliberately impose no monotonic-cost or performance assertion when
  execution, risk, or strategy paths change.
- Added a controlled executable cost/participation/buffering surface and manual
  coverage for deterministic replay, path-dependent non-monotonic outcomes,
  immutable ownership, complete-pair selection, malformed cases, evaluator
  failures, and fingerprint reconciliation. Mypy now explicitly covers both
  P2.4 modules instead of reaching them only through a skipped import.
- Focused local evidence passed **33 cost-sensitivity, cost-diagnostic,
  public-API, and executable risk-example tests**, plus Ruff, mypy over 57 source
  files, the standalone example, and strict Sphinx. Full local evidence on macOS
  / CPython 3.10.20 passed **2,066 tests** at **86% aggregate coverage**, with
  **83%** cost-sensitivity-module coverage, all six enforced module floors,
  **10/10** financial mutation checks, frozen-lock, Ruff, mypy over 57 source
  files, native-warning, notebook-cleanliness, strict Sphinx, wheel/sdist, Twine,
  and release-artifact verification gates. Initial sandbox dependency resolution
  lacked DNS; the complete gate passed unchanged with approved network access.
  Representative strategy evidence and a real buffered/unbuffered comparison
  wait on P1.7's executable target layer; quant/analytics-owner approval also
  remains pending. This work remains local and will not be pushed unless
  explicitly requested.

### 2026-09-12 — Thirty-eighth slice (executable exposure targets)

- Added an experimental conversion boundary from base-currency exposure targets
  to deterministic whole-contract targets and detached incremental market-order
  proposals. Currency-labelled point-in-time local prices, positive contract
  multipliers, and an explicit FX snapshot determine base-currency unit notionals.
- Added per-instrument whole-lot rules with half-away-from-zero or toward-zero
  rounding. Diagnostics retain raw and rounded quantities, achieved exposure,
  tracking error, current holdings, every still-open pending quantity, projected
  holdings, and the resulting incremental order quantity.
- Cancellation-requested quantities remain reserved until acknowledged, so an
  unchanged target cannot create duplicate exposure. Canonical contract identity,
  exact instrument inputs, valuation-grid membership, market-data cutoffs,
  currency agreement, finite positive prices, available FX, and signed platform
  quantity bounds fail explicitly. The builder proposes orders only and does not
  bypass supported risk admission.
- Focused local evidence passed **41 executable-target, sizing, currency,
  public-API, and executable risk-example tests**, plus Ruff, mypy over 58 source
  files, the standalone example, and strict Sphinx. Full local evidence on macOS /
  CPython 3.10.20 passed **2,079 tests** at **86% aggregate coverage**, with
  **84%** executable-target-module coverage, all six enforced module floors,
  **10/10** financial mutation checks, frozen-lock, Ruff, mypy over 58 source
  files, native-warning, notebook-cleanliness, strict Sphinx, wheel/sdist, Twine,
  and release-artifact verification gates. Initial sandbox dependency resolution
  lacked DNS; the complete gate passed unchanged with approved network access.
  No-trade buffering, post-rounding risk/constraint rechecks, supported admission,
  representative evidence, and quant/execution-owner approval keep P1.7 open.
  This work remains local and will not be pushed unless explicitly requested.

### 2026-09-13 — Thirty-ninth slice (deterministic no-trade buffering)

- Added an optional finite non-negative ``no_trade_band`` to each tradable-unit
  rule. Its units are an absolute amount in the calculation base currency, and
  its inclusive symmetric boundary is centered on the rounded executable target
  rather than an untradable fractional quantity. A zero band preserves the
  unbuffered reference path.
- Buffer decisions compare the rounded target exposure with projected exposure,
  including current holdings and every still-open order. A position inside the
  band emits no proposal; a position outside trades to the deterministic rounded
  target. Quantity and exposure arithmetic must remain within explicit platform
  and finite-value bounds.
- Extended detached diagnostics with rounded-target and projected exposures,
  the unbuffered quantity, inclusive-band decision, applied-buffer flag,
  post-order quantity, achieved exposure, and actual residual tracking error.
  The documented example now demonstrates one buffered and one executable
  adjustment without implying submission or risk admission.
- Focused local evidence passed **48 executable-target, sizing, currency,
  public-API, and executable risk-example tests**, including a controlled
  oscillating-target comparison, pending-order projection, inclusive boundaries,
  invalid band values, and an outside-band flattening move. Ruff, mypy over 58
  source files, the standalone example, and strict Sphinx also passed. Full local
  evidence on macOS / CPython 3.10.20 passed **2,086 tests** at **86% aggregate
  coverage**, with **84%** executable-target-module coverage, all six enforced
  module floors, **10/10** financial mutation checks, frozen-lock, Ruff, mypy
  over 58 source files, native-warning, notebook-cleanliness, strict Sphinx,
  wheel/sdist, Twine, and release-artifact verification gates. The initial
  sandbox run reached the isolated release build before dependency resolution
  lacked DNS; the complete gate passed unchanged with approved network access.
  Post-rounding risk/constraint rechecks, buffer overrides for required
  reductions, supported admission, representative evidence, and
  quant/execution-owner approval keep P1.7 open. This work remains local and
  will not be pushed unless explicitly requested.

### 2026-09-13 — Fortieth slice (achieved target risk evidence)

- Added a detached standard exposure table for the actual post-rounding and
  post-buffer portfolio. Each row identifies its symbol, contract group, asset
  class, base currency, base-currency price, whole quantity, multiplier, net
  exposure, and gross exposure, so existing risk measures consume the same
  achieved state represented by the order diagnostics.
- Added optional point-in-time risk-measure evaluation directly to executable
  target construction. Covariance, tail-risk, scenario, and ordinary exposure
  measures retain their existing calculation context and lookahead checks; an
  omitted measure set leaves risk explicitly absent rather than inventing a
  portfolio metric.
- Result accessors return owned exposure frames and risk data. Coverage proves
  that rounding and an applied no-trade band flow into achieved volatility and
  net exposure, local EUR prices translate into USD before risk evaluation,
  caller mutation cannot rewrite retained evidence, and future-dated models fail.
- Focused local evidence passed **69 executable-target, sizing, currency,
  covariance, tail-risk, generic-risk, public-API, and executable risk-example
  tests**, plus Ruff, mypy over 58 source files, the standalone example, and
  strict Sphinx. Full local evidence on macOS / CPython 3.10.20 passed **2,089
  tests** at **86% aggregate coverage**, with **85%** executable-target-module
  coverage, all six enforced module floors, **10/10** financial mutation checks,
  frozen-lock, Ruff, mypy over 58 source files, native-warning,
  notebook-cleanliness, strict Sphinx, wheel/sdist, Twine, and release-artifact
  verification gates. The sandbox run reached the isolated release build before
  dependency resolution lacked DNS; the complete gate passed unchanged with
  approved network access. Constraint rechecks, buffer overrides for required
  reductions, supported admission, representative evidence, and
  quant/execution-owner approval keep P1.7 open. This work remains local and
  will not be pushed unless explicitly requested.

### 2026-09-13 — Forty-first slice (shared executable-target admission)

- Routed every nonzero post-buffer target proposal through the existing
  ``decide_order`` boundary. Admission sees caller-supplied pending orders plus
  earlier accepted proposals, matching Strategy's sequential reservation model.
- Added a reusable ``LongOnly`` policy that rejects any sell whose independently
  reachable endpoint is short. Opposite pending orders provide no admission
  credit, while buys and genuine short reductions remain possible.
- Target results retain detached decisions for accepted and rejected proposals.
  Diagnostics distinguish candidate and admitted quantities and record status,
  policy, code, and message; returned orders, achieved exposure, tracking error,
  and optional achieved risk include accepted quantities only.
- The builder remains non-submitting. Orders returned through a Strategy rule
  are admitted again against then-current engine state. Buffer overrides for
  mandatory reductions and representative adapter evidence remain pending, as
  does quant/execution-owner approval.
- Focused local evidence passed **74 executable-target, pre-trade-risk,
  fill-sequence, control-plane, and public-API tests**, plus Ruff, mypy over 58
  source files, the executable example, and strict Sphinx. Full local evidence
  on macOS / CPython 3.10.20 passed **2,091 tests** at **86% aggregate
  coverage**, with **86%** executable-target-module coverage, all six enforced
  module floors, **10/10** financial mutation checks, frozen-lock, Ruff, mypy,
  native-warning, notebook-cleanliness, strict Sphinx, wheel/sdist, Twine, and
  release-artifact verification gates. This work remains local and will not be
  pushed unless explicitly requested.

### 2026-09-13 — Forty-second slice (required-reduction buffer overrides)

- Added a policy-owned reduction hook used only when a nonzero target adjustment
  would otherwise be suppressed by its no-trade band. ``LongOnly`` and
  ``MaxPositionQuantity`` identify moves that improve an existing breach using
  projected holdings, including still-open orders.
- Required reductions bypass the buffer but not admission. Diagnostics retain
  both the inside-band condition and an explicit override flag, followed by the
  ordinary accepted/rejected policy evidence and accepted-only achieved state.
- Controlled long- and short-breach cases prove that small reductions remain
  executable while ordinary in-band changes stay suppressed. Custom policy
  hooks are mutation-checked at the shared risk boundary. Supported Strategy
  adapter evidence, representative evidence, and quant/execution-owner approval
  keep P1.7 open.
- Focused local evidence passed **75 executable-target, pre-trade-risk,
  fill-sequence, control-plane, and public-API tests**, plus Ruff, mypy over 58
  source files, the executable example, and strict Sphinx. Full local evidence
  on macOS / CPython 3.10.20 passed **2,092 tests** at **86% aggregate
  coverage**, with **86%** executable-target-module and **94%** risk-module
  coverage, all six enforced module floors, **10/10** financial mutation checks,
  frozen-lock, Ruff, mypy, native-warning, notebook-cleanliness, strict Sphinx,
  wheel/sdist, Twine, and release-artifact verification gates. The sandbox run
  reached the isolated build before DNS resolution failed; the unchanged gate
  passed with approved network access. This work remains local and will not be
  pushed unless explicitly requested.

### 2026-09-13 — Forty-third slice (supported executable-target Strategy adapter)

- Added typed point-in-time target inputs and a callable ``ExecutableTargetRule``
  that fits the existing Strategy rule contract. It receives the live account
  and immutable pending-order view, delegates conversion/buffering/admission to
  the target builder, retains the latest detached evidence, and returns fresh
  accepted orders through Strategy validation and final risk re-admission.
- Added a deterministic end-to-end Strategy fixture and executable documentation
  example with a two-bar fill lag. The second target evaluation reserves the
  still-open three-unit order and emits no duplicate; the original order fills
  on the third timestamp with its decision-time quantity preserved in Strategy's
  audit snapshot.
- Documented the operational requirement to register equivalent policies on the
  adapter and Strategy so construction evidence and final admission do not
  drift. With representative rounding, FX/multiplier, small-target,
  impossible-price, partial-fill/pending lifecycle, breach-reduction, buffering,
  achieved-risk, and Strategy-adapter cases now covered, P1.7 implementation and
  its engineering acceptance checklist are complete. Quant/execution-owner
  approval remains an external production signoff.
- Focused local evidence passed **42 executable-target, public-API, and
  executable risk-example tests**, plus the standalone adapter example, Ruff,
  mypy over 58 source files, and strict Sphinx. Full local evidence on macOS /
  CPython 3.10.20 passed **2,094 tests** at **86% aggregate coverage**, with
  **86%** executable-target-module and **94%** risk-module coverage, all six
  enforced module floors, **10/10** financial mutation checks, frozen-lock,
  Ruff, mypy, native-warning, notebook-cleanliness, strict Sphinx, wheel/sdist,
  Twine, and release-artifact verification gates. The sandbox run reached the
  isolated build before DNS resolution failed; the unchanged gate passed with
  approved network access.

### 2026-09-13 — Forty-fourth slice (P1.7 owner-review packet)

- Added `P1_7_SIGNOFF.md`, pinned to the tested implementation baseline, with a
  requirement-to-test evidence matrix, explicit operational decisions and
  non-goals, reviewer commands, and immutable-commit/evidence fields.
- Kept the gate truthfully open: automation cannot populate the named reviewer,
  date, decision, conditions, or evidence location. The quant/execution owner
  must record that external decision before experimental status can change.
- The repository owner subsequently provided explicit approval in the workspace
  session on 2026-09-13, acting as quant/execution owner. The decision and
  reviewed commit are recorded in `P1_7_SIGNOFF.md`; P1.7 is complete.

For each slice: add or identify the safety net, reproduce the gap, make the
smallest coherent change, run focused and full gates, attach before/after
evidence, update user-facing contracts, remove obsolete paths, and retain a clear
rollback or forward-fix point. A checked box without linked evidence does not
satisfy a production gate.
