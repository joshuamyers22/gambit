# SP-08 verification plan — 2026-12-31

Task authority: owner requested completion of SP-08 and explicitly deferred CI
stabilization. Native/data implementation is assigned to the implementing agent;
independent security/release review remains separate. Preserve existing dirty
stabilization files and native crash/dependency/ZIP-resource findings.

Baseline: production-io-admission at 3ac11aecbb3d155e352af63fd44a526328b910aa.
Freeze the original native reader and compile original/candidates with the same
Python/NumPy, compiler, libzip, C++11 and release -O3 flags. No dependencies,
fast-math, numeric algorithms, input limits or output ownership changes.

Workload: owned repository examples/notebooks/data/spx_options.csv.gz, inflated
once outside timers to CSV and deterministic deflated ZIP. Parse all ten columns
(S19,S32,f8,f8,f8,f8,i8,f8,f8,f8); separately measure sparse columns [1,5,6],
one column, the first 32 rows and a long unselected-tail fixture. Inputs remain
under 64 MiB and output under 64 MiB. This qualifies this bundled workload only.
Use separate diagnostics for allocation counts and phase attribution; instrumented
numbers do not establish speedups. Compare reusable scratch, known line bounds
and schema-resolved conversion independently before retaining a combination.

Adoption: at least 10% lower median complete read_file wall time on full CSV,
no more than 5% median slowdown on full ZIP or sparse/one-column controls;
small setup controls no more than 0.2 ms absolute median regression, peak RSS
no more than 5% or 4 MiB increase (whichever is larger). Ten alternating
fresh-process pairs per primary/control case. Hash every array dtype/shape/byte
payload for exact baseline/candidate parity; separately verify an independent
oracle for numerical, string, selection and budget boundaries. Complete timer
covers native reading/decompression/parse/growth plus NumPy materialization;
fixture creation, imports and hashing stay outside. Report wall, CPU and process
high-water RSS, warm filesystem cache, no tail/capacity/production claims.

Bounds: each worker 30 s / 512 MiB sampled process RSS; each main campaign
300 s; builds/focused tests 120 s each (full gate up to 10 minutes). One primary
campaign plus one justified confirmation for a failed/noisy criterion. Stop
when criteria pass or evidence rejects the implementation; no unbounded tuning.

Correctness: all supported dtypes, integer extrema/overflow, float legacy prefix,
NaN/exponent/decimal/thousands behavior, fixed-byte padding/truncation, sparse
selection, >16 fields, LF/CRLF/EOF/read-buffer boundaries, embedded NUL legacy
behavior, errors/retry, input/output/schema/row limits, C++ and NumPy allocation
failure cleanup. Run existing hardening, sanitizer seeds and bounded CSV/ZIP
coverage-guided fuzzing, native warnings and full local quality/artifact checks.
Use available Python 3.10–3.12 environments for focused parser checks. Hosted CI
stabilization is deferred; retain source identities and honest verification scope.
