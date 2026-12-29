"""Batch workflow stage implementations."""

from __future__ import annotations

from tmc_processor.ui.components.peak import check_search_windows, render_peak_selectors, render_search_windows

from tmc_processor.ui.workflow_context import WorkflowContext
from tmc_processor.ui.components.export import (
    SAFE_PNG_DESCRIPTION,
    STANDARD_REPORT_DESCRIPTION,
    STANDARD_REPORT_TITLE,
    V2_TEMPLATE_DESCRIPTION,
    V2_TEMPLATE_TITLE,
    operator_fallback_message,
    operator_report_label,
)

import streamlit as st


def render_batch_data(*, context: WorkflowContext) -> None:
    """Render the Batch Data stage."""
    Path = context.operations.Path
    _mark_batch_export_stale_now = context.operations._mark_batch_export_stale_now
    _render_alert = context.operations._render_alert
    _render_empty_state = context.operations._render_empty_state
    _render_section_header = context.operations._render_section_header
    _sync_batch_analysis_metadata_from_state = context.operations._sync_batch_analysis_metadata_from_state
    _sync_batch_workflow_from_state = context.operations._sync_batch_workflow_from_state
    batch_export_mode = context.batch_export_mode
    batch_mapping_scheme = context.batch_mapping_scheme
    batch_metadata_rows = context.batch_metadata_rows
    batch_stale = context.batch_stale
    batch_uploads = context.batch_uploads
    cleaned_metadata = context.cleaned_metadata
    direction_cols = context.direction_cols
    edited_metadata = context.edited_metadata
    loaded_batch_preset = context.loaded_batch_preset
    metadata_version = context.metadata_version
    pd = context.operations.pd
    road_cols = context.road_cols
    row = context.row
    safe_output_stem = context.operations.safe_output_stem
    setup_cols = context.setup_cols

    _render_section_header("ข้อมูล Batch", "กรอกข้อมูลร่วมและตรวจรายการไฟล์ที่อัปโหลด")
    if batch_stale:
        _render_alert("ข้อมูล Batch มีการเปลี่ยนแปลง กรุณาวิเคราะห์ Batch ใหม่", "warning")

    with st.container(border=True):
        _render_section_header("ข้อมูลโครงการ Batch", "ข้อมูลร่วมสำหรับไฟล์สำรวจทั้งหมด")
        setup_cols = st.columns(3)
        setup_cols[0].text_input("ชื่อจุดนับ / TMC title", key="tmc_title_input")
        setup_cols[1].text_input("จุดสำรวจ", key="survey_point_input")
        setup_cols[2].text_input("ช่วงเวลาสำรวจ", key="survey_period_input")

    with st.expander("รายละเอียดสำหรับรายงาน Batch", expanded=False):
        direction_cols = st.columns(4)
        direction_cols[0].text_input("ป้ายปลายทางด้านเหนือ", key="north_label_input")
        direction_cols[1].text_input("ป้ายปลายทางด้านใต้", key="south_label_input")
        direction_cols[2].text_input("ป้ายปลายทางด้านตะวันออก", key="east_label_input")
        direction_cols[3].text_input("ป้ายปลายทางด้านตะวันตก", key="west_label_input")
        road_cols = st.columns(4)
        road_cols[0].text_input("ชื่อถนนด้านเหนือ", key="north_road_input")
        road_cols[1].text_input("ชื่อถนนด้านใต้", key="south_road_input")
        road_cols[2].text_input("ชื่อถนนด้านตะวันออก", key="east_road_input")
        road_cols[3].text_input("ชื่อถนนด้านตะวันตก", key="west_road_input")

    with st.container(border=True):
        _render_section_header("ข้อมูลรายไฟล์", "ตรวจวันที่สำรวจและแก้ชื่อไฟล์ส่งออกที่จะใช้ใน ZIP ได้ที่ตารางนี้")
        if not batch_metadata_rows:
            _render_empty_state("ยังไม่มีข้อมูลรายไฟล์", "อัปโหลดไฟล์ Batch เพื่อสร้างตารางตั้งค่า")
        else:
            source_names = [str(row["file_name"]).casefold() for row in batch_metadata_rows]
            if len(source_names) != len(set(source_names)):
                _render_alert("พบชื่อไฟล์ต้นทางซ้ำ กรุณาตรวจสอบรายการไฟล์", "warning")
            metadata_version = int(st.session_state.get("tmc_batch_file_metadata_editor_version", 0) or 0)
            edited_metadata = st.data_editor(
                pd.DataFrame(batch_metadata_rows),
                key=f"tmc_batch_file_metadata_editor_{metadata_version}",
                hide_index=True,
                width="stretch",
                disabled=["file_name"],
                column_config={
                    "file_name": st.column_config.TextColumn("ชื่อไฟล์ต้นทาง"),
                    "survey_date_text": st.column_config.TextColumn("วันที่สำรวจ"),
                    "output_stem": st.column_config.TextColumn("ชื่อไฟล์ส่งออก"),
                    "notes": st.column_config.TextColumn("หมายเหตุ"),
                },
            )
            cleaned_metadata = []
            for row in edited_metadata.to_dict("records"):
                cleaned_metadata.append(
                    {
                        "file_name": Path(str(row.get("file_name", ""))).name,
                        "survey_date_text": str(row.get("survey_date_text", "") or ""),
                        "output_stem": safe_output_stem(str(row.get("output_stem", "") or row.get("file_name", ""))),
                        "notes": str(row.get("notes", "") or ""),
                    }
                )
            output_names = [row["output_stem"].casefold() for row in cleaned_metadata]
            if len(output_names) != len(set(output_names)):
                _render_alert("พบชื่อไฟล์ส่งออกซ้ำ กรุณาแก้ไขข้อมูลรายไฟล์", "warning")
            if cleaned_metadata != st.session_state.get("tmc_batch_file_metadata_table"):
                st.session_state["tmc_batch_file_metadata_table"] = cleaned_metadata
                _sync_batch_analysis_metadata_from_state()
                _mark_batch_export_stale_now()
                _sync_batch_workflow_from_state(
                    batch_uploads=batch_uploads,
                    mapping_preset=loaded_batch_preset,
                    movement_code_scheme=batch_mapping_scheme,
                    metadata_rows=cleaned_metadata,
                    export_mode=batch_export_mode,
                )


