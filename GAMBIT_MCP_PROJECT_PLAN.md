# Gambit MCP Server — Production Project Plan

Status: **draft for product, quant/domain, security, and operations approval**.
This document is a plan, not production-readiness evidence. Checkbox completion
requires the evidence named in the corresponding exit criteria.

## 1. Decision summary

Build `gambit-mcp` as a **separate, deployable Python service** that depends on
the published `gambit-markets` package through its documented public API. Do not
embed MCP transport, authentication, or deployment dependencies in the Gambit
library.

The first production boundary is deliberately narrow:

- read-only quantitative research and historical-backtesting assistance;
- deterministic, bounded tools over explicit typed inputs or server-issued
  dataset/result handles;
- no live trading, brokerage connectivity, order routing, autonomous execution,
  arbitrary Python callbacks, notebook execution, or caller-selected host paths;
- local `stdio` support for development and trusted desktop clients;
- authenticated Streamable HTTP at `/mcp` for deployment;
- one end-to-end walking skeleton before a broad tool catalog.

The service must preserve Gambit's documented beta/experimental capability
labels. An MCP tool is not allowed to describe an experimental Gambit feature as
production-qualified merely because the adapter itself is stable.

## 2. Baselines and governing material

Record immutable commit SHAs in the implementation repository before work begins.

| Input | Planning baseline | Material applied |
|---|---|---|
| `joshuamyers22/production-project-template` | Local `main` at `e132c6e1f1844f1112d2aa69d5ca045422b8a5cd`; reverify at kickoff | `templates/PROJECT_BRIEF.md`, `templates/IMPROVEMENT_PLAN.md`, production repository standard, Python API-service archetype, threat-model and release-readiness templates |
| `joshuamyers22/gambit` | Local `production-io-admission` at `9c550bdae592e975f12046ebbb8d690889fd9206`; replace with the approved dependency SHA/tag | `PROJECT_BRIEF.md`, `FEATURE_STATUS.md`, `API_STABILITY.md`, `THREAT_MODEL.md`, `PRODUCTION_READINESS_PLAN.md`, public API and tests |
| MCP specification and Python SDK | Pin an approved release and protocol compatibility matrix in an ADR and lockfile | tools/resources semantics, structured output, stdio, Streamable HTTP, authorization, lifecycle and deployment behavior |

Before implementation, verify both repository baselines against GitHub and
record any drift. Never depend on a moving Git branch in a production build.

## 3. Outcome

### Problem and users

Quantitative researchers and strategy developers need a safe, discoverable way
for MCP clients to validate data, execute approved Gambit research operations,
and inspect results without giving a model arbitrary code execution or ambient
filesystem access.

### Critical journeys

1. A client discovers the server, maturity notice, tool schemas, and limits.
2. A user validates bounded market data and receives structured findings that
   distinguish correctable input errors from service/protocol failures.
3. A user submits an approved, versioned research specification against an
   authorized dataset handle, starts or invokes a bounded backtest, and receives
   a result handle plus provenance rather than an oversized model context.
4. A user reads a compact summary and paginates approved result resources while
   retaining run, input, configuration, code, and artifact identities.
5. An operator can attribute a request, enforce quotas, diagnose failure,
   revoke access, and roll back the exact deployed artifact without exposing
   market data or strategy parameters in logs.

### Measurable success criteria

- A clean checkout reproduces lint, type, unit, contract, integration, security,
  artifact, container, and documentation gates from a frozen lockfile.
- The walking skeleton passes against at least two independent MCP clients over
  `stdio` and Streamable HTTP.
- Every tool has JSON input and output schemas, bounds, timeout/cancellation
  behavior, authorization scope, audit event, and golden contract tests.
- Identical logical inputs, approved Gambit version, and configuration produce
  the same canonical result/provenance identity or a documented invalidation.
- No request can read an arbitrary path, fetch an arbitrary URL, import user
  code, execute a subprocess, or invoke live-trading behavior.
- Load tests demonstrate the approved throughput and latency objectives without
  unbounded queues, memory growth, or publication of partial successful results.
- A restore drill, dependency-failure drill, compromised-token exercise, and
  rollback drill pass before production promotion.

### Explicit non-goals for v1

- Live orders, broker credentials, exchange connectivity, or investment advice.
- Executing uploaded Python, pickles, notebooks, plugins, callbacks, or native
  libraries.
- General access to every symbol in `gambit.__all__`.
- Treating MCP, OAuth, checksums, or provenance as proof that financial results
  are correct.
- Multi-tenant strategy collaboration, a general data lake, or long-term source
  market-data custody.
- Prompts, sampling, roots, or server-initiated model behavior unless a later ADR
  identifies a concrete journey and security review.

## 4. Constraints and service objectives

