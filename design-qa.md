# TMC Studio design QA

**Result** — passed for the reviewed desktop and narrow browser views of the Windows and HTTPS review packages, 31 December 2026. Package identity and separate field checks are in the [engineering record](docs/development/EVIDENCE_TMC_STUDIO.md).

## RC4 · A4 white margin

[Report preview with synthetic data](docs/figures/tmc-studio-a4.png) · [Verification](docs/development/EVIDENCE_TMC_STUDIO.md#rc4--a4-white-margin)

The A4 report now has the same white upper edge as each standalone image. The only changed area in the 3564 × 2520 exports is the first 20 pixel rows. The project title, direction tables, PCU figures and charts retain their original positions. The single-page PDF and the embedded Excel image match the PNG. Both browser runs covered the 21 views from RC3. Local captures and logs under `outputs/` are excluded from the public repository.

## RC3 · Export controls

The [Single export panel](outputs/tmc-run/rc3/local-single-excel.png) identifies the A4 image and 15-minute data in the Excel download. The [Batch panel](outputs/tmc-run/rc3/local-batch-excel.png) names `Traffic_Database.xlsx` and explains which surveys it combines. The existing template controls remain optional. The default ZIP adds no legacy workbook.

The export actions fit at 1280 × 720 on Windows and [HTTPS](outputs/tmc-run/rc3/https-batch-excel.png). Each run covered 21 views, including a 390 × 844 narrow view, with no horizontal page overflow, browser errors or external requests. The direct Excel download matched the workbook inside the Single ZIP.

## RC2 · Frontage by arm and standalone figures

At 1280 × 720 the [road dialog](outputs/tmc-run/rc2/local-partial-controls.png) shows the four arm checkboxes, E–W and N–S shortcuts, preview and apply action together. The [mapping screen](outputs/tmc-run/rc2-examples/local-ew-saved.png) shows 18 assignments. NS and SN span both through columns. Only E and W have separate M and F buttons. The local and HTTPS runs kept the document inside the viewport. [Individual downloads](outputs/tmc-run/rc2-examples/local-ew-figures.png) have a white upper margin. The [landscape page](outputs/tmc-run/legs-demo/four_leg-preview.png) retains its header.

At 1730 × 945 the [E–W diagram](outputs/tmc-run/rc2-detail/local-all.png) has frontage on the two horizontal arms. The [left turn](outputs/tmc-run/rc2-detail/local-WN.png) starts outside the WEF arrow and finishes on the plain north arm. After switching to V2 and rotating 90°, E and W remain the only split arms in [mapping](outputs/tmc-run/rc2-detail/local-v2-rotated.png) and [the report](outputs/tmc-run/rc2-detail/local-v2-report.png). [Turning off E](outputs/tmc-run/rc2-detail/local-disabled-warning.png) warns about two affected sheets. Restoring E–W allows analysis with the existing entries. These captures use a synthetic survey.

## RC1b · Frontage turn verification

**Result** — passed. The [RC1 capture](outputs/tmc-run/frontage-detail/before/local-frontage.png) and [RC1b capture](outputs/tmc-run/frontage-detail/after/local-frontage.png) used the same 1730 × 945 desktop viewport and EWM hover. The WN turn clears the WEF through path, turns toward N and stays off the hatch. [All directions](outputs/tmc-run/frontage-detail/after/local-all.png) · [Focused WN](outputs/tmc-run/frontage-detail/after/local-left.png) · [M to F](outputs/tmc-run/frontage-detail/after/local-saved-main.png) · [Rotated view](outputs/tmc-run/frontage-detail/after/local-rotated.png). Captures below document the earlier RC1 review.

## Target and conditions

The target is the [approved light Studio prototype](docs/architecture/tmc-studio.html) and its [screen sequence](docs/architecture/APP_WALKTHROUGH.md), with the later direction and heading corrections. The browser run used Chromium with the built assets, bundled Sarabun and synthetic workbooks. The full desktop frames are 1280 × 720 CSS pixels. The narrow check is 390 × 844. Measurements in [local checks](outputs/tmc-run/rc1/local-checks.json) and [HTTPS checks](outputs/tmc-run/rc1/https-checks.json) include document and viewport dimensions. The capture folder is local and excluded from Git.

## Full-view comparison

| View | Approved source | Final implementation | Finding |
|---|---|---|---|
| Before selection | [27](docs/architecture/mapping-audit/27-before-import.jpg) | [Windows](outputs/tmc-run/rc1/local-empty.png) · [HTTPS](outputs/tmc-run/rc1/https-empty.png) | The top strip, left chooser and editable right panel retain the hierarchy. The real chooser accepts a file. The lower row exposes road setup. There are no survey figures or login prompts. |
| Mapping in progress | [39](docs/architecture/mapping-audit/39-from-to.jpg) | [Windows](outputs/tmc-run/rc1/local-from-to.png) | The sheet list, two assigned rows, next highlighted row, hover path and complete keypad fit together. The synthetic job uses compass names until the operator enters road names. |
| All directions | [40](docs/architecture/mapping-audit/40-mapping-headings.jpg) | [HTTPS](outputs/tmc-run/rc1/https-twenty.png) · [narrow](outputs/tmc-run/rc1/local-narrow.png) | All 20 mapped rows and route controls fit the desktop. The narrow layout has a separately scrollable sheet list with the keypad below the drawing. |
| Analysis and review | [31](docs/architecture/mapping-audit/31-analysis.jpg) · [32](docs/architecture/mapping-audit/32-confirm.jpg) | [Analysis](outputs/tmc-run/rc1/local-analysis.png) · [Review](outputs/tmc-run/rc1/https-review.png) | QC, editable Peak choices and explicit confirmation precede reporting. |
| A4 export | [33](docs/architecture/mapping-audit/33-report.jpg) | [HTTPS](outputs/tmc-run/rc1/https-report.png) · [20 movements](outputs/tmc-run/rc1-examples/https-four_leg-result.png) | Paper on the left, grouping and actions on the right. The 4-movement demo shows the missing incoming arm explicitly. The 20-movement proof preserves time rows, two tables and both charts. |
| Batch | [34](docs/architecture/mapping-audit/34-queue.jpg) · [35](docs/architecture/mapping-audit/35-complete.jpg) | [Review](outputs/tmc-run/rc1/local-batch-review.png) · [Mixed ZIP](outputs/tmc-run/rc1/https-mixed.png) | A mixed result lists the failed and held filenames, their reasons and the one included report. |

## Focus checks and revisions

- **P2 resolved** — [First desktop capture](outputs/tmc-run/browser/local-from-to.png) crowded the south compass badge and label. Adjusted the diagram area and label spacing. [Recapture](outputs/tmc-run/visual-2/local-from-to.png) and [final desktop](outputs/tmc-run/rc1/https-from-to.png) show separate baselines. WN and NW follow the two opposite origin/destination pairs. The focused path is darker than surrounding movements.
- **P2 resolved** — [First narrow view](outputs/tmc-run/browser/local-narrow.png) extended the document beyond the viewport. Reduced the header and list heights, compacted the keys and reserved vertical space for the primary action. [Final narrow](outputs/tmc-run/rc1/https-narrow.png) fits 390 × 844 with no page overflow.
- **Direction and export details** — In the [final keypad](outputs/tmc-run/rc1/local-twenty.png) the U-turn tips point up, right, down and left for origins N, E, S and W. Separate entry/exit choices distinguish the two transfers in the [one-sided opening](outputs/tmc-run/examples/uturn-preview.png). The [figure panel](outputs/tmc-run/rc1/https-figures.png) offers three separate images. Every captured view has the exact visible credit. The [support panel](outputs/tmc-run/rc1/local-support.png) uses the existing local QR asset.
- **P2 resolved during project reopen** — [Earlier mapping view](outputs/tmc-run/examples-test/local-uturn-mapping.png) drew the default M→M shortcut even when WU M→F and WU F→M were saved. [RC1 combined view](outputs/tmc-run/rc1-examples/local-uturn-mapping.png) and [selected F→M row](outputs/tmc-run/rc1-examples/https-selected-uturn.png) show the two actual paths and highlight one on selection. The code pad still offers the standard pair for a new assignment. Thirteen additional views per mode cover restoring the four demo projects, viewing raw rows, comparing all four diagram/table combinations and selecting a transfer. The standalone PNG also matched when clipboard permission was denied.
- The first pass also led to repositioning transient notices and adjusting the PHF and export labels. The final automated recapture records 15 states per mode with zero uncaught browser errors or external application requests. All recorded views fit their viewport horizontally. The review covers screen layout and generated examples. Physical grayscale output, the actual system clipboard and external monitors with other DPI settings remain separate checks.