def render_batch_mapping(*, context: WorkflowContext) -> None:
    """Render the Batch Mapping stage."""
    BytesIO = context.operations.BytesIO
    Path = context.operations.Path
    _mapping_editor_frame = context.operations._mapping_editor_frame
    _mapping_preset_rows_frame = context.operations._mapping_preset_rows_frame
    _render_action_hint = context.operations._render_action_hint
    _render_alert = context.operations._render_alert
    _render_empty_state = context.operations._render_empty_state
    _render_mapping_scheme_status = context.operations._render_mapping_scheme_status
    _render_metric_strip = context.operations._render_metric_strip
    _render_readiness_checklist = context.operations._render_readiness_checklist
    _render_section_header = context.operations._render_section_header
    apply_mapping_preset_to_detected_sheets = context.operations.apply_mapping_preset_to_detected_sheets
    apply_result = context.apply_result
    batch_mapping_scheme = context.batch_mapping_scheme
    batch_preset_name = context.batch_preset_name
    batch_process_block_reason = context.batch_process_block_reason
    batch_uploads = context.batch_uploads
    column = context.column
    detect_raw_direction_sheet_names = context.operations.detect_raw_direction_sheet_names
    detected = context.detected
    exc = context.exc
    extra_sheets = context.extra_sheets
    file = context.file
    loaded_batch_preset = context.loaded_batch_preset
    mapping_ready = context.mapping_ready
    missing_sheets = context.missing_sheets
    pd = context.operations.pd
    preset_basic = context.preset_basic
    preset_code_column = context.preset_code_column
    preset_codes = context.preset_codes
    preset_duplicate_count = context.preset_duplicate_count
    preset_include = context.preset_include
    preset_included = context.preset_included
    preset_rows = context.preset_rows
    preview_columns = context.preview_columns
    status_rows = context.status_rows
    uploaded_ready = context.uploaded_ready

    _render_section_header(
        "Mapping Batch",
        "ใช้ Mapping Preset เดียวกับทุกไฟล์และตรวจความเข้ากันได้",
    )
    preset_rows = _mapping_preset_rows_frame(loaded_batch_preset)
    preset_code_column = "output_movement_code" if "output_movement_code" in preset_rows else "movement_code"
    preset_included = 0
    preset_duplicate_count = 0
    if not preset_rows.empty:
        preset_include = preset_rows["include_in_report"].fillna(True).astype(bool) if "include_in_report" in preset_rows else pd.Series(True, index=preset_rows.index)
        preset_codes = preset_rows[preset_code_column].fillna("").astype(str).str.strip() if preset_code_column in preset_rows else pd.Series("", index=preset_rows.index)
        preset_included = int((preset_include & (preset_codes != "")).sum())
        preset_duplicate_count = int((preset_codes[preset_include & (preset_codes != "")].value_counts() > 1).sum())

    _render_metric_strip(
        [
            ("Mapping Preset", "พร้อมใช้งาน" if loaded_batch_preset else "ยังไม่พร้อม", "", batch_preset_name if loaded_batch_preset else "เปิด Preset ด้านบน", "พร้อมใช้งาน" if loaded_batch_preset else "ต้องตรวจสอบ"),
            ("แถว Mapping", len(preset_rows), "แถว", "ใช้ร่วมกันทุกไฟล์", "พร้อม" if loaded_batch_preset else "ต้องตรวจสอบ"),
            ("Movement ที่ใช้", preset_included, "แถว", "รวมในรายงาน", "พร้อม" if preset_included else "ต้องตรวจสอบ"),
            ("รวมหลายแหล่ง", preset_duplicate_count, "รหัส", "รวมยอดตามรหัสเดียวกัน", "ข้อมูล" if preset_duplicate_count else "พร้อม"),
        ],
        columns=4,
    )
    if loaded_batch_preset:
        _render_mapping_scheme_status(batch_mapping_scheme)

    if not batch_uploads:
        _render_action_hint("อัปโหลดไฟล์ Batch ในขั้น Data ก่อนตรวจ Mapping")
    if not loaded_batch_preset:
        _render_action_hint("เปิด Mapping Preset เพื่อใช้กับไฟล์ Batch")

    _render_section_header("ความพร้อม Mapping", "ตรวจไฟล์ต้นทางและ Mapping Preset")
    _render_readiness_checklist(
        [
            ("อัปโหลดไฟล์ Batch", uploaded_ready, f"{len(batch_uploads or []):,} ไฟล์" if uploaded_ready else "ยังไม่มีไฟล์"),
            ("Mapping Preset พร้อมใช้งาน", mapping_ready, batch_preset_name if mapping_ready else "ยังไม่เปิด Preset"),
        ]
    )
    if mapping_ready:
        if batch_process_block_reason:
            _render_alert(batch_process_block_reason, "warning")

    with st.expander("สถานะ Sheet matching รายไฟล์", expanded=False):
        _render_action_hint("ตรวจว่า Sheet ในแต่ละไฟล์ตรงกับ Mapping Preset แค่ไหน")
        if not batch_uploads or not loaded_batch_preset:
            _render_empty_state("ยังตรวจ Sheet matching ไม่ได้", "อัปโหลดไฟล์ Batch และเปิด Mapping Preset ก่อน")
        else:
            status_rows = []
            for file in batch_uploads:
                try:
                    detected = detect_raw_direction_sheet_names(BytesIO(file.getvalue()))
                    apply_result = apply_mapping_preset_to_detected_sheets(loaded_batch_preset, detected)
                    missing_sheets = ", ".join(apply_result.missing_detected_sheets)
                    extra_sheets = ", ".join(apply_result.extra_preset_sheets)
                    status_rows.append(
                        {
                            "file_name": Path(file.name).name,
                            "detected_sheets": len(detected),
                            "matched_sheets": apply_result.matched_sheet_count,
                            "source_coverage": (
                                f"{apply_result.matched_sheet_count}/{len(detected)}"
                                if detected
                                else "0/0"
                            ),
                            "missing_detected_sheets": apply_result.missing_detected_sheet_count,
                            "preset_rows_not_found": apply_result.extra_preset_row_count,
                            "mapping_status": "พร้อม" if apply_result.missing_detected_sheet_count == 0 else "ต้องตรวจสอบ",
                            "notes": missing_sheets or extra_sheets or "",
                        }
                    )
                except Exception as exc:
                    status_rows.append(
                        {
                            "file_name": Path(file.name).name,
                            "detected_sheets": 0,
                            "matched_sheets": 0,
                            "source_coverage": "0/0",
                            "missing_detected_sheets": 0,
                            "preset_rows_not_found": 0,
                            "mapping_status": "อ่านไฟล์ไม่สำเร็จ",
                            "notes": str(exc),
                        }
                    )
            st.dataframe(pd.DataFrame(status_rows), width="stretch", hide_index=True)

    if loaded_batch_preset and not preset_rows.empty:
        with st.expander("ตัวอย่าง Mapping Preset", expanded=False):
            preset_basic = _mapping_editor_frame(preset_rows, "Basic", batch_mapping_scheme)
            preview_columns = [
                column
                for column in [
                    "raw_sheet",
                    "raw_direction",
                    "raw_movement_label",
                    "physical_approach",
                    "physical_movement",
                    "include_in_report",
                    "include_in_peak",
                    "derived_code",
                    "status",
                ]
                if column in preset_basic.columns
            ]
            st.dataframe(
                preset_basic[preview_columns].head(50) if preview_columns else preset_basic.head(50),
                width="stretch",
                hide_index=True,
            )