Initial values below are design targets; owners must approve or replace them.

| Concern | Initial target |
|---|---|
| Runtime | Linux container; CPython version supported by both the selected MCP SDK and pinned Gambit release |
| Availability | 99.9% monthly for discovery and synchronous tools, excluding declared maintenance |
| Latency | discovery/resource metadata p95 <= 250 ms; validation p95 <= 2 s for admitted payload; backtest submission p95 <= 500 ms; measure end-to-end at the ingress |
| Capacity | Explicit request-byte, row, column, concurrency, CPU-time, memory, result-size, pagination, and queue limits; reject before expensive parsing when possible |
| Overload | Bounded queue; per-principal quotas; `429`/retry guidance for admission failure; cancellation/deadline propagation; never silently truncate financial results |
| Recovery | Configuration/audit RPO <= 5 min and RTO <= 60 min; result-object targets set by data owner; reconstructible caches are not sources of truth |
| Data | Assume market data, strategy definitions, positions, and results are confidential; no payload logging; retention and deletion are explicit per artifact class |
| Tenancy | Principal and tenant identity on every remote request, storage key, quota, metric dimension, and audit event; deny cross-tenant handles |

## 5. Proposed system boundary

```text
MCP client
   |
   | stdio (trusted local) or TLS + OAuth (remote)
   v
transport/auth adapter -> request admission -> application use case
                                              |       |
                                              |       +-> audit/metrics/traces
                                              v
                                      owned Gambit port
                                              |
                          pinned gambit-markets public API
                                              |
                     isolated worker + bounded artifact store
```

### Architecture rules

- Protocol models terminate at the delivery adapter. Translate them into owned
  application/domain types; do not pass raw MCP dictionaries into Gambit.
- A small owned port wraps the exact Gambit operations used by the service.
  Contract tests pin behavior at this boundary and make version upgrades explicit.
- Construct dependencies in one composition root. Isolate clock, identity,
  object storage, queue, worker execution, and Gambit adapter for deterministic tests.
- Remote requests are stateless. Cross-call work uses opaque, high-entropy,
  server-issued dataset/job/result handles bound to tenant and authorization.
- Execute expensive parsing and backtests in resource-restricted workers with
  wall-clock deadlines and termination. Do not run untrusted inputs in the MCP
  web process or with release/cloud-administration credentials.
- Publish artifacts atomically: stage, validate manifest/digests/schema and
  provenance, then expose the handle. A failed or cancelled run never appears as
  successful.
- Treat all model-provided strings and resource contents as untrusted data, not
  instructions. Tool output must be bounded and must not echo secrets or raw
  proprietary datasets by default.

### Repository shape

Create a new `~/Projects/gambit-mcp` repository from the production template's
Python API-service archetype:

```text
gambit-mcp/
├── .github/workflows/{ci,release}.yml
├── docs/{architecture,operations,tool-contracts}.md
├── templates/{ADR,INCIDENT_REVIEW,THREAT_MODEL}.md
├── src/gambit_mcp/
│   ├── delivery/{mcp_server,stdio,http}.py
│   ├── application/{catalog,validate,submit,results}.py
│   ├── domain/{contracts,errors,handles,limits}.py
│   ├── infrastructure/{auth,gambit_adapter,jobs,storage,telemetry}.py
│   ├── settings.py
│   └── main.py
├── tests/{unit,contract,integration,e2e,security}/
├── Dockerfile
├── Makefile
├── PROJECT_BRIEF.md
├── REPRODUCIBILITY.md
├── SECURITY.md
├── THREAT_MODEL.md
├── RELEASE_READINESS.md
├── pyproject.toml
├── requirements.runtime.txt
└── uv.lock
```

Keep the MCP server out of the Gambit repository unless an ADR demonstrates that
coupled release cadence and dependency ownership are safer than isolation.

## 6. Initial MCP contract

### Walking skeleton

Implement only these capabilities first:

| MCP primitive | Name | Purpose | Side effect |
|---|---|---|---|
| Resource | `gambit://server/about` | Server version, pinned Gambit version, protocol versions, maturity and non-advice notice | None |
| Resource | `gambit://capabilities` | Gambit feature-status projection and supported tool limits | None |
| Tool | `gambit_validate_market_data` | Validate bounded inline rows or an authorized dataset handle using documented Gambit validation | Read-only |
| Tool | `gambit_get_result_summary` | Return a bounded summary for a tenant-bound result handle | Read-only |

The walking skeleton proves discovery, structured input/output, Gambit adapter,
authorization, audit, telemetry, packaging, deployment, and one real domain
operation. Do not add backtest execution until this slice is production-shaped.

### Candidate v1 expansion

Add tools one at a time behind separate acceptance evidence:

