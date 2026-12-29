# Thai chart rendering in Single and Batch

## Scope and baseline

The starting point was [main after PR #50](https://github.com/bokoboss/tmc-processor/commit/ab1ef76c7e13b37e699d120f08b818a9f0e53b23).
The [Linux job in CI #156](https://github.com/bokoboss/tmc-processor/actions/runs/52489421021/job/162383521025)
passed 660 tests with 8,653 warnings in total. Matplotlib reported missing
Thai glyphs in DejaVu Sans during both layout and PNG export. On the original
code, restricting the local font list to DejaVu reproduced 126 warnings in a
small render test. Two checks for the packaged fonts and the render test failed.

Acceptance requires readable Thai labels in both modes, no missing Thai
glyph warnings, packaged fonts, stable report values and intact native
templates. This change is limited to PNG presentation, packaging and tests.
The existing Streamlit review chart uses Altair in the browser. Native Excel
charts still use the workbook templates.

## Changes

- `src/tmc_processor/_report_png.py`, `charts.py` and `diagram.py` apply
  the regular and bold font files to each figure before measuring text.
  No system font installation, download at runtime or global font setting is
  required. Peak captions have their own row. The V1 diagram leaves room
  for the road names, arrows and approach tables.
- `src/tmc_processor/fonts/` contains the unmodified
  [Sarabun Regular and Bold files](https://github.com/google/fonts/tree/main/ofl/sarabun)
  and the accompanying [SIL Open Font License 1.1](../../src/tmc_processor/fonts/OFL.txt).
  The upstream Git blob IDs are `161c9ac9a14e26dba0b9be14496fae451e5c2e24`
  and `7e5d768073a16576b75830c3c0c0011090b50a88`, respectively.
- `pyproject.toml` includes the fonts and license in wheels and makes missing
  Thai glyph warnings fail pytest. `scripts/build_windows_release.py` checks
  both font binaries by SHA-256. A glyph outline in the regular face resembles
  a network path in a byte search. Any changed font fails the build.
- `tests/test_report_fonts.py`, `tests/test_operator_workflow_ux.py` and
  `tests/test_windows_release_bundle.py` cover the actual renderer, text
  bounds, Single output, each Batch ZIP folder and the Windows bundle.
  `.github/workflows/ci.yml` retains 12 synthetic demo PNGs from the Linux
  operator tests for seven days. Only the dedicated preview directory is
  uploaded. No workbooks, sessions, raw surveys or general output folders
  are included.

## Verification

Local environment was Windows with Python 3.12.10 and Matplotlib 3.11.2.
The operator tests used Streamlit 1.69.0 and pytest 9.2.0.

| Check | Observed result |
| --- | --- |
| `python -m pytest tests/test_report_fonts.py -q` with only DejaVu in the system font list | All four passed. The renderer drew Thai with the bundled files. |
| Font, Windows bundle and four V1/V2 Single/Batch export tests below | 40 passed. The two report charts decoded for each Single run and for each of the two Batch inputs per scheme. |
| `python -m pip wheel --no-deps .` and wheel ZIP inspection | Both TrueType files and the license were present. |
| Synthetic exports with `-W error:Glyph` | Six workbooks and three Batch ZIPs passed. For each demo day the two V1 charts and diagram in Single Safe PNG matched the corresponding Batch images and embedded Batch workbook images byte for byte. |
| Local protected workbook regression | All three retained their reference PCU and five final Summary values. Source and template hashes were unchanged. |
| `python -m compileall -q app.py src` and `git diff --check` | Passed. |

Run the focused check from the repository root. To retain only the synthetic
PNG previews locally, set `TMC_CHART_PREVIEW_DIR` to a fresh output directory.

```sh
python -m pytest -q tests/test_report_fonts.py tests/test_windows_release_bundle.py \
  tests/test_operator_workflow_ux.py::test_single_download_uses_confirmed_values_until_explicit_reconfirmation \
  tests/test_operator_workflow_ux.py::test_batch_zip_contains_two_distinct_reviewed_reports
```

The full suite command is `python -m pytest tests`. The PR records final
Windows and Linux results against its exact commit. For visual review, open
the Linux job's `linux-demo-charts` artifact and compare the titles, hourly
axis, vehicle labels and Peak values. Local output and private workbook
checks stay in the ignored `outputs/thai-font-check/` directory.

These checks cover generated images and exported files. Native Excel font
substitution on client devices, unusually long free-text labels and a live
production deployment of this branch are outside the verification scope.
