# Report output design study · 2026-12-30

## Scope and baseline

- The request covered input and export analysis and a new design for diagrams, tables and charts in reports. The [design proposal](../REPORT_OUTPUT_DESIGN.md) and its two synthetic illustrations are the only new project documents for the design. This file records the checks. App code, public samples, original report templates, workflow state, mapping, calculation and export routing are unchanged.
- Local repository `bokoboss/tmc-processor` on `main` at `d5f6e40cdc7d9cfcb72b68ba412a478c60a0b3c5`, also the local `origin/main`. GitHub confirmed [PR #53](https://github.com/bokoboss/tmc-processor/pull/53) and a successful [baseline push run](https://github.com/bokoboss/tmc-processor/actions/runs/52531228969). No new commit, remote change, candidate CI or deployment.
- The existing untracked Issue 42 investigation was left untouched. The isolated study, private examples, build scripts and test logs live under the ignored local directory `outputs/report-design-20261230/`. No source workbook, site diagram, real counts or real site render is included in the project documents.
- Applied the installed engineering workflow v1.4.1 and its pinned model-routing policy. The existing GPT-6 session handled the study and the bounded generation steps with one worker. No model or effort override. The local pre-implementation contract is in `work/contract.md` under the study directory.

## Evidence

The following commands use the project root unless specified. The local study used the existing project environment for the TMC pipeline and the bundled Node runtime for the presentation prototypes. Files below `work/` are local laboratory tools and require the original machine's dependencies, private fixtures and prior qualification outputs.

| Check | Method | Result |
|---|---|---|
| Source and template audit | Inspected workbook sheets, embedded direction diagrams, source statuses, time/class uniqueness, template packages, generated V1 Standard, V2 Standard and V1 Safe workbooks, plus the prior Excel screenshot | Read-only. Detected component and aggregate streams together. Reviewed the separate V1 and V2 movement conventions. |
| Data controls | `.venv/Scripts/python.exe -X utf8 outputs/report-design-20261230/work/study.py` | Public synthetic day 1 matched both Standard workbooks at F30, F31, F32, W40 and AM22. Day 1 and 2 V1 total controls matched 23,959 and 23,590. All three local inputs and two synthetic layouts passed the source, hour, movement, class, Peak and PHF checks. |
| Coverage | Component sums compared with each combined sheet by start time and vehicle class | All four combinations matched at every interval and vehicle class. Combined sheets were excluded only in this local scenario. One full movement sheet and one vehicle class had no recorded values in another input. Their marks remain distinct from measured zero. |
| Presentation | In the study's `work` directory, `node build.mjs --assets` and `node check-ui.mjs` | Rendered 266 combinations and checked 34,200 text elements for overlap and clipping. Rotation cycle, hover, unit/period switching, table copy, three file downloads, two-page printing, desktop and mobile checks passed. No external request. |
| PDF | `pdfinfo` and `pdftoppm -scale-to 1330 -png` | Ten A4 pages, two per example. Inspected rendered pages including the long labels, five-digit values, three-arm layout, segment and return movements. Corrected label clearance, arrow tips and gridlines. |
| Excel | `node book.mjs`, then project Python `verify_book.py` and hidden read-only `excel_readonly.py` in the study's work directory | Five sheets, 1,733 formulas, 10 range-linked charts. No formula errors. Added missing chart caches to the generated package and verified only chart XML changed. Excel 16.0 rebuilt the workbook and verified all five totals, plotted series and representative displayed cells without saving. An isolated change to one source count updated both quantity and PCU in the authoring engine. |
| Packaging | Project Python `package.py` in the study's work directory | XML parsing, PNG dimensions, CSV rows, internal links and ZIP integrity passed. The local ZIP has 40 PNG, 40 SVG, 25 CSV, one offline viewer, one workbook, one PDF and one guide. No raw workbook or extracted source image is packaged. |
| Regression baseline | `.venv/Scripts/python.exe -m pytest -q --basetemp=outputs/report-design-20261230/work/test-tmp` | 671 passed in 616.18 seconds. This is the unchanged application suite. The prototype has separate checks above. |
| Repository hygiene | `.venv/Scripts/python.exe -m compileall -q app.py src`, `git diff --check`, `git status --short --branch --untracked-files=all` | Compilation and whitespace checks passed. Only the design, this evidence file and two synthetic PNG examples were added outside ignored output. |

## Limits

The study proposes an optional report path. It does not install a runtime exporter. The offline viewer holds five fixed examples. It cannot ingest new uploads. The real layouts are interpretations of embedded diagrams. The operator has not approved the draft mappings, default PCE factors or suggested peak periods. The three-arm and two-direction examples are synthetic. Workbook edits update the linked charts without rerunning peak selection or regenerating external figures. A physical paper proof, insertion in a particular Word template, production V2 directional mapping, Batch integration and deployment were outside the study.