1. `gambit_register_dataset` — register an object-store key or controlled upload;
   never accept a filesystem path or arbitrary URL.
2. `gambit_submit_backtest` — accept only a versioned declarative schema mapped
   to an allowlisted set of built-in components. No module names, expressions,
   source code, pickles, callbacks, or dynamic imports.
3. `gambit_get_job` and `gambit_cancel_job` — tenant-bound job lifecycle with
   idempotency and explicit terminal states.
4. Paginated result resources such as
   `gambit://results/{result_id}/summary` and approved table projections. Enforce
   field allowlists, row/byte limits, stable cursors, and redaction.
5. Approved risk/stress and executable-target calculations only after the
   Gambit capability is accepted for the claimed use and independently checked.

If a safe declarative strategy boundary cannot express an intended backtest,
defer the tool. Do not bridge the gap with arbitrary code execution.

### Contract requirements for every tool

- Stable names and descriptions that state financial scope and side effects.
- Closed, versioned schemas; reject unknown fields, non-finite values, invalid
  timestamps, fractional quantities, oversized collections, and ambiguous units.
- Structured output plus a short human-readable summary. Large tables are
  resources/artifacts, not inline tool content.
- Domain/input failures are actionable tool errors; malformed protocol messages,
  unknown tools, and internal protocol faults use protocol errors. Never expose
  stack traces, paths, tokens, SQL, or internal object keys.
- Deadline, cancellation, idempotency, retry, and partial-failure semantics are
  explicit. Create-like calls require a client idempotency key scoped to principal.
- Tool annotations are conservative and tested, but authorization never trusts a
  client or model's interpretation of annotations.
- Examples cover the smallest valid call, validation failure, authorization
  failure, quota rejection, timeout, cancellation, and deterministic replay.

## 7. Protocol and transport decisions

- Pin the MCP Python SDK in `uv.lock`; isolate SDK construction in the delivery
  layer and record upgrades in an ADR/changelog.
- At kickoff, declare the exact supported MCP revisions and verify them with
  compatibility tests. Prefer the current stateless revision for remote clients
  while supporting the approved legacy revision only if required by named clients.
- Use `stdio` only for local/trusted-process mode. Send protocol messages to
  stdout and diagnostics to stderr; include a test that stray application output
  cannot corrupt the protocol stream.
- Use Streamable HTTP for remote deployment. Do not build a new deployment on
  the legacy HTTP+SSE transport.
- Validate `Host` and `Origin`, bind locally by default, terminate TLS at an
  approved ingress, cap request bodies, set connection/read/write/idle timeouts,
  and configure trusted proxy headers explicitly.
- Expose unauthenticated liveness with no dependency or configuration details;
  protect readiness/diagnostic endpoints according to platform policy.
- Do not rely on hidden transport sessions for application state or sticky
  routing. If legacy sessionful clients are supported, document the state-store,
  affinity, expiry, failover, and mixed-version deployment contract separately.

## 8. Security and privacy plan

Create `THREAT_MODEL.md` before enabling remote access. At minimum cover:

| Threat | Required control/evidence |
|---|---|
| Cross-tenant handle access | Random opaque handles, tenant binding at lookup, authorization on every operation, negative tests |
| Arbitrary file/URL/code access | No path/URL/code parameters; owned object-store adapter; allowlisted declarative components; static and dynamic abuse tests |
| Prompt/tool-output injection | Treat dataset metadata and errors as untrusted; bounded structured output; escaping/redaction tests |
| Resource exhaustion | Pre-parse byte limits, schema/row/column bounds, quotas, bounded queues, isolated worker CPU/RSS/time limits, load and decompression-bomb tests |
| Gambit native-parser compromise | Prefer safer admitted formats where possible; isolate native work; pin artifacts; sanitizer/fuzz evidence inherited only for the exact Gambit build |
| OAuth/token confusion | Standards-compliant protected-resource metadata; validate issuer, audience/resource, signature, expiry, not-before, scopes and tenant; bind client credentials to issuer |
| SSRF/DNS rebinding | No arbitrary fetch; Host/Origin allowlists; egress deny by default; ingress regression tests |
| Data leakage through telemetry | Field allowlist, payload suppression, secret scanner, log-capture tests, restricted audit access and retention |
| Supply-chain/release compromise | Frozen dependencies, hashes, pinned CI actions, SBOM/provenance, artifact signing/attestation, least-privilege trusted publishing |
| Incorrect financial result | Independent golden/property corpus, provenance, explicit assumptions/maturity, no investment-advice claim, owner approval |