def render_batch_analyze(*, context: WorkflowContext) -> None:
    """Render the Batch Analyze stage."""
    BATCH_CONFIRMED_PEAKS_STATE_KEY = context.operations.BATCH_CONFIRMED_PEAKS_STATE_KEY
    BATCH_SAFE_PNG_EXPORT_LABEL = context.operations.BATCH_SAFE_PNG_EXPORT_LABEL
    DEFAULT_PEAK_MODE = context.operations.DEFAULT_PEAK_MODE
    WORKFLOW_BATCH_MODE = context.operations.WORKFLOW_BATCH_MODE
    WorkflowReadiness = context.operations.WorkflowReadiness
    _batch_items_from_uploads = context.operations._batch_items_from_uploads
    _batch_workflow_revisions = context.operations._batch_workflow_revisions
    _flash_and_rerun = context.operations._flash_and_rerun
    _pce_override_summary = context.operations._pce_override_summary
    _record_workflow_state = context.operations._record_workflow_state
    _render_action_hint = context.operations._render_action_hint
    _render_alert = context.operations._render_alert
    _render_pce_factor_editor = context.operations._render_pce_factor_editor
    _render_readiness_checklist = context.operations._render_readiness_checklist
    _render_section_header = context.operations._render_section_header
    _render_status_chip = context.operations._render_status_chip
    _stable_batch_confirmed_peaks = context.operations._stable_batch_confirmed_peaks
    _sync_workflow_after_pce_editor = context.operations._sync_workflow_after_pce_editor
    analyze_batch = context.analyze_batch
    analyzed_batch_revisions = context.analyzed_batch_revisions
    application_analyze_batch = context.operations.application_analyze_batch
    batch_analysis = context.batch_analysis
    batch_export_mode = context.batch_export_mode
    batch_inputs_ready = context.operations.batch_inputs_ready
    batch_mapping_scheme = context.batch_mapping_scheme
    batch_metadata_rows = context.batch_metadata_rows
    batch_preset_name = context.batch_preset_name
    batch_process_block_reason = context.batch_process_block_reason
    batch_ready = context.batch_ready
    batch_stale = context.batch_stale
    batch_uploads = context.batch_uploads
    build_setup_for_processing = context.operations.build_setup_for_processing
    has_overrides = context.has_overrides
    items = context.items
    loaded_batch_preset = context.loaded_batch_preset
    mapping_ready = context.mapping_ready
    override_text = context.override_text
    pce_ready = context.pce_ready
    peak_mode = context.peak_mode
    peak_windows = context.peak_windows
    period_cols = context.period_cols
    reviewed_peak_values_complete = context.operations.reviewed_peak_values_complete
    selected_pce_factors = context.selected_pce_factors
    set_active_tab = context.operations.set_active_tab
    setup = context.setup
    uploaded_ready = context.uploaded_ready

    _render_section_header("วิเคราะห์ Batch", "กำหนดค่าร่วมก่อนวิเคราะห์ทุกไฟล์")
    with st.container(border=True):
        _render_section_header("ค่าการวิเคราะห์", "ใช้กับทุกไฟล์ใน Batch")
        peak_mode = DEFAULT_PEAK_MODE
        st.session_state["peak_mode_select"] = DEFAULT_PEAK_MODE
        render_search_windows()
        selected_pce_factors = _render_pce_factor_editor()
        _sync_workflow_after_pce_editor(
            is_single_file_mode=False,
            export_mode=str(st.session_state.get("tmc_batch_export_mode") or BATCH_SAFE_PNG_EXPORT_LABEL),
            batch_uploads=batch_uploads,
            mapping_preset=loaded_batch_preset,
            movement_code_scheme=batch_mapping_scheme,
            metadata_rows=batch_metadata_rows,
        )
        has_overrides, override_text = _pce_override_summary(selected_pce_factors)
        _render_status_chip("ปรับค่า PCE แล้ว" if has_overrides else "ใช้ค่า PCE มาตรฐาน", "warning" if has_overrides else "success")
        if has_overrides:
            st.caption(override_text)
    setup = build_setup_for_processing("")
    setup["movement_code_scheme"] = batch_mapping_scheme
    peak_mode = str(setup.get("peak_mode", DEFAULT_PEAK_MODE) or DEFAULT_PEAK_MODE)
    peak_windows = {
        "AM": (setup["am_peak_window_start"], setup["am_peak_window_end"]),
        "PM": (setup["pm_peak_window_start"], setup["pm_peak_window_end"]),
    }
    windows_ready = check_search_windows(peak_windows)
    pce_ready = bool(selected_pce_factors)
    batch_ready = batch_inputs_ready(
        uploaded_workbook_count=len(batch_uploads or []),
        mapping_available=mapping_ready,
        pce_factors_ready=pce_ready,
        movement_code_scheme=batch_mapping_scheme,
    )
    if batch_stale:
        _render_alert("ข้อมูล Batch มีการเปลี่ยนแปลง กรุณาวิเคราะห์ Batch ใหม่", "warning")
    if not batch_ready:
        _render_readiness_checklist(
            [
                ("อัปโหลดไฟล์ Batch", uploaded_ready, f"{len(batch_uploads or []):,} ไฟล์" if uploaded_ready else "ยังไม่ได้อัปโหลดไฟล์ TMC Excel"),
                 ("Mapping Preset", mapping_ready, "พร้อมใช้งาน" if mapping_ready else "เปิดในขั้น Mapping"),
                 ("ค่า PCE ร่วม", pce_ready, "พร้อมใช้งาน" if pce_ready else "ตรวจค่า PCE ด้านบน"),
            ]
        )
        if batch_process_block_reason:
            _render_alert(batch_process_block_reason, "warning")
        else:
            _render_action_hint("เตรียมไฟล์ Mapping Preset และค่า PCE ให้พร้อมก่อนวิเคราะห์ Batch")
        if not uploaded_ready or not mapping_ready:
            destination = "Mapping" if uploaded_ready else "Data"
            if st.button(f"กลับไปขั้น {destination}", key=f"batch_analyze_to_{destination.lower()}"):
                set_active_tab(destination)
                st.rerun()
    elif not batch_analysis or batch_stale:
        _render_action_hint("วิเคราะห์ Batch เพื่อสร้างรายการตรวจ Peak รายไฟล์")
    analyze_batch = st.button("วิเคราะห์ Batch", type="primary", disabled=not (batch_ready and windows_ready), key="analyze_batch_processing")
    if analyze_batch and windows_ready:
        items = _batch_items_from_uploads(batch_uploads)
        with st.spinner("กำลังวิเคราะห์ Batch..."):
            batch_analysis = application_analyze_batch(
                items,
                mapping_preset=loaded_batch_preset,
                setup={**setup, "movement_code_scheme": batch_mapping_scheme},
                pce_factors=selected_pce_factors,
                peak_mode=peak_mode,
                peak_windows=peak_windows,
                mapping_preset_name=batch_preset_name,
            )
        st.session_state["tmc_batch_analysis_result"] = batch_analysis
        st.session_state["tmc_batch_preset_name"] = batch_preset_name
        st.session_state["tmc_batch_input_signature"] = st.session_state.get("tmc_batch_current_input_signature")
        st.session_state["tmc_batch_stale"] = False
        st.session_state["tmc_batch_export_stale"] = False
        st.session_state.pop("tmc_batch_export_result", None)
        st.session_state["tmc_batch_review_version"] = int(st.session_state.get("tmc_batch_review_version", 0) or 0) + 1
        context.operations._clear_batch_review_state()
        analyzed_batch_revisions = _batch_workflow_revisions(
            uploads=batch_uploads,
            mapping_preset=loaded_batch_preset,
            pce_factors=selected_pce_factors,
            peak_mode=peak_mode,
            peak_windows=peak_windows,
            movement_code_scheme=batch_mapping_scheme,
            metadata_rows=st.session_state.get("tmc_batch_file_metadata_table") or [],
            setup=setup,
            export_mode=batch_export_mode,
            confirmed_peaks=_stable_batch_confirmed_peaks(
                st.session_state.get(BATCH_CONFIRMED_PEAKS_STATE_KEY) or {},
                batch_analysis,
            ),
            analysis_present=True,
        )
        _record_workflow_state(
            WORKFLOW_BATCH_MODE,
            analyzed_batch_revisions,
            WorkflowReadiness(
                source=bool(batch_uploads),
                mapping=loaded_batch_preset is not None,
                analysis=True,
                review=bool(batch_analysis.successful_items) and reviewed_peak_values_complete(batch_analysis),
                export=False,
            ),
        )
        set_active_tab("Review")
        _flash_and_rerun("วิเคราะห์ Batch เสร็จแล้ว กรุณาตรวจสอบช่วงเร่งด่วนก่อนสร้าง ZIP")


