# Single and Batch workflow improvements

## Scope and baseline

The 29 December 2026 request covers the local GUI review of Peak periods,
Mapping readiness, the Batch queue and the surrounding steps from Data to
Export. The approved change to Peak concerns operator selection, restoration
and readiness. The calculation, QC rules, movement definitions, PCU rounding,
template layouts and export engines retain their existing behavior.

| Item | Local verification |
| --- | --- |
| Repository | [bokoboss/tmc-processor](https://github.com/bokoboss/tmc-processor), package 1.2.0 |
| Fetched main and worktree base | [e556107](https://github.com/bokoboss/tmc-processor/commit/e556107f979a9c70ba620712f0525c281866dc1f) after PR #49 |
| Earlier review | `3a97cd164abe0803ab9c580f6d91d023bf621619` has the same Git tree as the base, `d1628e5907a2e9a4e75e2922e7e500aa368bc5e0` |
| Branch | `codex/operator-workflow-ux` targeting `main` |
| Environment | Windows, Python 3.12.10, Streamlit 1.64.0, Chrome, Bangkok time |

The installed engineering workflow is v1.4.1 at
`3547ae260feacf8fc9a102b2abfdb13881e36dab`. The inherited GPT-6 Codex
session kept its configured effort for the cross-stage state, Streamlit and
workbook changes. One same-model worker isolated the initial failing tests.
Integration and verification stayed with the main session. No model escalation
was needed.

## Acceptance criteria and changes

- **Peak** — Offer available fixed hours inside the operator's respective AM
  and PM windows. Check the decision again when confirming or restoring it.
  Preserve an explicit choice across Review and Export. A draft cannot
  overwrite a confirmed report. An incompatible saved pair requires fresh
  analysis and confirmation. No time is silently rounded or moved.
- **Mapping** — Count completed required sheets separately from included
  rows. Derive readiness from detected sheets and the existing validation
  functions through `WorkflowState`. Block incomplete analysis. Put import
  controls first and link to the first missing Basic row.
- **Batch** — Keep the table, selected filename, graph and confirmation
  together as the pending queue shrinks. Permit revisiting all files,
  exclusion with a reason and restoration. Keep failures visible without
  Peak controls. Invalidate stale reviews and limit bulk acceptance to
  eligible suggestions. A finished queue leads to Export.
- **Usability** — Distinguish Excel input from saved sessions, label optional
  header fields, show QC before confirmation, use Thai labels, keep actions
  next to their results and make downloads prominent. On a narrow screen,
  provide one stage picker and visible labels for each Mapping control.
- **Regression** — Exercise both modes, both movement schemes, real workbooks
  and the existing export paths. Preserve private inputs and sample templates.

## Local verification of the UX commit

All commands below ran from the repository root with the project virtual
environment. Log and screenshot names are relative to the ignored local
directory `outputs/ux-check/`. The automated test suite lives under `tests/`.

| Check | Result | Local evidence |
| --- | --- | --- |
| Initial reproduction on the unmodified tree | 7 expected failures in the initial operator tests | `tests/test_operator_workflow_ux.py` now covers 23 cases |
| Full tracked suite plus new tests | 659 passed, 0 skipped, 43 warnings in 145.36 s | `suite-evidence.json`, `final-1.xml` through `final-6.xml` |
| Final UI, state, import, Peak and export checks after the download CSS adjustment | 202 passed, 3 warnings | `ui-release.log` |
| Manual selections through Streamlit AppTest, V1 and V2, Single and Batch | 4 passed, also included above | `v12-ux.log` |
| Browser review | Both modes produced downloadable results. Checked desktop and narrow layouts | `index.html` includes 14 embedded screen captures |
| Protected workbook parity | 3 passed, original inputs and templates unchanged | `corrected_real_workbook_evidence.json` |
| Public demo qualification | 6 Single reports and 3 Batch packages passed | `demo_results.json` |
| Compilation and whitespace | Passed | `python -m compileall -q app.py src`, `git diff --check` |

### Commands

The normal command for a fresh checkout is `python -X utf8 -m pytest tests -q`.
The final local run uses the same pytest collection, split into six disjoint
groups with separate temporary directories. The local harness checks the
collected IDs, process exit codes, JUnit case counts and hashes of the
application, source modules, tests, configuration and guide before and after.
All 659 JUnit case names were independently checked for uniqueness, errors,
failures and skips. The 202 focused tests are a subset of the full suite.

```powershell
python -X utf8 outputs/ux-check/verify_suite.py
python -X utf8 -m pytest tests/test_operator_workflow_ux.py tests/test_setup_persistence.py tests/test_ux8_p1_ui_hierarchy.py tests/test_ux8_p2_workflow_guidance.py tests/test_excel_import_reuse.py tests/test_upload_persistence.py tests/test_fixed_hour_peak_contract.py tests/test_workflow_contract_adapter.py tests/test_explicit_peak_review.py tests/test_effective_peak_export.py tests/test_ux7_p0_ui_cleanup.py tests/test_web_session_safety.py tests/test_app_runtime.py tests/test_application_architecture.py -q --tb=short --show-capture=no --basetemp=outputs/ux-check/ui-release-tmp
python -X utf8 -m pytest tests/test_operator_workflow_ux.py -q -k 'v2 or v1'
python -X utf8 -m compileall -q app.py src
git diff --check
git ls-files samples/raw
```

Local-only checks use the existing release qualification data, protected
workbooks and prior review harness. The two data checks are adapted from the
local release qualification to exercise the current source directly.

```powershell
python -X utf8 outputs/ux-check/qualify_real.py
python -X utf8 outputs/ux-check/verify_exports.py
python -m streamlit run outputs/ux-audit-20261228/demo_review.py --server.headless true --server.address 127.0.0.1 --server.port 8573 --browser.gatherUsageStats false --server.fileWatcherType none
```

### Reproduction and recovery

- Unrestricted pytest discovery also collected old release snapshots under
  `outputs/`, causing 82 duplicate-module collection errors. Explicitly
  selecting `tests/` covers every tracked test module and leaves snapshots
  intact.
- An early run had 14 failures. Two preference fixtures used an afternoon
  period as AM. They now choose between two real morning hours, with explicit
  rejection tests for incompatible periods. Twelve source-integrity tests
  identified that direct export callers may pass search windows separately.
  Restricting the saved-window check to restoration preserved the existing
  serializer contract. The 97-test recovery run passed.
- Chrome showed an old filename despite the correct Python queue selection.
  Making the available options part of the selector identity fixed the
  discrepancy. The regression covers the identity change and the label beside
  the button. A second browser issue exposed local-clock values on a newly
  mounted Analyze screen. Tests now check the values sent to the browser as
  well as the server-side setup. Both problems were reproduced before repair.
- An intermediate full run passed 655 tests. Four additional tests cover V2
  report generation and switching stages on narrow layouts in both modes.
  In a subsequent run, two CSS lines were inserted while pytest was running.
  An inspection test read the preceding function from disk using the old
  line offsets. The log shows 658 passes and that one failure in `recheck.log`.
  The same test passed in a fresh process. The focused run and the complete
  run on the unchanged files retain the original inspection assertion.

## CI compatibility fix

[CI run 154](https://github.com/bokoboss/tmc-processor/actions/runs/52473442275)
on `7d3ba83` reported the same 62 failing cases on both Windows runners and
Linux. The first failure reproduced in isolation with pytest 9.2.0. When
reverting a patch to a delegated attribute, pytest removed the temporary
binding from the imported `app` module. The corresponding function in
`app_shell` still pointed at a test double, so subsequent UI tests saw an
empty page. The original test passed with pytest 9.1.1.

The import facade now saves the original shell value across nested
assignments and restores it on deletion. The Streamlit `__main__` entrypoint
remains unchanged. A new regression covers direct deletion and subsequent
dynamic lookup. It failed before the fix and passed afterwards. The original
assertions, CI matrix and dependency ranges remain in place.

The following command passed all 24 tests with both the project environment
and a local pytest 9.2.0 / Streamlit 1.69.0 environment.

```powershell
python -X utf8 -m pytest tests/test_app_runtime.py tests/test_application_architecture.py -q
```

Replaying the failed cases then exposed a separate issue on Streamlit 1.69.0.
After a switch from the compact picker to a desktop tab, the picker could
replay an older selection during the rerun. Both Single and Batch returned
to Analyze instead of showing Mapping. The picker now follows the active
stage and only requests navigation through its change callback. The test
checks the displayed selection, active stage, absence of Analyze controls
in Mapping and preservation of the edited search window when returning.

On Windows with Python 3.12.10, the 62 failed cases plus the new deletion
regression passed together on both local dependency overlays. Each used
pytest 9.2.0 and pluggy 1.7.0. Streamlit 1.65.0 passed 63/63 in 94.79 s,
and Streamlit 1.69.0 passed 63/63 in 96.05 s. The overlays are isolated
from the project's installed environment. The full suite now has 660 cases.

## Browser and engineering observations

Chrome at 1366 × 768 showed a 1/4 Mapping as incomplete. The first-gap link
landed on the second sheet on a 390-pixel-wide viewport. Completing all four
rows enabled Analyze. A 09:00–10:00 AM override survived the trip to Export
and back. After confirmation the next button appeared at about 619 px down
the viewport. The Excel and package buttons appeared at about 206 px after
generation. Batch advanced from day one to day two, kept its separate
recommendation, confirmed the one remaining eligible file and exposed its
ZIP button at about 265 px. Primary downloads were green and secondary
downloads white. These positions describe the observed session only.

Streamlit AppTest generated report bytes with the optional Excel COM probe
disabled. For V1 and V2, it reopened Single outputs and both reports in each
Batch archive. The first report used 09:00–10:00 and 17:00–18:00. The second
used 10:00–11:00 and 16:00–17:00. Checks cover `Setup`, `Peak_PHF`,
`Export_Metadata`, the V1 Summary label and the V2 movement scheme.
Separate public demo tests cover V1 Standard, V1 Safe PNG and V2 native
Standard, including chart or image presence and summary totals.

The three protected local workbooks were checked in memory with the existing
reference mapping procedure. Precise reported PCU matched the Issue #42
reference. The five native Summary cells F30, F31, F32, W40 and AM22 matched
the expected rounded results. Input and template hashes were equal before
and after. Only `.gitkeep` is tracked under `samples/raw/`.

## Changed files

- `app.py` and `tests/test_app_runtime.py` cover the import facade's restore
  behavior identified by CI.
- Under `src/tmc_processor/`, `application/state.py`, `session.py` and `time_utils.py`
  handle Batch disposition cleanup, session compatibility and window checks.
- Under `src/tmc_processor/ui/`, `app_shell.py`, `workflow_context.py`,
  `components/peak.py`, `components/qc.py`, `components/status.py`,
  `workflows/single.py` and `workflows/batch.py` implement the GUI and readiness.
- Under `tests/`, `test_operator_workflow_ux.py` adds operator regressions.
  `test_effective_peak_export.py`, `test_excel_import_reuse.py`,
  `test_setup_persistence.py` and `test_workflow_contract_adapter.py` align
  relevant fixtures and assertions with the real controls.
- `USER_GUIDE.md` and `docs/development/EVIDENCE_OPERATOR_UX.md` document the results.

## Limits and handoff

These are local checks. Chrome used the application's stored-upload adapter
with public demo inputs. The native file chooser and browser save dialog
were outside the run. File upload and report contents were checked separately
through Streamlit and Python. A narrow Chrome viewport simulates the layout
on a phone. The local review excludes physical device trials, participant
studies and native desktop Excel rendering. The pull request's Checks tab
records the separate Windows and Linux CI results for each revision.
Release and deployment are outside the scope of this change.
The suite emits existing openpyxl DrawingML warnings and one numerical
warning in the deliberate infinite-count fixture.