Remote authorization should use an existing approved identity provider. The MCP
service acts as a resource server and publishes protected-resource metadata.
Define scopes no broader than needed, for example `gambit:read`,
`gambit:validate`, `gambit:run`, and `gambit:admin`; keep administration off the
model-facing MCP tool surface. Local stdio credentials come from an explicit
allowlisted environment or OS credential integration, never command arguments.

## 9. Data, job, and consistency contracts

- **Sources of truth:** caller-owned source dataset plus immutable identity;
  versioned request specification; pinned server/Gambit build; append-only audit
  record; atomically published result manifest and objects.
- **Handles:** opaque, tenant-bound, expiring where appropriate, non-semantic,
  and never derived from a raw path. Reject guessed, expired, revoked, or
  wrong-tenant handles without revealing existence.
- **Idempotency:** `(tenant, principal, tool, idempotency_key)` maps to one
  canonical request digest and result. Reuse with different input is rejected.
- **Jobs:** `queued -> running -> succeeded | failed | cancelled | expired`.
  Terminal states are immutable. Leases have fencing tokens so a retried worker
  cannot publish after losing ownership.
- **Artifacts:** stage under a unique generation; validate size, schemas,
  digests, provenance, and reconciliation; atomically publish the manifest last.
  Never overwrite a result ID.
- **Retention:** document TTL, legal hold, deletion latency, backup scope, restore
  behavior, and audit retention separately for inputs, jobs, outputs, logs, and
  reconstructible caches.
- **Compatibility:** version tool schemas and stored manifests. Support
  mixed-version rollout or reject unsupported versions explicitly; never infer
  missing historical financial facts.

## 10. Observability and operations

Every request gets a correlation ID and records: authenticated principal/tenant
identifier (privacy-safe), tool name, schema version, admission outcome, duration,
queue/worker duration, terminal status, bounded input/output sizes, pinned
Gambit/server versions, and result/provenance ID. Do not record payloads.

Define dashboards and alerts for availability, p50/p95/p99 latency, error class,
authentication failure, authorization denial, throttling, queue depth/age,
worker saturation/termination, memory/CPU, cancellation, artifact-publication
failure, and storage errors. Alert on user impact and sustained burn, not every
individual bad request.

Required runbooks:

- rollback/forward-fix and incompatible-schema prevention;
- identity-provider or key-discovery failure;
- Gambit worker crash/hang/resource exhaustion;
- queue/storage outage and orphan cleanup;
- suspected cross-tenant or data-exposure incident;
- dependency vulnerability and credential rotation;
- result quarantine, correction, and downstream notification;
- backup restore and regional/platform recovery.

## 11. Delivery and repository gates

Use the production template defaults and add MCP-specific evidence:

- `uv lock --check`, frozen installs, lint, formatting, mypy, unit/contract/
  integration/e2e/security tests, build, artifact inspection, and docs links;
- pin the Gambit release and MCP SDK; export hash-pinned runtime dependencies;
- multi-stage image pinned by digest, non-root fixed UID/GID, read-only root
  filesystem where possible, dropped capabilities, no shell/compiler/dev tools,
  health check, and container smoke test;
- CI permissions read-only by default, third-party actions pinned to SHAs,
  dependency review/audit, secret scan, SBOM, provenance/attestation, image scan,
  and deployment from the exact tested commit;
- separate test lanes for stdio protocol integrity, HTTP protocol compatibility,
  OAuth/tenant isolation, Gambit adapter contracts, overload/cancellation,
  malformed/fuzz inputs, and client interoperability;
- progressive deployment with readiness gates, synthetic canary calls, automated
  rollback criteria, and a retained last-known-good artifact.

Do not copy Gambit's large test suite into this repository. Run focused adapter
contracts here and qualify the exact pinned Gambit artifact with its upstream
release evidence. A dependency upgrade is a deliberate change with contract,
financial acceptance, security, performance, and changelog review.

## 12. Milestones and smallest safe slices

### M0 — Decisions and executable contracts

- [ ] Assign product, service, Gambit/core, quant/domain, security, operations,
  data, and release owners.
- [ ] Record immutable template, Gambit, MCP SDK, and protocol baselines.
- [ ] Approve scope/non-goals, deployment/tenancy model, data classification,
  SLOs, retention, and cost envelope.
- [ ] ADRs: separate repository; SDK/protocol matrix; stdio/HTTP transports;
  identity provider and scope model; worker isolation; job/store choice;
  declarative strategy schema; Gambit version policy.
- [ ] Create project brief, threat model, latency budget, tool-contract document,
  and requirement-to-test traceability table.

Exit evidence: named approvals; ADRs accepted; no unresolved decision that would
change the walking-skeleton architecture or security boundary.

### M1 — Repository and protocol walking skeleton

- [ ] Scaffold `gambit-mcp` from the Python API-service archetype.
- [ ] Add frozen dependency/build/container/CI baseline and local `make check`.
- [ ] Implement composition root, settings validation, structured telemetry,
  safe error mapping, `/health`, and graceful shutdown.
