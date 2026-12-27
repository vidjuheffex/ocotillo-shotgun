# Testing and releases

Use [uv](https://docs.astral.sh/uv/) with Python 3.12–3.15. Run these
commands from the repository root.

## Check a change

| Command | What it checks |
| --- | --- |
| `make test` | Scheme queries, offline SDK calls and the query compiler example |
| `make test-demo` | Scheme and Python demo checks and offscreen Qt smoke tests in normal and development mode |
| `make docs` | Generate Scribble API reference and run strict MkDocs build in `web/dist` |
| `make dist` | Source distribution and wheel in `dist` |
| `make check-wheel` | Rebuild and run the library checks outside the checkout in a fresh environment |

The tests intercept SDK requests and need no live account. The demo has
its own lockfile. A wheel installation includes the Scheme library and
Python client bridge. The demo and Qt stay in the checkout.

Run `make docs-serve` for live preview. After editing Scheme source, run
`make reference` to regenerate the [API reference](api-reference.md).
Put `;;>` comments immediately above definitions. The reference uses the
same Ocotillo version as the project. Run `uv lock --upgrade-package ocotillo-scheme`
to upgrade both, then run `make docs` to verify the manual.

The CI workflow checks Python 3.12, 3.13, 3.14 and 3.15. On `main`, it publishes
the manual to Pages after the tests, wheel check and strict build pass.

## Configure publishing

Set the Git remote `origin` to the repository, select GitHub Actions as the
Pages source and create a GitHub environment named `pypi`.
Before pushing the first tag, register a pending trusted publisher in
[PyPI publishing settings](https://pypi.org/manage/account/publishing/).

| Field | Value |
| --- | --- |
| Project | `ocotillo-shotgun` |
| Owner | `vidjuheffex` |
| Repository | `ocotillo-shotgun` |
| Workflow | `release.yml` |
| Environment | `pypi` |

## Preview a release

Keep the release notes under **Unreleased** in the
[changelog](https://github.com/vidjuheffex/ocotillo-shotgun/blob/main/CHANGELOG.md).
The initial release uses the version already declared in `pyproject.toml`.
Preview it without modifying the changelog, commits or tags.

```sh
make release-initial ARGS=--dry-run
```

Use `make release-patch ARGS=--dry-run` for a subsequent patch preview.
The script accepts a dirty working tree for previews.

## Publish a release

From a clean, up-to-date `main` with passing checks, run `make release-initial`
once. For later releases choose `make release-patch`, `make release-minor`
or `make release-major`. A version bump refreshes both lockfiles so the
demo keeps pointing at the local package. The demo has no PyPI release.

The script dates the notes, commits the release, creates a `vX.Y.Z` tag
and pushes the branch and tag together. `ARGS=--no-push` makes the commit
and tag locally and skips the push.

The tag workflow verifies the version against the changelog, runs the
checks, creates a GitHub Release with the wheel and source distribution,
then publishes those same files to PyPI using trusted publishing.
