# TMC Studio · Browser trial · 1 January 2027

**Decision** Proceed with private desktop trials. Keep RC4 available. Public cutover is pending. [Local instructions and reproduction](../../browser/README.md)

## Scope and baseline

Local and remote `codex/tmc-studio` were both at `3defca07f1e3342d651b37a99b1ec698502cfbf4`. Created local `codex/tmc-browser` at that commit. The untracked Issue 42 investigation remains separate. No commit, push, merge, deployment, launcher change or change under `src/`. Only the synthetic demo workbooks and the one authorized protected workbook were used. No survey data, presets derived from it, test downloads or environment files belong in the web distribution or Git.

The acceptance gates were local static operation without an API or login, no network dependency during analysis and downloads, RC4 numerical and mapping parity, explicit review and invalidation, equivalent workbook data, print and figure checks, Batch traceability and compliance with the published Pages Free asset limits.

## Implementation and files

- `browser/package*.json`, `fetch.py`, `build.py`, `vite.mjs` pin build dependencies, verify wheel hashes, build the React entry separately from Studio, and assemble the local Pages directory and ZIP. The embedded Python package uses RC4 modules, fonts and the two original template/map pairs. The source and assets shipped to browsers are inspectable.
- `browser/client.ts`, `worker.js`, `bridge.py` replace HTTP transport in this build. Each tab has a dedicated browser Web Worker with one serialized RC4 Workspace. WorkflowState, import checks, QC, processing, Peak and export decisions stay in RC4. Request revision checks are separate from engineering readiness. Files are passed by structured clone, and downloads are Blob URLs revoked on invalidation. The bridge adapts the SVG raster call to resvg-wasm. No formula changes.
- `browser/_headers`, `serve.mjs` supply CSP and a GET/HEAD-only loopback preview. `studio-web/src/{Data.tsx,main.tsx,workspace.tsx}` provide browser-mode copy, local support image and startup text. `browser/check.mjs`, `verify.py`, `README.md`, this evidence and `docs/ROADMAP.md` cover operation and validation.
- Build used Node 24, Python 3.12, Pyodide 0.29.3, pandas 2.3.3, NumPy 2.2.5, Pillow 11.3.0 and matplotlib 3.8.4 in the browser. Host RC4 used pandas 3.0.6 and Pillow 12.3.0. Packaged openpyxl 3.1.5, et-xmlfile 2.0.0, defusedxml 0.7.1, xlrd 2.0.2 and reportlab 4.5.1 came from the development venv.

## Local verification

The commands in the README run from repository root. Playwright used local Chromium headless shell build 1234 at 1550 × 950, with service workers blocked. The test reads a copy of worker replies for comparison. Workbooks, presets, confirmation, display options and downloads use the React controls. The comparison script reads downloads from ignored `outputs/browser-check/`. The private preparation step runs the existing digest-checked RC4 reference and derives its mapping preset locally. It requires the development-only reference files.

| Gate | Evidence |
| --- | --- |
| Static network boundary | The final Single runs observed 27 distinct loopback startup GET paths. Context routing denied other destinations and methods, then denied every HTTP request after startup. Chromium went offline before file selection. Zero denied requests. WebSocket routing was also blocked in the final Single run. No external resource, upload, API or authentication was required. The isolation case kept networking enabled with the route guard. This covers the tested paths, not all browser extensions or third-party changes to hosting. |
| Single | `demo`, `v2`, `reference` loaded Excel and a local mapping preset. Confirmed snapshots matched all 28 fields of the corresponding RC4 preset path, including source and destination, M/F, report and Peak membership, PCE, count, PCU, QC, hourly results, candidate and confirmed periods and PHF. Export was disabled before confirmation. Synthetic raw sheet display, PCE edit after export, invalidation and clear passed. |
| Protected reference | 24 source sheets, 20 used and four overlapping total sheets excluded. The direct script sets reviewed=true explicitly. Both RC4 and browser preset restore reset it to false. There were no duplicate groups. That flag was the only snapshot difference from the direct script. All 10 Studio worksheets matched by cell value, including 960 Intervals rows and 11,520 Normalized_Data rows. |
| DATA-01 | V1 and V2 synthetic reports each matched 192 intervals and 2,304 normalized rows. The protected `matrix` case checked all four split/combined diagram and table combinations, plus AM and PM only with split diagram and combined table. Each workbook matched RC4 cell values, including the full-day database. |
| DATA-02 | `batch` used two synthetic days. `mixed` used the same filename for both days, a held third workbook and a malformed fourth file. Both ZIPs matched 4,608 database rows to their daily reports and respective folder names. The mixed summary listed two successes, one excluded and one failed. Only the two successes contributed reports and Standard workbooks. |
| Templates | Downloaded V1 Standard and Safe PNG for synthetic and protected workbooks, plus V2 Standard. V2 hides Safe PNG per RC4. Sheet lists, Normalized_Data, Peak_PHF, PHF_15min, Movement_Summary and Hourly_Summary matched native RC4. Standard Summary cells including formulas matched. No Excel GUI or live recalculation check in this trial. |
| Print and figures | PNG, PDF and Excel used identical A4 image pixels within each browser export. One landscape PDF page. A4 3564 × 2520, A1 flow diagram 3360 × 3615, hourly 3360 × 1563, composition 3360 × 1500. First 20 pixel rows white throughout. The initial one-pixel figure height deficit was fixed by rounding the SVG viewport up. Pixel identity with desktop RC4 remains open. On the protected case, pixels with any RGB difference were 0.239%, 2.352%, 0.848% and 1.343% respectively. Browser resvg-wasm 2.6.2 and native resvg-py 0.6.0 use different rendering paths. |
| Isolation | Two tabs in one browser context analyzed different synthetic days with the same filename concurrently. Totals differed. Reload cleared the first tab and left the second result intact. |