- [ ] Implement `about`, `capabilities`, and a synthetic in-memory MCP tool over
  stdio and Streamable HTTP.
- [ ] Add official client integration tests and a second independent-client
  smoke test for the approved protocol versions.

Exit evidence: clean-checkout gates pass; image runs as non-root; both transports
and clients pass; shutdown drains or cancels within the approved bound.

### M2 — Real read-only Gambit slice

- [ ] Define owned validation request/result types and strict size/numeric/time
  admission rules.
- [ ] Implement the `gambit_validate_market_data` adapter using only Gambit's
  supported public API.
- [ ] Add golden domain cases, adapter contract tests pinned to the Gambit
  artifact, malformed/fuzz inputs, timeout/cancellation, and output-bound tests.
- [ ] Add request audit, metrics/traces, payload-redaction tests, and resource
  summaries with maturity labels.

Exit evidence: one real critical journey passes end to end; independent expected
findings reconcile; logs/traces contain no submitted market values.

### M3 — Remote authorization and tenant isolation

- [ ] Integrate approved OAuth authorization server and protected-resource
  metadata; validate tokens and issuer-bound configuration.
- [ ] Enforce scopes and tenant identity at use-case and storage boundaries.
- [ ] Add rate limits/quotas, Host/Origin checks, request-size limits, TLS/ingress
  configuration, deny-default egress, and negative authorization matrix.
- [ ] Conduct threat-model review and credential-compromise/tabletop exercise.

Exit evidence: cross-tenant and confused-deputy tests fail closed; token
revocation/rotation and identity-provider failure runbooks are exercised.

### M4 — Bounded datasets, jobs, and results

- [ ] Implement authorized dataset registration with immutable identity and no
  raw paths/URLs.
- [ ] Implement job state machine, idempotency, leases/fencing, quotas,
  cancellation, deadlines, atomic result publication, and garbage collection.
- [ ] Implement bounded result summaries/resources with stable pagination and
  provenance.
- [ ] Run saturation, worker-crash, duplicate/delayed delivery, storage failure,
  restore, and deletion tests.

Exit evidence: no duplicate publication; cancellation and timeout are bounded;
restore meets approved RPO/RTO; authorization holds for every artifact state.

### M5 — Declarative backtesting

- [ ] Approve a versioned, closed strategy schema and exact allowlisted Gambit
  component mapping. Start with one representative strategy shape.
- [ ] Implement `gambit_submit_backtest` in isolated workers without dynamic
  import or arbitrary callback execution.
- [ ] Reconcile orders, decisions, fills, positions, costs, P&L, risk, bundle
  manifest, and provenance against independent acceptance cases.
- [ ] Publish supported/experimental capability labels and known modeling limits
  in every relevant resource/result.

Exit evidence: quant/domain owner signs the representative corpus; replay is
deterministic; failure/cancellation cannot publish a successful partial result.

### M6 — Production release

- [ ] Complete performance/capacity qualification and cost model on
  production-like infrastructure.
- [ ] Pass vulnerability, artifact, SBOM/provenance, image, and dependency gates.
- [ ] Exercise canary, rollback, restore, incident, key-rotation, and result-
  correction runbooks.
- [ ] Complete privacy/retention review, on-call ownership, dashboards, alerts,
  support policy, changelog, and client setup documentation.
- [ ] Deploy the exact signed/tested artifact progressively and retain evidence.

Exit evidence: release-readiness checklist approved by all named owners; no open
P0 finding; accepted residual risks have owner, rationale, review date, and expiry.

## 13. Acceptance evidence matrix

| Requirement | Verification | Accountable owner | Status |
|---|---|---|---|
| Protocol correctness and compatibility | Golden transcripts plus official and independent client suites for every supported revision/transport | MCP/service owner | Not started |
| No arbitrary code/path/URL access | Schema review, static tests, adversarial dynamic suite and threat-model approval | Security owner | Not started |
| Tenant isolation and least privilege | Auth matrix, cross-tenant negative suite, token/key exercise | Security/identity owner | Not started |
| Gambit semantic fidelity | Owned-port contract suite and independent financial golden/property cases | Gambit + quant/domain owners | Not started |
| Deterministic replay/provenance | Repeat-run identities and deliberate invalidation tests | Quant/reproducibility owner | Not started |
| Bounded resource use | Admission, load, saturation, decompression/malformed input and worker-kill tests | Service/performance owner | Not started |
| Atomic/idempotent jobs and results | Duplicate, reorder, crash, cancel, timeout and storage-failure integration tests | Service/data owner | Not started |
| Privacy-safe telemetry | Captured log/trace/metric redaction suite and access/retention review | Security/operations owner | Not started |
| Reproducible secure delivery | Clean build, frozen lock, SBOM, provenance, signature, image scan and same-commit deployment | Release owner | Not started |
| Recoverable operation | Restore, rollback and incident drills against production-like infrastructure | Operations/data owner | Not started |

