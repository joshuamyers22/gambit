# Releasing Gambit Markets

Releases are built by GitHub Actions and published through PyPI Trusted
Publishing. Do not upload artifacts built on a workstation.

## One-time repository configuration

1. Create GitHub environments named `testpypi`, `pypi`, and `github-pages`.
2. Require a maintainer approval for the `pypi` environment.
3. On PyPI, create a pending trusted publisher with:
   - PyPI project: `gambit-markets`
   - GitHub owner: `joshuamyers22`
   - Repository: `gambit`
   - Workflow: `release.yml`
   - Environment: `pypi`
4. Repeat on TestPyPI with environment `testpypi`.
5. Configure GitHub Pages to deploy through GitHub Actions, then set the
   repository variable `ENABLE_PAGES` to `true`.
6. Protect `main`; require CI and documentation checks before merge.

TestPyPI and PyPI are separate services and require separate accounts and
trusted-publisher records.

## Prepare a release

1. Pull `main` and require a clean working tree.
2. Set the same PEP 440 version in `pyproject.toml` and `version.txt`.
3. Move entries from `Unreleased` into a dated changelog section.
4. Run:

   ```bash
   make sync
   make check
   make audit
   uv run --frozen --all-extras python tools/verify_release_installations.py dist
   ```

5. Push the release commit and wait for every required GitHub check.
6. Run `Release distributions` manually with `publish_testpypi` disabled. The
   workflow builds the complete nine-wheel platform/Python matrix, inspects the
   archives, and tests core, optional-extra, native, CLI, and sdist installs.
7. Re-run it with `publish_testpypi` enabled only after the validation run is
   green. This explicit opt-in is the only manual path that publishes.
8. In clean Linux and macOS environments, install the appropriate TestPyPI
   wheel without falling back to the source distribution and run an import/CLI
   smoke test.

## Publish

Create a signed tag named `vX.Y.Z`, then create and publish a GitHub release from
that exact tag. Publishing the GitHub release triggers production PyPI. The
workflow rebuilds all artifacts from the tagged source, repairs native library
dependencies, verifies metadata, and publishes with short-lived OIDC credentials.

The release workflow calls the complete CI workflow from the same commit using
[GitHub's local reusable-workflow reference](https://docs.github.com/en/actions/how-tos/reuse-automations/reuse-workflows).
Artifact verification depends on that quality result as well as the wheel/sdist
builds. Failed tests, dependency audits, native sanitizers, notebook execution,
or documentation checks therefore prevent both TestPyPI and PyPI publishing.
Reference CI dependencies come from `uv.lock`; isolated build dependencies,
native system libraries, and fresh consumer installation probes still resolve
separately. Fully pinned native build provenance remains a follow-up.

PyPI files are immutable. If a release is wrong, increment the version and
publish a corrective release; never attempt to replace an uploaded file.

Independent option pricing/Greek/IV numerical engineering evidence is retained
in `documentation/performance/options_batch_2026-12-31.md`. Options remain
experimental: settlement/lifecycle policy, independent financial review and
supported-platform/release qualification remain open. Do not expand the release
scope to include those features without the required reviewed validation and
approvals; local numerical tests alone do not authorize promotion.

## Post-release verification

1. Confirm the PyPI page shows the sdist and all expected CPython/platform wheels.
2. Confirm the files show Trusted Publishing and attestations.
3. Install from PyPI in clean Linux and macOS environments.
4. Verify `gambit.__version__`, native imports, and `gambit-factor-cache --help`.
5. Confirm the hosted documentation reports the released version.
6. Reset `CHANGELOG.md` to an empty `Unreleased` section for the next cycle.