def render_batch_review(*, context: WorkflowContext) -> None:
    """Render the Batch Review stage."""
    BATCH_CONFIRMED_PEAKS_STATE_KEY = context.operations.BATCH_CONFIRMED_PEAKS_STATE_KEY
    BATCH_DRAFT_PEAKS_STATE_KEY = context.operations.BATCH_DRAFT_PEAKS_STATE_KEY
    _batch_qc_preview_display_frame = context.operations._batch_qc_preview_display_frame
    _batch_qc_rows_for_ui = context.operations._batch_qc_rows_for_ui
    _batch_status_display_frame = context.operations._batch_status_display_frame
    _batch_status_frame = context.operations._batch_status_frame
    _batch_summary_counts = context.operations._batch_summary_counts
    _bulk_accept_clean_batch_files = context.operations._bulk_accept_clean_batch_files
    _confirm_batch_peak_review = context.operations._confirm_batch_peak_review
    _display_status_label = context.operations._display_status_label
    _exclude_batch_file = context.operations._exclude_batch_file
    _existing_columns = context.operations._existing_columns
    _flash_and_rerun = context.operations._flash_and_rerun
    _format_display_columns = context.operations._format_display_columns
    _qc_display_frame = context.operations._qc_display_frame
    _render_alert = context.operations._render_alert
    _render_empty_state = context.operations._render_empty_state
    _render_hourly_pcu_line_chart = context.operations._render_hourly_pcu_line_chart
    _render_metric_strip = context.operations._render_metric_strip
    _render_peak_card = context.operations._render_peak_card
    _render_section_header = context.operations._render_section_header
    _restore_batch_file = context.operations._restore_batch_file
    _sync_batch_dispositions_to_analysis = context.operations._sync_batch_dispositions_to_analysis
    _sync_batch_workflow_from_state = context.operations._sync_batch_workflow_from_state
    accepted_names = context.accepted_names
    batch_analysis = context.batch_analysis
    batch_confirmed_peaks = context.batch_confirmed_peaks
    batch_draft_peaks = context.batch_draft_peaks
    batch_export_mode = context.batch_export_mode
    batch_export_stale = context.batch_export_stale
    batch_mapping_scheme = context.batch_mapping_scheme
    batch_qc = context.batch_qc
    batch_qc_display = context.batch_qc_display
    batch_result = context.batch_result
    batch_review_state = context.operations.batch_review_state
    batch_review_version = context.batch_review_version
    batch_selected_file_preview = context.operations.batch_selected_file_preview
    batch_stale = context.batch_stale
    batch_uploads = context.batch_uploads
    confirmed_count = context.confirmed_count
    counts = context.counts
    eligible_clean_batch_items = context.operations.eligible_clean_batch_items
    eligible_count = context.eligible_count
    excluded_count = context.excluded_count
    exclusion_reason = context.exclusion_reason
    failed = context.failed
    failed_columns = context.failed_columns
    failed_display = context.failed_display
    folder = context.folder
    format_count = context.operations.format_count
    format_pcu = context.operations.format_pcu
    item = context.item
    label = context.label
    loaded_batch_preset = context.loaded_batch_preset
    preview = context.preview
    qc_summary = context.qc_summary
    qc_summary_columns = context.qc_summary_columns
    queue_frame = context.queue_frame
    review_filter = context.review_filter
    review_labels = context.review_labels
    selected_folder = context.selected_folder
    selected_item = context.selected_item
    selected_label = context.selected_label
    status_columns = context.status_columns
    status_display = context.status_display
    status_frame = context.status_frame
    stored = context.stored
    successful_count = context.successful_count
    successful_items = context.successful_items
    value = context.value

    if batch_stale or not batch_analysis:
        if batch_stale:
            _render_alert("ข้อมูล Batch หรือการตั้งค่าเปลี่ยน กรุณาวิเคราะห์ใหม่ก่อนยืนยัน Peak", "warning")
        else:
            _render_empty_state("กรุณาวิเคราะห์ Batch ก่อนตรวจสอบ Peak", "วิเคราะห์เพื่อเปิดคิวตรวจ Peak รายไฟล์")
        if st.button("กลับไปวิเคราะห์ Batch", key="batch_review_to_analyze"):
            context.operations.set_active_tab("Analyze")
            st.rerun()
        return

    batch_confirmed_peaks = st.session_state.setdefault(BATCH_CONFIRMED_PEAKS_STATE_KEY, {})
    batch_review_version = int(st.session_state.get("tmc_batch_review_version", 0) or 0)
    for item in batch_analysis.successful_items:
        stored = batch_confirmed_peaks.get(item.folder_name, {})
        item.confirmed_AM_peak = stored.get("AM", item.confirmed_AM_peak)
        item.confirmed_PM_peak = stored.get("PM", item.confirmed_PM_peak)
    successful_items = batch_analysis.successful_items
    _sync_batch_dispositions_to_analysis()
    confirmed_count = sum(1 for item in successful_items if batch_review_state(item) == "confirmed")
    excluded_count = sum(1 for item in successful_items if batch_review_state(item) == "excluded")
    successful_count = len(successful_items)
    pending_count = successful_count - confirmed_count - excluded_count
    failed_count = len(batch_analysis.items) - successful_count
    _render_section_header(
        "ตรวจ Peak รายไฟล์",
        f"ยืนยันแล้ว {confirmed_count}/{successful_count} ไฟล์  ·  รอตรวจ {pending_count}  ·  ยกเว้น {excluded_count}  ·  วิเคราะห์ไม่สำเร็จ {failed_count}",
    )
    review_filter = st.radio(
        "คิวตรวจงาน",
        options=["Needs review", "All files"],
        format_func=lambda value: "รอตรวจและไฟล์ที่มีปัญหา" if value == "Needs review" else "ทุกไฟล์",
        horizontal=True,
        key="tmc_batch_review_filter",
    )
    pending_only = review_filter == "Needs review"
    queue_frame = _batch_status_frame(batch_analysis)
    if pending_only and not queue_frame.empty:
        queue_frame = queue_frame[queue_frame["review_state"].isin(["needs_review", "failed"])]
    if not queue_frame.empty:
        summary = queue_frame[["file_name", "survey_date_text", "review_state", "QC errors", "QC warnings"]].copy()
        summary["review_state"] = summary["review_state"].map({
            "needs_review": "รอยืนยัน Peak", "confirmed": "ยืนยันแล้ว",
            "excluded": "ยกเว้น", "failed": "วิเคราะห์ไม่สำเร็จ",
        })
        summary.columns = ["ไฟล์สำรวจ", "วันที่สำรวจ", "สถานะ", "QC ผิดพลาด", "QC เตือน"]
        st.dataframe(summary, width="stretch", hide_index=True)
    if failed_count:
        _render_alert("ไฟล์ที่วิเคราะห์ไม่สำเร็จไม่ต้องยืนยัน Peak ตรวจสาเหตุที่สถานะรายไฟล์ด้านล่าง", "warning")
    if successful_count and not pending_count:
        _render_alert(
            f"ตรวจครบ {successful_count} ไฟล์แล้ว  ·  ส่งออก {confirmed_count} ไฟล์  ·  ยกเว้น {excluded_count} ไฟล์"
            "  ·  เลือก “ทุกไฟล์” เพื่อแก้ไข",
            "success",
        )
    eligible_count = len(eligible_clean_batch_items(batch_analysis))
    if eligible_count and st.button(
        f"ยืนยัน Peak ที่แนะนำพร้อมกัน {eligible_count} ไฟล์",
        help="เฉพาะไฟล์ที่ยังไม่ยืนยันและไม่มี QC ผิดพลาดหรือคำเตือน ข้อมูล QC ทั่วไปไม่ปิดกั้นการยืนยัน",
        key="tmc_batch_bulk_accept_clean",
    ):
        accepted_names = _bulk_accept_clean_batch_files()
        _sync_batch_workflow_from_state(
            batch_uploads=batch_uploads,
            mapping_preset=loaded_batch_preset,
            movement_code_scheme=batch_mapping_scheme,
            metadata_rows=st.session_state.get("tmc_batch_file_metadata_table") or [],
            export_mode=batch_export_mode,
        )
        _flash_and_rerun(f"ยืนยัน Peak ที่แนะนำแล้ว {len(accepted_names)} ไฟล์")

    # File numbers stay stable when the queue shrinks, even for duplicate names and dates.
    review_labels = {
        f"{index}. {item.file_name}" + (f" · {item.survey_date_text}" if item.survey_date_text else ""): item
        for index, item in enumerate(successful_items, 1)
        if not pending_only or batch_review_state(item) == "needs_review"
    }
    if review_labels:
        selected_folder = st.session_state.get("tmc_batch_selected_review_file")
        selected_index = next(
            (i for i, item in enumerate(review_labels.values()) if item.folder_name == selected_folder), 0
        )
        # Let the options participate in widget identity. A fixed key can leave
        # Chrome showing the previous filename while the graph has advanced.
        selected_label = st.selectbox(
            "เลือกไฟล์สำหรับตรวจกราฟ", list(review_labels), index=selected_index,
        )
        selected_item = review_labels[selected_label]
        folder = selected_item.folder_name
        st.session_state["tmc_batch_selected_review_file"] = folder
        preview = batch_selected_file_preview(selected_item)
        st.caption(
            f"รวม {format_count(preview['total_vehicles'])} คัน  ·  {format_pcu(preview['total_PCU'])} PCU  ·  "
            f"QC ผิดพลาด {preview['QC_errors']}  ·  เตือน {preview['QC_warnings']}  ·  ข้อมูล {preview['QC_info']}"
        )
        if batch_review_state(selected_item) == "excluded":
            _render_alert(f"ยกเว้นจาก ZIP แล้ว · {selected_item.exclusion_reason}", "info")
            if st.button("นำไฟล์กลับเข้าคิว", key=f"restore_batch_file_{folder}"):
                _restore_batch_file(folder)
                _flash_and_rerun(f"นำ {selected_item.file_name} กลับมาแล้ว")
        else:
            hourly = selected_item.hourly_movement_pcu
            suggested = {"AM": selected_item.suggested_AM_peak, "PM": selected_item.suggested_PM_peak}
            stored = {"AM": selected_item.confirmed_AM_peak, "PM": selected_item.confirmed_PM_peak}
            _render_hourly_pcu_line_chart(hourly, stored["AM"] or suggested["AM"], stored["PM"] or suggested["PM"])
            batch_draft_peaks = st.session_state.setdefault(BATCH_DRAFT_PEAKS_STATE_KEY, {})
            choices = render_peak_selectors(
                labels=selected_item.hourly_period_options,
                windows=context.peak_windows,
                suggested=suggested,
                defaults=batch_draft_peaks.get(folder) or stored,
                keys={period: f"batch_review_{period.lower()}_{batch_review_version}_{folder}" for period in ("AM", "PM")},
                pcu=lambda label: context.operations._interval_total_pcu(hourly, label),
                render_card=_render_peak_card,
            )
            if choices:
                batch_draft_peaks[folder] = choices
                st.text(f"กำลังตรวจ {selected_label}")
                if batch_review_state(selected_item) == "confirmed":
                    prefix = "ยืนยันแล้ว" if stored == choices else "ร่างยังไม่ยืนยัน รายงานยังใช้"
                    _render_alert(f"{prefix}  ·  AM {stored['AM']}  ·  PM {stored['PM']}",
                                  "success" if stored == choices else "warning")
                if choices != stored and st.button(
                    "ยืนยันแล้วไปไฟล์ถัดไป" if pending_only and pending_count > 1 else "ยืนยันช่วง Peak ของไฟล์นี้",
                    type="primary",
                    disabled=not all(choices.values()),
                    key=f"batch_confirm_peak_review_{batch_review_version}_{folder}",
                ):
                    _confirm_batch_peak_review(folder, choices["AM"], choices["PM"])
                    _sync_batch_workflow_from_state(
                        batch_uploads=batch_uploads,
                        mapping_preset=loaded_batch_preset,
                        movement_code_scheme=batch_mapping_scheme,
                        metadata_rows=st.session_state.get("tmc_batch_file_metadata_table") or [],
                        export_mode=batch_export_mode,
                    )
                    _flash_and_rerun(f"ยืนยัน Peak ของ {selected_item.file_name} แล้ว")
            elif st.button("แก้ช่วงเวลาใน Analyze", key="batch_review_fix_windows"):
                context.operations.set_active_tab("Analyze")
                st.rerun()
            with st.expander("ยกเว้นไฟล์นี้จาก ZIP", expanded=False):
                exclusion_reason = st.text_input("ระบุเหตุผลที่ยกเว้น", key=f"batch_exclusion_reason_{folder}")
                if st.button("ยกเว้นไฟล์นี้", disabled=not exclusion_reason.strip(), key=f"exclude_batch_file_{folder}"):
                    _exclude_batch_file(folder, exclusion_reason.strip())
                    _flash_and_rerun(f"ยกเว้น {selected_item.file_name} จาก ZIP แล้ว")
    else:
        st.session_state.pop("tmc_batch_selected_review_file", None)

    context.operations._render_next_stage_cta(context.operations.WORKFLOW_BATCH_MODE, "Review")
    _render_section_header(
        "ตรวจสอบข้อมูล Batch",
        "ตรวจสอบสถานะรายไฟล์, QC รวม, และรายละเอียด Batch_QC ก่อนนำผลไปใช้ต่อ",
    )
    batch_result = st.session_state.get("tmc_batch_export_result")
    status_frame = _batch_status_frame(batch_analysis, batch_result)
    if batch_export_stale and st.session_state.get("tmc_batch_export_signature"):
        _render_alert("ข้อมูลส่งออกมีการเปลี่ยนแปลง กรุณาสร้าง Batch ZIP ใหม่", "warning")

    with st.expander("สรุปผลและ QC รายไฟล์", expanded=batch_analysis.has_failures):
        counts = _batch_summary_counts(status_frame)
        _render_metric_strip(
            [
                ("วิเคราะห์สำเร็จ", f"{counts['successful_files']:,}/{counts['total_files']:,}", "ไฟล์", ""),
                ("QC ผิดพลาด", f"{counts['QC_errors']:,}", "รายการ", "", "error" if counts["QC_errors"] else "พร้อม"),
                ("QC เตือน", f"{counts['QC_warnings']:,}", "รายการ", "", "warning" if counts["QC_warnings"] else "พร้อม"),
                ("QC ข้อมูล", f"{counts['QC_info']:,}", "รายการ", "", "info" if counts["QC_info"] else "พร้อม"),
            ],
            columns=4,
        )

        _render_section_header("สถานะรายไฟล์", "ตรวจผลวิเคราะห์และช่วง Peak ของแต่ละไฟล์")
        status_display = _batch_status_display_frame(batch_analysis, batch_result)
        status_columns = _existing_columns(
            status_display,
            [
                "ชื่อไฟล์",
                "วันที่สำรวจ",
                "สถานะ",
                "AM กำหนดแล้ว",
                "PM กำหนดแล้ว",
                "PCU รวม",
                "QC ผิดพลาด",
                "QC เตือน",
                "QC ข้อมูล",
                "หมายเหตุ",
            ],
        )
        st.dataframe(status_display[status_columns] if status_columns else status_display, width="stretch", hide_index=True)

        failed = status_frame[status_frame["status"].astype(str) == "failed"]
        if not failed.empty:
            _render_alert("พบไฟล์ที่วิเคราะห์หรือส่งออกไม่สำเร็จ ไฟล์เหล่านี้ไม่ต้องกำหนด Peak", "warning")
            failed_columns = _existing_columns(failed, ["file_name", "output_stem", "status", "notes"])
            failed_display = failed[failed_columns] if failed_columns else failed
            if "status" in failed_display.columns:
                failed_display = failed_display.copy()
                failed_display["status"] = failed_display["status"].map(_display_status_label)
            st.dataframe(failed_display, width="stretch", hide_index=True)

        batch_qc = _batch_qc_rows_for_ui(batch_analysis, batch_result)
        if not batch_qc.empty:
            _render_section_header("Batch_QC", "ตัวอย่างรายการ QC รวมสำหรับตรวจสอบก่อนใช้ผลต่อ")
            batch_qc_display = _batch_qc_preview_display_frame(batch_qc)
            st.dataframe(batch_qc_display.head(25), width="stretch", hide_index=True)
            with st.expander("Batch_QC รายละเอียดทั้งหมด", expanded=False):
                st.dataframe(_qc_display_frame(batch_qc, thai_labels=True), width="stretch", hide_index=True)
        else:
            _render_alert("ยังไม่มีรายการ Batch_QC สำหรับไฟล์ที่วิเคราะห์สำเร็จ", "success")

        with st.expander("สรุป QC รายไฟล์", expanded=False):
            qc_summary_columns = _existing_columns(status_frame, ["file_name", "QC errors", "QC warnings", "QC info"])
            qc_summary = status_frame[qc_summary_columns] if qc_summary_columns else status_frame
            st.dataframe(_format_display_columns(qc_summary), width="stretch", hide_index=True)
        with st.expander("รายละเอียดวิเคราะห์ Batch", expanded=False):
            if batch_analysis:
                st.write(
                    [
                        {
                            "file_name": item.file_name,
                            "detected_sheets": item.detected_sheets,
                            "matched_sheet_count": item.matched_sheet_count,
                            "missing_detected_sheet_count": item.missing_detected_sheet_count,
                            "extra_preset_row_count": item.extra_preset_row_count,
                            "notes": item.notes,
                        }
                        for item in batch_analysis.items
                    ]
                )