## 14. Open decisions

| Question | Deadline | Owner | Required record |
|---|---|---|---|
| Who are the initial clients, tenants, and data owners? | Before M0 exit | Product owner | Project brief |
| Is v1 local-only, remote-only, or both? | Before M0 exit | Product/operations | Transport ADR |
| Which exact MCP revisions and SDK release are supported? | Before M1 implementation | MCP owner | Protocol ADR |
| Which Gambit tag/SHA and capabilities may be exposed? | Before M2 | Gambit + quant owner | Dependency/capability ADR |
| Which IdP, tenant claim, scopes, and service identities are authoritative? | Before M3 | Security/identity | Authorization ADR |
| Which store/queue/worker isolation platform meets data and recovery needs? | Before M4 | Data/operations | Persistence/execution ADR |
| What is the smallest safe declarative strategy schema? | Before M5 | Gambit + quant + security | Strategy-schema ADR |
| Are long-running calls ordinary jobs or an MCP task extension? | Before M4 | MCP/service owner | Job-lifecycle ADR |
| What are approved size, concurrency, latency, retention, RPO/RTO, and cost limits? | Before relevant implementation | Product/operations/data | SLO/latency and data-lifecycle docs |
| What evidence promotes any experimental Gambit feature? | Before exposing that feature | Gambit + quant + security | Capability-specific signoff |

## 15. Immediate next actions

1. Confirm the separate-repository decision and name (`gambit-mcp`).
2. Name the initial client(s) and choose local-only versus authenticated remote v1.
3. Record current GitHub SHAs for the template and approved Gambit baseline.
4. Create the M0 ADRs and project brief from the production template.
5. Scaffold only M1, then keep the first pull request limited to a synthetic
   walking skeleton with reproducible CI/container evidence.

## 16. Accepted review backlog

These are accepted gaps identified in the 2026-09-13 local review of this plan against
Gambit's current feature-status, API-stability, threat-model, reproducibility,
and historical-output-disposition documents. Each item blocks only the affected
capability named in the gating table below. Owners must implement its closure
evidence or approve a dated deviation with compensating controls and residual
risk. Several controls elsewhere in this plan are necessary for these findings,
but do not by themselves close them.

| Gap | Blocking milestone/capability |
|---|---|
| GAP-01 | M2 dataset admission |
| GAP-02 | M5 claimed-capability backtests |
| GAP-03 | M4 dataset use and result export |
| GAP-04 | M5 deterministic replay claims |
| GAP-05 | M4 durable jobs |
| GAP-06 | M3 remote production and M4 durable jobs |
| GAP-07 | M4 durable data |
| GAP-08 | M4 result publication |
| GAP-09 | M5 declarative backtesting |
| GAP-10 | M4 paginated results |
| GAP-11 | M4 durable jobs |
| GAP-12 | M6 multi-tenant scale |
| GAP-13 | M6 rolling deployment |
| GAP-14 | M4 data lifecycle |

### P0 — blocking before the affected production capability

#### GAP-01 — Define the admitted dataset format and parser trust boundary

Dataset registration currently forbids raw paths and URLs but does not say which
bytes may be uploaded, when they become authorized datasets, or which parser
handles them. This matters because Gambit's own threat model retains unresolved
native ZIP RSS, HDF5 preflight, decoder, and ancestor-directory risks.

- Decide the v1 media types, compression policy, maximum compressed and expanded
  sizes, schema-inspection budget, quarantine state, malware/content scan, and
  rejection/deletion behavior.
- Prefer a minimal safe interchange format for v1. Treat CSV/ZIP/HDF5/native
  admission as separate capabilities with separate evidence, not as equivalent
  inputs hidden behind one dataset handle.
- Ensure an unvalidated object cannot be used by a worker and cannot become a
  durable result dependency.

Closure evidence: hostile-file corpus and parser sandbox tests for each admitted
format; upload-to-quarantine-to-admitted state-machine tests; proof that rejected
and abandoned uploads are deleted within policy.

#### GAP-02 — Specify market-data semantics, not only structural validation

Row, byte, numeric, and timestamp validation does not establish that a dataset is
fit for a causal backtest. The plan lacks a canonical contract for timezone and
DST handling, exchange calendars, symbol/contract identity, units and currency,
price adjustment, corporate actions, futures rolls, duplicates, ordering,
missingness, revisions, and observation-versus-publication time.

