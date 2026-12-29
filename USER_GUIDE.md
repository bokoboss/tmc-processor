# TMC Processor — Windows user guide

## Setup and launch

1. Use Windows with Python **3.10 or newer** installed. When installing Python,
   select **Add python.exe to PATH**.
2. Download `TMC-Processor-vX.Y.Z-Windows.zip` for the stable version from the project's
   [GitHub Releases](https://github.com/bokoboss/tmc-processor/releases/latest).
3. Extract the entire ZIP into a folder where you can create files. Open the
   extracted `TMC-Processor-vX.Y.Z-Windows` folder (X.Y.Z is the version number).
4. Double-click **start_tmc_processor.bat**. Keep its window open while using
   the app. Your browser opens the local Streamlit application.

This ZIP contains the application source and resources. **It requires Python;
it is not a standalone executable.** You do not need Git or a repository clone.

The first launch creates `.venv` in the extracted folder and downloads Python
packages, so **internet access is required for first setup**. Setup can take
several minutes. Subsequent launches reuse `.venv`. To stop the app, press
**Ctrl+C** in the launcher window.

Microsoft Excel is **optional** for legacy Excel integration. The launcher
attempts to install its integration package and checks for Excel; a warning
from that optional check does not prevent supported Standard or Safe PNG exports.

## Process a survey

Follow **Data → Mapping → Analyze → Review → Export**. On narrow screens,
open the current step at the top of the page to switch steps.

1. **Data** — Choose a survey Excel file. The report header fields are optional.
   To resume a Single project, open **เปิดงานเดิม / บันทึก Session** in the sidebar.
2. **Mapping** — Choose **นำเข้า / ใช้ Mapping ซ้ำ** above the Single editor to
   load an Excel mapping or a JSON preset. To map by hand, select the approach
   and movement for each included sheet. Check the completed sheet count and
   use **ไปที่ชีตแรกที่ยังขาด** in Basic view to jump to the first gap.
3. **Analyze** — Check the AM and PM search windows and run the analysis.
   Each window must contain a complete clock hour. For example, 08:00–09:00
   uses four 15-minute survey intervals. To change the windows, run Analyze
   again and review the new results.
4. **Review** — Check QC and the chart. Each list offers whole hours available
   inside its own window. Confirm both periods explicitly. If you edit them
   later, the report keeps the last confirmed periods until you confirm again.
   Returning to Single Review restores the confirmed periods.
5. **Export** — Check the confirmed periods or the Batch file count. Generate
   the report, then use the download button near the top of the page.

Opening a session with rolling or out-of-window Peaks preserves the setup,
mapping, PCE and search windows. Run Analyze and confirm new Peaks in Review.
The app does not round the old selections into a different hour.

### Reviewing a Batch

Use Batch for multiple days at the same survey point with one shared preset.
The default queue lists pending files and analysis failures. Check the filename
beside the confirmation button. Confirming one file advances to the next
pending file. Failed files have diagnostic details and no Peak controls.
The bulk action accepts the suggested hours for eligible pending files with
no QC errors or warnings. Review any exceptions individually.

To omit a file, expand **ยกเว้นไฟล์นี้จาก ZIP** and give a reason. Choose
**ทุกไฟล์** to revisit a confirmation or restore an excluded file. Once the
queue is complete, check the number of files to include and generate the ZIP.

### Report formats and downloads

**Standard** preserves the supplied Excel report template when it supports the
confirmed Peak. **Safe PNG** puts chart images into a generated workbook and
is also the fallback when Standard cannot represent the chosen Peak. The exact
confirmed Peak is preserved. Standard does not normally require Excel installed.

Use the app's **download buttons** to save reports, charts, project sessions or
result ZIPs. Files go to your browser's download location (usually Downloads)
or the location you choose. The app does not automatically save them in an
`outputs` folder beside the program.

Optional synthetic examples are in the separate
`TMC-Processor-vX.Y.Z-Demo-Files.zip`. They are not required to run the app.
Extract that ZIP and select the demo files when uploading in the app.

## Privacy and troubleshooting

Survey workbooks, project sessions and generated results may contain private
project information. Keep them in a suitable local folder and inspect result
packages before sharing. Default result ZIPs exclude raw input workbooks;
other files can still reveal project details.

If startup stops, read the message in the launcher window. Check your Python
version, internet connection and write permission to the extracted folder.
Keep `app.py`, `pyproject.toml`, `src`, `templates` and `.streamlit` together;
moving individual files can break imports or template lookup.
