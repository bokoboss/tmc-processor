"""Export only reviewed items. The archive is assembled from an explicit allowlist."""
from __future__ import annotations

from collections import Counter
from io import BytesIO
from zipfile import ZIP_DEFLATED, ZipFile

from ..batch import BatchSummaryRow, _batch_summary_workbook
from ..export_package import build_export_summary_text
from ..metadata import generated_timestamp_text
from .core_mapping import processor_frame
from .report_data import Report
from .report_database import batch_database, check_capacity
from .uploads import InputError
from .workspace import FIGURES, Download, Item, Workspace, message


def _text(value):
    if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@")):
        return "'" + value
    return value


def _manifest(item: Item, folder: str, status: str, mode: str | None):
    state = item.state()
    setup = state.get("setup", {})
    counts = Counter(str(q.get("severity", "")).lower() for q in state.get("qc", []))
    periods = state.get("periods", {})
    suggested = state.get("suggested", {})
    included = status == "success"
    detail = item.excluded or state["error"]
    common = {
        "file_name": _text(item.filename), "survey_date_text": _text(setup.get("survey_date", "")),
        "output_stem": item.stem if item.survey else "",
        "movement_code_scheme": state.get("scheme", ""), "notes": _text(setup.get("note", "")),
    }
    row = BatchSummaryRow(
        **common, folder_name=folder if included else "", status=status, template_version="Studio A4",
        review_state="excluded" if item.excluded else "confirmed" if state.get("confirmed") else "pending",
        disposition_reason=_text(detail), export_status=status,
        export_mode_requested=mode or "Studio",
        export_mode_used=((state.get("legacyMode") or mode) if mode else "Studio") if included else "",
        export_error=_text(state["error"]), suggested_AM_peak="-".join(suggested.get("AM", [])),
        suggested_PM_peak="-".join(suggested.get("PM", [])),
        confirmed_AM_peak="-".join(periods.get("AM", [])), confirmed_PM_peak="-".join(periods.get("PM", [])),
        AM_peak="-".join(periods.get("AM", [])), PM_peak="-".join(periods.get("PM", [])),
        total_vehicles=state.get("total", {}).get("count", 0), total_PCU=state.get("total", {}).get("pcu", 0),
        QC_errors=counts["error"], QC_warnings=counts["warning"], QC_info=counts["info"],
        export_file=f"{folder}/{item.downloads['report.xlsx'].name}" if included else "",
        generated_report_filename=item.downloads["report.xlsx"].name if included else "",
    )
    qc = [{**{k: _text(v) for k, v in q.items()}, **common} for q in state.get("qc", [])]
    if detail:
        qc.append({**common, "message": _text(detail), "severity": "info" if item.excluded else "error"})
    return row, qc


def _parts(item: Item, opts: dict, mode: str | None, batch: bool) -> dict[str, bytes]:
    item.report(opts)
    if mode:
        item.legacy(mode)
    state = item.state()
    if not state["confirmed"]:
        raise InputError("ผลเก่าใช้ไม่ได้ กรุณายืนยัน Peak ใหม่")
    parts = {item.downloads[key].name: item.downloads[key].data for key in sorted(FIGURES)}
    if mode:
        parts[item.downloads[mode].name] = item.downloads[mode].data
    for kind, name in (("preset", "mapping.mapping.json"), ("mapping", "mapping_table.xlsx"),
                       ("project", "session.tmcproj.json")):
        if kind == "project" and batch:
            continue
        _, parts[name] = item.survey.save(kind)
    result = item.survey.result
    summary = build_export_summary_text(
        setup={**state["setup"], "movement_code_scheme": state["scheme"]},
        source_file_name=item.filename, peaks=result.peaks,
        mapping=processor_frame(state["mapping"], state["scheme"]),
        qc=result.qc, pce_factors=state["pce"], workbook_filename=item.downloads["report.xlsx"].name,
        export_mode="Studio A4", template_version="Studio A4",
    )
    # Legacy packages restrict the workbook label to ASCII. The actual Studio
    # member can include a Thai name and needs to be identifiable verbatim.
    summary = summary.rsplit("\nOutput workbook name: ", 1)[0]
    summary += f"\nOutput workbook name: {item.downloads['report.xlsx'].name}\n"
    if mode:
        summary += f"Additional Excel ({mode} → {state['legacyMode']}): {item.downloads[mode].name}\n"
    summary += f"\nPeriod: {opts['period']}\nSplit diagram: {opts['splitDiagram']}\nSplit table: {opts['splitTable']}\n"
    summary += f"Notes: {state['setup'].get('note', '')}\n"
    if mode and state.get("legacyNotice"):
        summary += state["legacyNotice"] + "\n"
    parts["export_summary.txt"] = summary.encode("utf-8")
    return parts


def make_package(work: Workspace, opts: dict, mode: str | None, tick) -> Download:
    if mode and mode not in ("standard", "safe"):
        raise InputError("รูปแบบการส่งออกไม่ถูกต้อง")
    for item in work.items:
        if item.survey and not item.excluded and not item.error and not item.survey.snapshot()["confirmed"]:
            raise InputError("ยังมีไฟล์รอยืนยัน Peak กรุณาตรวจหรือพักไฟล์ก่อนสร้าง ZIP")
    summary, quality = [], []
    successful = []
    created = generated_timestamp_text()
    output = BytesIO()
    with ZipFile(output, "w", compression=ZIP_DEFLATED, compresslevel=3) as archive:
        for i, item in enumerate(work.items, 1):
            tick(f"เตรียมรายงาน {i} / {len(work.items)}")
            folder = f"{i:02d}_{item.stem}" if item.survey else ""
            status = "excluded" if item.excluded else "failed"
            if item.survey and not item.excluded and not item.error:
                try:
                    files = _parts(item, opts, mode, work.batch)
                except Exception as exc:
                    item.export_error = message(exc)
                    if not work.batch:
                        raise
                else:
                    item.export_error = ""
                    work._limit()
                    for name, data in files.items():
                        archive.writestr((f"{folder}/" if work.batch else "") + name, data)
                    status = "success"
                    if work.batch:
                        successful.append((folder, item.survey))
            if work.batch:
                row, qc = _manifest(item, folder, status, mode)
                summary.append(row)
                quality.extend(qc)
        if not archive.namelist():
            raise InputError("ยังไม่มีไฟล์ที่พร้อมส่งออก โปรดตรวจข้อผิดพลาดและการยืนยัน Peak")
        if work.batch:
            tick("รวมข้อมูลราย 15 นาทีของไฟล์ที่ส่งออกสำเร็จ")
            check_capacity(sum(int(s.result.normalized["include_in_report"].sum()) for _, s in successful))
            reports = ((folder, Report(survey.snapshot(), survey.result, opts)) for folder, survey in successful)
            archive.writestr("Traffic_Database.xlsx", batch_database(reports))
            schemes = {row.movement_code_scheme for row in summary if row.movement_code_scheme}
            book = _batch_summary_workbook(
                summary, qc_rows=quality, generated_at=created, mapping_preset_name="per file",
                template_version="Studio A4", movement_code_scheme=", ".join(sorted(schemes)),
            )
            archive.writestr("batch_summary.xlsx", book)
    return Download("TMC_Batch.zip" if work.batch else f"{work.items[0].stem}_TMC.zip", output.getvalue())