- Version a dataset semantic profile and bind it to the dataset identity.
- Require explicit assumptions rather than server defaults where ambiguity can
  change orders, P&L, or look-ahead behavior.
- Separate “well formed” from “financially accepted” in tool output and handles.

Closure evidence: quant/data-owner golden cases across DST, session boundaries,
revisions, duplicate/conflicting rows, adjustments, rolls, and late publication;
negative tests showing an unqualified profile cannot enter a claimed-capability
backtest.

#### GAP-03 — Add data entitlement, residency, and derived-output policy

Tenant isolation and confidentiality do not answer whether a principal is
licensed to upload, process, retain, or retrieve a dataset, nor whether backtest
results are redistributable derived data. Region placement, support access, and
subprocessor constraints are also undecided.

- Ingest data owner, provider/license class, permitted purpose, region, expiry,
  and derived-output/export rules only from a trusted administrative authority;
  bind the issuing authority and policy version to immutable enforcement metadata.
- Carry applicable restrictions into jobs, results, downloads, backups, support
  workflows, and deletion.
- Define who can authorize support access and how access is time-bounded/audited.

Closure evidence: policy-enforcement matrix covering upload, run, result read,
export, expiry, deletion, backup, and operator access; legal/data-owner approval.

#### GAP-04 — Define the reproducibility envelope and comparison semantics

“Identical logical inputs” and a canonical identity are underspecified. Gambit's
reproducibility document does not yet pin the full native toolchain or system
libraries, and floating-point results may vary with CPU architecture, BLAS,
threading, locale, timezone data, or dependency wheels.

- Define canonical request/data serialization, NaN and signed-zero policy,
  ordering, timezone database, random seeds, thread counts, numerical backend,
  CPU architecture, and container/base-image identity.
- Distinguish byte-identical replay from financially equivalent replay with
  metric-specific tolerances. Never let tolerance-based equality produce the
  same cryptographic artifact identity for different bytes.
- Retain all inputs needed to evaluate the declared replay level, either as
  immutable retained bytes or as a verified immutable external reference plus
  digest and retrieval contract when custody or licensing forbids retention.

Closure evidence: repeated and cross-host replay matrix; deliberate invalidation
tests for every environment field; independent review of numerical tolerances.

#### GAP-05 — Decide authorization semantics for long-running jobs

Authorization is required on every operation, but the plan does not define what
happens when a token expires, a user is disabled, a tenant or dataset entitlement
changes, or a scope is revoked after enqueue and before execution/publication.

- Decide which decisions are snapshotted at submission and which are rechecked
  at dequeue, publication, result read, export, and cancellation.
- Do not treat possession of a high-entropy handle as authorization.
- Define revocation fan-out to queued/running work and the safe disposition of
  already produced artifacts.

Closure evidence: authorization-transition matrix and race tests spanning every
job state, including revocation during publication and tenant disablement.

#### GAP-06 — Make audit durability and failure behavior explicit

The plan lists audit fields but not the audit record's integrity model,
backpressure behavior, or whether sensitive operations fail closed when the
audit sink is unavailable. Ordinary application logs are not an append-only
security/financial audit trail.

- Define event schema/versioning, trusted timestamp/source, ordering and dedupe,
  tamper evidence, access separation, retention, export, and clock-skew policy.
- Set per-operation fail-open/fail-closed rules and a bounded local spool with
  disk-exhaustion behavior. Prove the audit dependency cannot become an
  uncontrolled denial-of-service path for operations allowed to degrade.
- Keep high-cardinality result/request identities out of metrics labels while
  retaining them in the controlled audit/tracing stores.

Closure evidence: sink-outage, spool-full, duplicate/reorder, tamper-detection,
restore, access-review, and redaction tests.

#### GAP-07 — Add encryption and key-management lifecycle

TLS and secret handling are covered, but encryption at rest, key ownership,
rotation, revocation, backup encryption, and cryptographic erasure are not. The
same gap applies to idempotency mappings, queue payloads, worker scratch space,
and quarantined uploads—not just published results.

Closure evidence: data-flow inventory mapped to keys and encryption controls;
key rotation/revocation and encrypted-restore drills; precise evidence for
primary deletion, per-object key destruction where supported, backup expiry and
legal-hold exceptions; proof that worker scratch and abandoned multipart uploads
are cleaned up.

#### GAP-08 — Connect upstream Gambit corrections to result quarantine

The runbook mentions result correction, but the plan does not define how a new
Gambit correctness/security advisory is matched to affected datasets, jobs,
results, summaries, caches, exports, or downstream decisions. Gambit's current
historical-output policy explicitly requires inventory, strict disposition, and
no silent reconstruction of missing provenance.

- Maintain an impact-queryable lineage index without logging proprietary
  payloads.
