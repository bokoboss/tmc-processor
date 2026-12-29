# CI warning investigation

## Baseline and acceptance

[CI 158](https://github.com/bokoboss/tmc-processor/actions/runs/52501556633)
tested [main after PR 51](https://github.com/bokoboss/tmc-processor/commit/40a224cf3c45df9459f3248fb39666ee526b9c42).
All three jobs passed 666 tests. The counts below come from the pytest summaries.

| Job | openpyxl DrawingML | pandas fill value | PHF division | Total |
| --- | ---: | ---: | ---: | ---: |
| Windows Python 3.10 | 41 | 0 | 1 | 42 |
| Windows Python 3.12 | 42 | 3 | 1 | 46 |
| Linux Python 3.12 | 42 | 3 | 1 | 46 |

Each job also reported a Node 20 runner annotation and two Node DEP0040
messages during Python setup and cache handling. The application itself
does not import Node modules.

Acceptance requires all three CI jobs, preserved Mapping defaults and legacy
code fallback, equivalent PHF for valid and invalid counts, visible QC,
and intact native OOXML shapes, charts, formulas and cached values. No
change to the Peak selection rules, workbook templates or production export
routing is in scope.

## Changes and limits

- `src/tmc_processor/mapping.py` converts Excel text fields to nullable
  strings before filling blanks and merging legacy codes. It closes its
  pandas workbook on success and error while keeping an uploaded buffer
  usable by its owner. Regression cases are in `test_mapping_preset.py`
  and `test_phase_c_v2_artifacts.py`.
- `src/tmc_processor/peaks.py` handles the undefined infinite ratio before
  division. The original invalid source, QC issue and NaN PHF remain
  observable for automatic and confirmed periods. The zero-volume and
  finite formulas stay the same. See `test_source_integrity.py`.
- `src/tmc_processor/template_integrity.py` reads headers without loading
  drawing objects, closes the reader, and reports malformed cells even when
  the reader encounters them lazily. See `test_template_integrity.py`.
- The Batch, setup, V1/V2 rounding and V2 dry-run tests use read-only access
  for workbook values. The tests check the ZIP parts for authored drawing
  content, chart presence and absence of raster replacements.
- `tests/template_workbooks.py` limits an existing openpyxl warning exception
  to the exact message and module in test-only layout inspection, where
  merges, formatting and print settings require the full reader. These
  objects are never saved. The OOXML export and proof-of-concept tests
  compare the actual packages. Four tests of the legacy openpyxl writer
  explicitly expect the shape-loss warning when checking effective Peak,
  metadata, PCE and setup. This writer cannot preserve all authored shapes.
  Its runtime warning remains visible. No application-wide warning filter
  was added.
- `.github/workflows/ci.yml` pins the Node 24 revisions of
  [checkout](https://github.com/actions/checkout/releases/tag/v7.0.1)
  and [setup-python](https://github.com/actions/setup-python/releases/tag/v7.1.0).
  `pyproject.toml` directs default pytest discovery to `tests/` because
  ignored local qualification snapshots can contain duplicate modules.
  All tracked tests are under that directory.

## Verification

| Check | Local result on Windows Python 3.12 |
| --- | --- |
| Reproduce with pandas 3.1.2 and affected warnings treated as errors | Five original cases failed before the fix. A more stringent run also exposed unclosed Excel readers. |
| `python -m pytest -q -W error` on affected Mapping, source QC, template integrity, legacy metadata, native export, dry-run and rounding cases | 30 passed with pandas 3.1.2, openpyxl 3.1.5 and pytest 9.2.0. |
| Local protected workbook check against the preceding qualification | Three of three matched reference PCU and the five final Summary cells. Input and template hashes were unchanged. Reports remained in memory. |
| `python -m pytest --collect-only -q` | 670 current tests, including four new cases. |
| `python -m compileall -q app.py src` and `git diff --check` | Passed. |

The PR records the full local and GitHub Actions results for its commit.
The full command is `python -m pytest`. The Linux job also exercises
Streamlit startup, reruns and the synthetic Single and Batch chart exports.
This qualification covers workbook packages and application outputs.
Interactive desktop Excel and a live production deployment are outside scope.