def render_batch_export(*, context: WorkflowContext) -> None:
    """Render the Batch Export stage."""
    Path = context.operations.Path
    DEFAULT_TEMPLATE_PATH = context.operations.DEFAULT_TEMPLATE_PATH
    DEFAULT_TEMPLATE_MAP_PATH = context.operations.DEFAULT_TEMPLATE_MAP_PATH
    V2_TEMPLATE_PATH = context.operations.V2_TEMPLATE_PATH
    V2_TEMPLATE_MAP_PATH = context.operations.V2_TEMPLATE_MAP_PATH
    BATCH_CONFIRMED_PEAKS_STATE_KEY = context.operations.BATCH_CONFIRMED_PEAKS_STATE_KEY
    BATCH_EXCEL_TEMPLATE_EXPORT_MODE = context.operations.BATCH_EXCEL_TEMPLATE_EXPORT_MODE
    BATCH_PACKAGE_MIME = context.operations.BATCH_PACKAGE_MIME
    BATCH_SAFE_PNG_EXPORT_MODE = context.operations.BATCH_SAFE_PNG_EXPORT_MODE
    BATCH_V2_TEMPLATE_MODE_UNSUPPORTED_TH = context.operations.BATCH_V2_TEMPLATE_MODE_UNSUPPORTED_TH
    EXPORT_PREFERENCE_ADVANCED = context.operations.EXPORT_PREFERENCE_ADVANCED
    EXPORT_PREFERENCE_STANDARD = context.operations.EXPORT_PREFERENCE_STANDARD
    STANDARD_REPORT_EXPORT_MODE = context.operations.STANDARD_REPORT_EXPORT_MODE
    _apply_standard_batch_export_mode = context.operations._apply_standard_batch_export_mode
    _batch_export_mode_options = context.operations._batch_export_mode_options
    _batch_export_signature = context.operations._batch_export_signature
    _batch_status_display_frame = context.operations._batch_status_display_frame
    _coerce_export_mode = context.operations._coerce_export_mode
    _default_batch_export_mode = context.operations._default_batch_export_mode
    _flash_and_rerun = context.operations._flash_and_rerun
    _is_v2_scheme = context.operations._is_v2_scheme
    _render_action_hint = context.operations._render_action_hint
    _render_alert = context.operations._render_alert
    _render_readiness_checklist = context.operations._render_readiness_checklist
    _render_section_header = context.operations._render_section_header
    _render_status_chip = context.operations._render_status_chip
    _standard_report_decision = context.operations._standard_report_decision
    _use_excel_native_charts_for_export = context.operations._use_excel_native_charts_for_export
    _use_template_layout_for_export = context.operations._use_template_layout_for_export
    application_export_batch_reviewed = context.operations.application_export_batch_reviewed
    apply_batch_export_mode_change = context.operations.apply_batch_export_mode_change
    batch_analysis = context.batch_analysis
    batch_export_left = context.batch_export_left
    batch_export_mode = context.batch_export_mode
    batch_export_options = context.batch_export_options
    batch_export_preference = context.batch_export_preference
    batch_export_right = context.batch_export_right
    batch_export_stale = context.batch_export_stale
    batch_mapping_scheme = context.batch_mapping_scheme
    batch_package_filename = context.operations.batch_package_filename
    batch_preset_name = context.batch_preset_name
    batch_result = context.batch_result
    batch_stale = context.batch_stale
    batch_standard_decision = context.batch_standard_decision
    batch_uploads = context.batch_uploads
    batch_zip_contents_preview = context.operations.batch_zip_contents_preview
    batch_zip_generation_block_reason = context.operations.batch_zip_generation_block_reason
    block_reason = context.block_reason
    column = context.column
    download_buffer = context.operations.download_buffer
    excel_com_status = context.excel_com_status
    export_mode_ready = context.export_mode_ready
    generate_batch = context.generate_batch
    generate_disabled = context.generate_disabled
    mapping_ready = context.mapping_ready
    no_successful_files = context.no_successful_files
    output_stems_valid = context.output_stems_valid
    peak_mode = context.peak_mode
    peak_windows = context.peak_windows
    peaks_ready = context.peaks_ready
    previous_batch_export_mode = context.previous_batch_export_mode
    reviewed_peak_values_complete = context.operations.reviewed_peak_values_complete
    row = context.row
    selected_batch_export_mode = context.selected_batch_export_mode
    selected_pce_factors = context.selected_pce_factors
    set_active_tab = context.operations.set_active_tab
    setup = context.setup
    standard_batch_mode_changed = context.standard_batch_mode_changed
    status_columns = context.status_columns
    status_display = context.status_display
    uploaded_ready = context.uploaded_ready
    v2_batch_template_mode_blocked = context.v2_batch_template_mode_blocked

    _render_section_header("ส่งออก Batch", "ไฟล์ ZIP รวมรายงานรายไฟล์และตารางสรุป batch_summary.xlsx")
    download_slot = st.container()
    batch_export_options = _batch_export_mode_options(excel_com_status, batch_mapping_scheme)
    previous_batch_export_mode = st.session_state.get("tmc_batch_export_mode", batch_export_mode)
    batch_export_preference = st.radio(
        "รูปแบบรายงาน Batch",
        options=[EXPORT_PREFERENCE_STANDARD, EXPORT_PREFERENCE_ADVANCED],
        index=0 if st.session_state.get("tmc_batch_export_preference", EXPORT_PREFERENCE_STANDARD) == EXPORT_PREFERENCE_STANDARD else 1,
        horizontal=True,
        key="tmc_batch_export_preference_control",
        format_func=lambda option: STANDARD_REPORT_TITLE if option == EXPORT_PREFERENCE_STANDARD else "Advanced / Diagnostics",
        help="เลือกรายงานมาตรฐาน หรือเปิดตัวเลือกขั้นสูงเมื่อต้องการตรวจสอบรายละเอียด",
    )
    st.session_state["tmc_batch_export_preference"] = batch_export_preference
    batch_standard_decision = None
    if batch_export_preference == EXPORT_PREFERENCE_STANDARD:
        batch_standard_decision = _standard_report_decision(
            excel_com_status,
            template_compatible=(
                Path(V2_TEMPLATE_PATH).exists() and Path(V2_TEMPLATE_MAP_PATH).exists()
                if _is_v2_scheme(batch_mapping_scheme)
                else Path(DEFAULT_TEMPLATE_PATH).exists() and Path(DEFAULT_TEMPLATE_MAP_PATH).exists()
            ),
        )
        batch_export_mode, standard_batch_mode_changed = _apply_standard_batch_export_mode(
            batch_standard_decision,
            previous_batch_export_mode,
        )
        if standard_batch_mode_changed:
            st.rerun()
        st.info(operator_report_label(batch_export_mode))
        if batch_standard_decision.fallback_notice:
            st.warning(operator_fallback_message(batch_standard_decision.fallback_notice))
    else:
        with st.expander("Advanced export options", expanded=True):
            selected_batch_export_mode = st.radio(
                "Backend",
                options=batch_export_options,
                index=batch_export_options.index(
                    _coerce_export_mode(
                        previous_batch_export_mode,
                        batch_export_options,
                        _default_batch_export_mode(excel_com_status, batch_mapping_scheme),
                    )
                ),
                key="tmc_batch_export_mode_control",
                horizontal=True,
                help="Explicit backend selection is intended for advanced users and diagnostics.",
            )
        if apply_batch_export_mode_change(selected_batch_export_mode, previous_batch_export_mode):
            st.rerun()
        batch_export_mode = selected_batch_export_mode
    batch_analysis = st.session_state.get("tmc_batch_analysis_result")
    batch_result = st.session_state.get("tmc_batch_export_result")
    no_successful_files = not batch_analysis or not batch_analysis.successful_items
    peaks_ready = bool(batch_analysis and batch_analysis.successful_items) and reviewed_peak_values_complete(batch_analysis)
    output_stems_valid = all(str(row.get("output_stem", "")).strip() for row in st.session_state.get("tmc_batch_file_metadata_table") or [])
    v2_batch_template_mode_blocked = False
    export_mode_ready = bool(
        not v2_batch_template_mode_blocked
        and (
            batch_export_mode.startswith(BATCH_SAFE_PNG_EXPORT_MODE)
            or bool(batch_standard_decision and batch_standard_decision.use_ooxml_native_template)
            or excel_com_status.available
            or (_is_v2_scheme(batch_mapping_scheme) and batch_export_mode.startswith(BATCH_EXCEL_TEMPLATE_EXPORT_MODE))
            or not batch_export_mode.startswith(BATCH_EXCEL_TEMPLATE_EXPORT_MODE)
        )
    )
    if batch_stale:
        _render_alert("ข้อมูล Batch มีการเปลี่ยนแปลง กรุณาวิเคราะห์ Batch ใหม่", "warning")
    elif batch_export_stale and st.session_state.get("tmc_batch_export_signature"):
        _render_alert("ข้อมูลส่งออกมีการเปลี่ยนแปลง กรุณาสร้าง Batch ZIP ใหม่", "warning")
    block_reason = batch_zip_generation_block_reason(
        has_successful_files=not no_successful_files,
        peaks_ready=peaks_ready,
        batch_stale=batch_stale,
    )
    generate_disabled = bool(block_reason) or not output_stems_valid or not export_mode_ready
    if not output_stems_valid and not block_reason:
        block_reason = "ตรวจชื่อไฟล์ส่งออกในขั้น Data ก่อนสร้าง ZIP"
    if v2_batch_template_mode_blocked and not block_reason:
        block_reason = BATCH_V2_TEMPLATE_MODE_UNSUPPORTED_TH
    if not export_mode_ready and not block_reason:
        block_reason = "โหมดส่งออกยังไม่พร้อม"
    successes = batch_analysis.successful_items if batch_analysis else []
    excluded = sum(context.operations.batch_review_state(item) == "excluded" for item in successes)
    export_count = len(successes) - excluded
    if excluded:
        st.caption(f"ยกเว้นจาก ZIP {excluded} ไฟล์")
    if batch_analysis and batch_analysis.has_failures:
        st.caption(f"วิเคราะห์ไม่สำเร็จ {len(batch_analysis.items) - len(successes)} ไฟล์ ดูสาเหตุในตารางสรุป")
    if block_reason:
        if not batch_uploads or not output_stems_valid:
            destination, reason = "Data", "ตรวจไฟล์ Excel และชื่อไฟล์ส่งออกในขั้น Data"
        elif not mapping_ready:
            destination, reason = "Mapping", "เลือก Mapping Preset สำหรับทุกไฟล์ก่อนวิเคราะห์"
        elif batch_stale or no_successful_files:
            destination, reason = "Analyze", block_reason
        elif not peaks_ready:
            destination, reason = "Review", "ยืนยัน AM และ PM หรือยกเว้นไฟล์ที่ยังค้างในคิว"
        else:
            destination, reason = None, block_reason
        _render_action_hint(reason)
        if destination and st.button(f"กลับไปขั้น {destination}", key=f"batch_return_to_{destination.lower()}", type="primary"):
            set_active_tab(destination)
            st.rerun()
    has_package = bool(batch_result and not batch_export_stale and not generate_disabled)
    generate_batch = st.button(
        f"สร้าง ZIP ใหม่สำหรับ {export_count} ไฟล์" if has_package else
        f"สร้าง ZIP สำหรับ {export_count} ไฟล์" if export_count else "สร้าง Batch ZIP",
        type="secondary" if has_package else "primary", disabled=generate_disabled, key="generate_batch_zip",
    )
    if generate_batch and batch_analysis and not generate_disabled:
        set_active_tab("Export")
        block_reason = batch_zip_generation_block_reason(
            has_successful_files=bool(batch_analysis.successful_items),
            peaks_ready=bool(batch_analysis.successful_items) and reviewed_peak_values_complete(batch_analysis),
            batch_stale=bool(st.session_state.get("tmc_batch_stale")),
        )
        if block_reason:
            _render_alert(block_reason, "warning")
            st.stop()
        with st.spinner("กำลังสร้าง Batch ZIP..."):
            batch_result = application_export_batch_reviewed(
                batch_analysis,
                setup=setup,
                pce_factors=selected_pce_factors,
                peak_mode=peak_mode,
                peak_windows=peak_windows,
                export_mode=batch_export_mode,
                use_template_report_layout=_use_template_layout_for_export(batch_export_mode),
                use_excel_com_native_charts=(
                    False if batch_standard_decision else _use_excel_native_charts_for_export(batch_export_mode, excel_com_status)
                ),
                use_ooxml_native_template=bool(batch_standard_decision and batch_standard_decision.use_ooxml_native_template),
                export_mode_requested=STANDARD_REPORT_EXPORT_MODE if batch_standard_decision else None,
                export_fallback_notice=batch_standard_decision.fallback_notice if batch_standard_decision else "",
        )
        st.session_state["tmc_batch_export_result"] = batch_result
        st.session_state["tmc_batch_export_stale"] = False
        st.session_state["tmc_batch_export_signature"] = _batch_export_signature(
            metadata_rows=st.session_state.get("tmc_batch_file_metadata_table") or [],
            shared_setup=setup,
            export_mode=batch_export_mode,
            confirmed_peaks=st.session_state.get(BATCH_CONFIRMED_PEAKS_STATE_KEY) or {},
        )
        set_active_tab("Export")
        _flash_and_rerun("สร้าง Batch ZIP เสร็จแล้ว")

    batch_export_left, batch_export_right = st.columns([0.95, 1.05])
    with batch_export_left:
        with st.container(border=True):
            _render_section_header("รูปแบบรายงาน", "รูปแบบที่จะได้รับจากการส่งออก Batch")
            v2_template = batch_mapping_scheme == "approach_movement"
            _render_status_chip(
                V2_TEMPLATE_TITLE if v2_template else operator_report_label(batch_export_mode),
                "success" if export_mode_ready else "warning",
            )
            if v2_template:
                st.caption(V2_TEMPLATE_DESCRIPTION)
            elif batch_export_mode.startswith(BATCH_EXCEL_TEMPLATE_EXPORT_MODE):
                st.caption(STANDARD_REPORT_DESCRIPTION)
            else:
                st.caption(SAFE_PNG_DESCRIPTION)
            if batch_export_mode.startswith(BATCH_EXCEL_TEMPLATE_EXPORT_MODE) and len(batch_uploads or []) > 10:
                _render_alert("มีไฟล์มากกว่า 10 ไฟล์ การสร้างรายงานมาตรฐานอาจใช้เวลานานขึ้น", "warning")
            with st.expander("Advanced / Diagnostics", expanded=False):
                st.write({
                    "requested": STANDARD_REPORT_EXPORT_MODE if batch_standard_decision else batch_export_mode,
                    "used": batch_export_mode,
                    "fallback": getattr(batch_standard_decision, "fallback_notice", "") if batch_standard_decision else "",
                    "excel_com_available": bool(excel_com_status.available),
                    "excel_version": excel_com_status.version,
                    "excel_com_reason": excel_com_status.reason,
                    "excel_com_detail": excel_com_status.detail,
                })

    with batch_export_right:
        with st.container(border=True):
            _render_section_header("ความพร้อม Batch", "ตรวจเงื่อนไขก่อนสร้าง Batch ZIP")
            _render_readiness_checklist(
                [
                    ("อัปโหลดไฟล์แล้ว", uploaded_ready, f"{len(batch_uploads or []):,} ไฟล์" if uploaded_ready else "ยังไม่มีไฟล์"),
                    ("Mapping Preset พร้อม", mapping_ready, "ใช้ Preset เดียวกันทุกไฟล์"),
                    ("Batch Analysis วิเคราะห์แล้ว", bool(batch_analysis and not batch_stale), ""),
                    ("กำหนด Peak ของไฟล์ที่สำเร็จแล้ว", peaks_ready, ""),
                    ("ชื่อไฟล์ส่งออกพร้อม", output_stems_valid, "ใช้เป็นชื่อโฟลเดอร์และชื่อรายงาน"),
                ]
            )
    with st.expander("ตัวอย่างไฟล์ใน Batch ZIP", expanded=False):
        st.code(
            "\n".join(
                [
                    "batch_summary.xlsx",
                    "…/<ชื่อไฟล์>_report.xlsx",
                    "…/<ชื่อไฟล์>_export_summary.txt",
                    "…/<ชื่อไฟล์>_session.tmcproj.json",
                    "…/<ชื่อไฟล์>.mapping.json",
                    "…/charts/",
                ]
            ),
            language="text",
        )
        st.caption("Batch ZIP ไม่รวม raw input Excel files และไม่รวม local file paths")
    if has_package:
        fallback_rows = [
            row for row in batch_result.summary_rows
            if row.export_mode_requested == STANDARD_REPORT_EXPORT_MODE
            and row.export_mode_used == BATCH_SAFE_PNG_EXPORT_MODE
            and row.export_status == "success"
        ]
        if fallback_rows:
            reason = next((row.notes for row in fallback_rows if "Confirmed Peak interval is not representable" in row.notes), fallback_rows[0].notes)
            st.warning(operator_fallback_message(reason))
        _render_section_header("สถานะส่งออกรายไฟล์", "ผลการสร้างรายงานใน Batch ล่าสุด")
        status_display = _batch_status_display_frame(batch_analysis, batch_result)
        status_columns = [
            column
            for column in ["ชื่อไฟล์", "ชื่อส่งออก", "สถานะส่งออก", "โหมดส่งออกที่ใช้", "หมายเหตุ"]
            if column in status_display.columns
        ]
        st.dataframe(status_display[status_columns] if status_columns else status_display, width="stretch", hide_index=True)
        with st.expander("ตัวอย่างไฟล์ใน Batch ZIP ล่าสุด", expanded=False):
            st.code("\n".join(batch_zip_contents_preview(batch_result.summary_rows)), language="text")
            st.caption("Batch ZIP ไม่รวม raw input Excel files และไม่รวม local file paths")
        download_slot.download_button(
            "ดาวน์โหลด Batch ZIP",
            data=download_buffer(batch_result.package_bytes),
            file_name=batch_package_filename(st.session_state.get("tmc_batch_preset_name") or batch_preset_name or "tmc_batch"),
            mime=BATCH_PACKAGE_MIME,
            key="download_batch_zip",
            type="primary",
        )
