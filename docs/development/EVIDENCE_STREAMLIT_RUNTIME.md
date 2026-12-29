# Streamlit runtime diagnostics

## Baseline and scope

[Main after PR 52](https://github.com/bokoboss/tmc-processor/commit/9a0e89bce0605330fcf6b3a2f67e0314498716a6)
passed 670 tests per job in [CI 160](https://github.com/bokoboss/tmc-processor/actions/runs/52515428027).
The Linux entrypoint step logged one missing ScriptRunContext message outside
pytest. The Community Cloud install log reported two recognized dependency files
and selected uv with `requirements.txt`.

Acceptance requires a fresh Linux process exercising the app without Excel COM,
visible failure diagnostics, the existing uv and pip install checks and the
full suite on Linux 3.12 and Windows 3.10 / 3.12.

## Findings and changes

- `AppTest.from_string("pass")` reproduced the MainThread log before the first
  `run()` on Streamlit 1.64.0. The constructor writes Streamlit's testing key to
  session state before a script context exists. The application has not run at
  that point. The Linux workflow in `.github/workflows/ci.yml` now executes the
  [AppTest](https://docs.streamlit.io/develop/api-reference/app-testing/st.testing.v1.apptest)
  regression with pytest in a fresh process. Pytest captures the constructor
  diagnostic and includes it on failure. No logger or warning filter changed.
- `tests/test_app_runtime.py` checks three independent app instances with three
  executions each. Each execution checks exceptions, uploader rendering and
  module classes. Linux also checks the real probe returns `NOT_WINDOWS`.
  Windows retains the stub to avoid opening Excel during tests.
- `README.md` documents the [Community Cloud file order](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/app-dependencies).
  The root `requirements.txt` installs the local project with `-e .`.
  Removing that file would switch Cloud to the Poetry path for `pyproject.toml`.
  The latter defines the setuptools package and its dependencies. The test
  checks for a higher-priority manifest or a second dependency list in the
  wrapper. The Cloud notice can still appear. Check which file was selected.

## Verification

| Windows Python 3.12 check | Result |
| --- | --- |
| `python -m pytest tests/test_app_runtime.py -q -W error` | 13 passed |
| Isolated workflow selection with `python -m pytest -v` | Both tests passed |
| Temporary failing app passed to the rerun test | pytest exited 1 and reported the intentional app exception and captured constructor log |
| Temporary manifest checks | Detected each of uv.lock, Pipfile and environment.yml, a duplicate dependency and a missing wrapper |
| `python scripts/smoke_streamlit.py` | Health endpoint returned OK |
| `python -m compileall -q app.py src tests/test_app_runtime.py` and `git diff --check` | Passed |
| `python -m pytest --collect-only -q` | 671 tests collected |

The PR records the full suite and CI results for its commit. This evidence
file completes the four-file change. Application code, package metadata,
install manifests and the live deployment are unchanged. Production Cloud
installation is outside the PR check.
