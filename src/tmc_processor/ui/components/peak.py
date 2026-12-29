"""Peak evidence display; Peak selection/calculation remains in domain code."""

from __future__ import annotations

from html import escape

import streamlit as st

from tmc_processor.time_utils import peak_options_by_window, time_to_minutes


def render_peak_card(title: str, period_label: str, pcu: str, source: str) -> None:
    confirmed = source == "user_confirmed"
    kind = "tmc-peak-confirmed" if confirmed else "tmc-peak-suggested"
    badge = "ยืนยันแล้ว" if confirmed else "ระบบแนะนำ"
    pcu_text = f"{pcu} PCU" if pcu else "No PCU value"
    st.markdown(
        f'<div class="tmc-card tmc-peak-card {kind}">'
        f'<div class="tmc-peak-topline"><div class="tmc-card-label">{escape(title)}</div>'
        f'<div class="tmc-peak-badge">{badge}</div></div>'
        f'<div class="tmc-peak-time">{escape(period_label or "No period")}</div>'
        f'<div class="tmc-peak-pcu">{escape(pcu_text)}</div></div>',
        unsafe_allow_html=True,
    )


def render_search_windows() -> None:
    """Use the Analyze widget keys already hydrated from the current setup."""
    columns = st.columns(4)
    for index, period in enumerate(("AM", "PM")):
        columns[2 * index].time_input(f"เริ่มช่วง {period}", step=900, key=f"{period.lower()}_peak_window_start_input")
        columns[2 * index + 1].time_input(f"สิ้นสุดช่วง {period}", step=900, key=f"{period.lower()}_peak_window_end_input")
    st.caption("Peak Hour ใช้ช่วงเต็มชั่วโมง เช่น 08:00–09:00 รวมข้อมูล 15 นาที 4 ช่วง ภายในกรอบ AM/PM")


def check_search_windows(windows: dict[str, tuple[str, str]]) -> bool:
    """Explain why an Analyze window cannot contain even one fixed hour."""
    invalid = []
    for period, window in windows.items():
        start, end = map(time_to_minutes, window)
        if start is None or end is None or (start + 59) // 60 >= end // 60:
            invalid.append(period)
    if invalid:
        st.warning(f"ปรับช่วง {' และ '.join(invalid)} ให้มีเวลาเต็มชั่วโมงอย่างน้อยหนึ่งช่วง เช่น 08:00–09:00")
    return not invalid


def render_peak_selectors(*, labels, windows, suggested, defaults, keys, pcu, render_card) -> dict[str, str]:
    """Use the same available hours, window labels and restore order in both workflows."""
    options = peak_options_by_window(labels, windows)
    missing = [period for period, values in options.items() if not values]
    if missing:
        st.warning(f"ไม่มีข้อมูลเต็มชั่วโมงในช่วง {' และ '.join(missing)} ให้กลับไปปรับเวลาในขั้น Analyze แล้ววิเคราะห์ใหม่")
        return {}

    st.caption("แสดง PCU รายชั่วโมงแบบปัดเป็นจำนวนเต็ม · เปลี่ยนกรอบค้นหาได้ในขั้น Analyze")
    selected = {}
    for period, column in zip(("AM", "PM"), st.columns(2), strict=True):
        choices = options[period]
        preferred = next((label for label in (defaults.get(period), suggested.get(period)) if label in choices), None)
        key = keys[period]
        if key in st.session_state and st.session_state[key] not in choices:
            del st.session_state[key]
        with column:
            start, end = windows[period]
            label = suggested.get(period)
            if label in choices:
                render_card(f"{period} Peak", label, pcu(label), "auto_suggested")
            selected[period] = st.selectbox(
                f"ช่วงที่กำหนด {period} · {start}–{end}",
                choices,
                index=choices.index(preferred) if preferred else None,
                placeholder="เลือกช่วงเวลา",
                key=key,
            )
    return selected