- Support `under_review`, `invalidated`, and `superseded` result dispositions;
  ensure cached summaries and resource reads reflect them immediately.
- Define per-disposition access: ordinary summary/export behavior, privileged
  evidence access, audit retention, and whether downstream use is blocked or
  accompanied by a machine-readable warning.
- Define notification, acknowledgement, re-run, withdrawal, and evidence
  retention behavior. Never overwrite the original result.

Closure evidence: exercise a synthetic upstream correction through discovery,
quarantine, blocked reads/qualified warnings, re-run, notification, and audit.

#### GAP-09 — Bound declarative strategies by cost and behavior

An allowlist prevents dynamic imports but does not itself prevent combinatorial
expansion, pathological parameter combinations, excessive lookback/state, or a
nominally built-in component whose behavior changes across a Gambit upgrade.

- Give each schema version a component/version registry, static complexity
  estimator, semantic validation rules, and aggregate cost budget.
- Reject specifications whose expanded work cannot be bounded before enqueue;
  enforce the estimate again in the worker.
- Include registry and estimator versions in provenance and admission decisions.

Closure evidence: adversarial specification corpus, estimate-versus-observed
resource tests, and upgrade tests proving component mappings cannot drift
silently.

### P1 — add before scale or broad client availability

#### GAP-10 — Specify snapshot-consistent pagination and artifact reads

“Stable cursors” needs a concrete snapshot/version binding, expiry policy, sort
tie-breaker, and behavior when a result is quarantined or deleted between pages.
The API must never combine pages from different artifact generations.

Closure evidence: concurrent quarantine/deletion/expiry tests, cursor-tampering
tests, and exact reconstruction without duplicate or skipped rows.

#### GAP-11 — Separate transport disconnect, MCP cancellation, and job cancel

Define whether disconnecting an HTTP/stdio client cancels synchronous work,
whether an accepted durable job survives that disconnect, when cancellation is
best-effort versus guaranteed, and how races with terminal publication resolve.
Cancellation must not be reported as successful merely because the request to
cancel was accepted.

Closure evidence: disconnect and cancellation race matrix at admission, enqueue,
start, checkpoint, publication, and terminal response.

#### GAP-12 — Add fairness, budget reservation, and cost-abuse controls

Per-principal quotas and a bounded queue do not fully address noisy-neighbor
starvation, many-principal tenant abuse, retry storms, or work whose estimated
cost greatly exceeds actual tenant budget.

- Define tenant and principal concurrency, weighted scheduling, maximum queue
  age, idempotent retry accounting, cost reservation/refund, and emergency kill.
- Bound label cardinality and avoid tenant identifiers in globally visible
  metrics or error detail.

Closure evidence: multi-tenant fairness and retry-storm load tests plus billing/
quota reconciliation under crash, cancellation, and duplicate delivery.

#### GAP-13 — Define capability and contract change discovery

The plan versions schemas and publishes capabilities but does not say how clients
detect that limits, feature maturity, annotations, scopes, or component mappings
changed during a rolling deployment.

- Publish a stable contract/capability document digest and effective server
  generation with discovery and every result.
- Define additive versus breaking changes, deprecation windows, mixed-version
  behavior, and whether a submitted job remains bound to its admitted contract.

Closure evidence: N/N-1 rolling-upgrade client tests and golden discovery diffs
that fail on unreviewed contract or maturity changes.

#### GAP-14 — Establish deletion completion and backup semantics

Retention mentions deletion latency and backup scope, but users/operators need a
verifiable state model across primary objects, replicas, indexes, caches, worker
scratch, logs, audit exceptions, and immutable backups. “Deleted” must not mean
only that the public handle disappeared.

Closure evidence: deletion inventory and timed drill covering every copy class;
documented tombstone/restore behavior preventing deleted data from silently
reappearing after disaster recovery.

### P2 — product and usability ideas

#### IDEA-01 — Dry-run estimator for backtest submissions

Offer a read-only validation/estimate mode that returns the normalized strategy
specification, semantic warnings, expected work units, quota impact, and the
contract/capability digest without enqueueing a job. It must use the exact same
admission code as real submission to avoid advisory/execution drift.

#### IDEA-02 — Result comparison as a first-class bounded operation

A tenant-bound comparison tool could explain assumption, version, input,
disposition, and summary-metric differences between two result handles without
placing full result tables in model context. Report observed differences and
provenance facts; do not generate investment recommendations or causal claims.

#### IDEA-03 — Machine-readable limitation and disposition fields

In addition to human-readable maturity/non-advice notices, return stable fields
for capability maturity, modeling limitations, data qualification, result
disposition, and unresolved provenance. This lets clients render prominent
warnings without scraping prose and makes omission testable.