## Measurements and hosting

Selected local wall times in seconds from `node browser/check.mjs <case>`. Includes UI interaction, with other tests running. These are observations on one computer. The loopback boot time excludes public Internet latency.

| Case | Boot | Import | Preset | Analysis | Confirm and report | Six downloads | Standard | Safe PNG |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V1 demo | 3.02 | 1.36 | 0.11 | 0.87 | 2.60 | 0.69 | 7.63 | 6.03 |
| V2 demo | 2.96 | 1.36 | 0.09 | 0.90 | 2.57 | 0.76 | 7.90 | — |
| Protected | 3.01 | 2.36 | 0.04 | 2.42 | 7.74 | 0.80 | 35.54 | 39.20 |

Two-day Batch took 1.50 s for import with preset, 0.93 s analysis and 8.49 s for both confirmations and ZIP. Mixed Batch including Standard took 24.91 s for confirmations and ZIP.

`dist/browser/` contains 34 files totaling 36,792,905 bytes. Largest is pyodide.asm.wasm at 8,647,684 bytes, within [Cloudflare Pages Free limits](https://developers.cloudflare.com/pages/platform/limits/) of 20,000 files and 25 MiB per asset. The local ZIP is a transport container with 34 files at the site root or under assets. Extracted member bytes matched the served directory. No Pages Functions, Cloudflare Workers, paid storage or application server required. No public host was provisioned.

Local `dist/tmc-browser-pages.zip` SHA-256 was `cba0f7678d6e0aebf60527953628584e72222881b192e15e4bc9ef9819224809`. Rebuilds may differ in archive timestamps.

## Regression and packaging

- Public beta PR #54 first ran the browser comparator against a newer host stack. All five Chromium workflows passed but the native reference differed in Directions. Reproducing with isolated pandas 3.1.2 and NumPy 2.6.0 on the V1 demo found nine differing floating-point cells across seven rows, maximum absolute delta 1.137 × 10⁻¹³. Only the browser comparison job pins the RC4 host versions (pandas 3.0.6, NumPy 2.5.3 and openpyxl 3.1.5). Exact comparisons, shipped wheels, calculations and the three general CI jobs remain unchanged.

- `git archive HEAD` extracted to `outputs/browser-check/clean` and `python -m pytest -q` with the archive's src directory on PYTHONPATH passed 747 tests in 901.59 s with two test-client deprecation warnings. This measures the unchanged RC4 Python baseline without protected workbooks. The separate Chromium and download checks above exercise the new browser build.
- `npm --prefix studio-web test` passed 19 tests. `npm --prefix studio-web run build -- --outDir ../outputs/browser-check/rc4-ui` passed. All ten generated files matched the existing RC4 production build by SHA-256. The regular bundle retained API transport. The static bundle referenced the worker and contained no API path.
- `node studio-web/node_modules/typescript/bin/tsc --noEmit --strict --target esnext --moduleResolution bundler --skipLibCheck --allowImportingTsExtensions browser/client.ts`, `node --check browser/worker.js`, `node --check browser/check.mjs`, `python -m compileall -q app.py src browser`, `git diff --check` and the new-file whitespace scan passed.
- Local `Invoke-WebRequest http://127.0.0.1:8795/` returned HTTP 200, the expected script and the Pages CSP. `ZipFile.testzip()` and per-entry byte comparison passed. The inner Studio archive contained only the two expected XLSX templates and their JSON maps as workbook/config data. No sample directory was packaged.

## Outstanding checks

Public HTTPS response headers, caching, WAN performance, low-memory devices, Safari, Firefox, maximum Batch size, full template rendering and Excel interoperability remain unverified. RC4 file admission limits do not guarantee sufficient browser memory. WebAssembly, source workbooks, generated downloads and preview images share tab resources. Start with small batches. Closing or refreshing a tab loses the unsaved workspace. The local link requires the static preview process. Opening a new tab offline is outside the tested workflow. CI remains pending because no push was authorized.
