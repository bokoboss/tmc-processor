"""Admission limits before any workbook is opened by the analysis engine."""
from __future__ import annotations

import json
import math
import re
from io import BytesIO
from pathlib import PureWindowsPath
from zipfile import BadZipFile, ZipFile

from defusedxml import ElementTree as ET
from defusedxml.common import DefusedXmlException

MB = 1024 * 1024
MAX_FILES = 24
MAX_FILE = 24 * MB
MAX_TOTAL = 96 * MB
MAX_CONFIG = 2 * MB
MAX_EXPANDED = 96 * MB
MAX_BATCH_EXPANDED = 256 * MB
MAX_DOWNLOADS = 256 * MB


class InputError(ValueError):
    """Safe error text suitable for presentation to the owner."""


def filename(value: str) -> str:
    name = PureWindowsPath(value).name.strip()
    if not name or len(name) > 200 or re.search(r'[\x00-\x1f<>:"/\\|?*]', name):
        raise InputError("ชื่อไฟล์ไม่ถูกต้องหรือยาวเกิน 200 ตัวอักษร")
    return name


def read_json(raw: bytes) -> dict:
    """Allow plain, bounded JSON only. Avoid implicit nonfinite values."""
    def validate(value, depth=0):
        if depth > 16:
            raise InputError("โครงสร้างข้อมูลซับซ้อนเกินไป")
        if isinstance(value, dict):
            for k, v in value.items():
                validate(k, depth + 1)
                validate(v, depth + 1)
        elif isinstance(value, list):
            for v in value:
                validate(v, depth + 1)
        elif isinstance(value, str):
            if len(value) > 8192 or re.search(r'[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff]', value):
                raise InputError("ข้อความยาวเกินไปหรือมีอักขระที่ใช้ไม่ได้")
        elif isinstance(value, (float, int)) and (not math.isfinite(value) or abs(value) > 1e15):
            raise InputError("ค่าตัวเลขอยู่นอกช่วง")

    if len(raw) > MAX_CONFIG:
        raise InputError("ไฟล์ตั้งค่ามีขนาดเกิน 2 MB")
    try:
        obj = json.loads(raw.decode("utf-8-sig"))
        if not isinstance(obj, dict):
            raise ValueError()
        validate(obj)
        return obj
    except InputError:
        raise
    except (RecursionError, OverflowError, ValueError) as err:
        raise InputError("ไม่สามารถอ่านข้อมูล JSON ได้") from err


def _sheet_bounds(source) -> int:
    """Reject sparse workbooks which would inflate into a huge pandas table."""
    max_row = max_col = 0
    for _, element in ET.iterparse(source, events=("end",), forbid_dtd=True):
        if element.tag.endswith("}c"):
            match = re.fullmatch(r"([A-Z]{1,3})([0-9]{1,7})", element.get("r", ""))
            if match:
                width = 0
                for ch in match[1]:
                    width = 26 * width + ord(ch) - 64
                max_col = max(max_col, width)
                max_row = max(max_row, int(match[2]))
                if max_row * max_col > 1_500_000 or max_row > 100_000:
                    raise InputError("ชีตมีช่วงข้อมูลใหญ่เกินไป กรุณาตัดแถวหรือคอลัมน์ว่างท้ายชีต")
        element.clear()
    return max_row * max_col


def check_file(name: str, data: bytes, *, restore: bool = False) -> int:
    """Return estimated expanded bytes, without extracting members to disk."""
    if not data or len(data) > MAX_FILE:
        raise InputError("ไฟล์ว่างหรือมีขนาดเกิน 24 MB")
    suffix = PureWindowsPath(name).suffix.lower()
    if restore and suffix == ".json":
        read_json(data)
        return len(data)
    if not restore and suffix == ".xls" and data.startswith(b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"):
        return len(data)
    if suffix not in (".xlsx", ".xlsm"):
        raise InputError("กรุณาเลือกไฟล์ Excel หรือไฟล์ตั้งค่าที่รองรับ")
    try:
        with ZipFile(BytesIO(data)) as archive:
            parts = archive.infolist()
            names = set(archive.namelist())
            if not {"[Content_Types].xml", "xl/workbook.xml"} <= names or len(parts) != len(names):
                raise InputError("โครงสร้างไฟล์ Excel ไม่ถูกต้อง")
            size = sum(p.file_size for p in parts)
            if len(parts) > 2000 or size > MAX_EXPANDED or any(
                p.file_size > 32 * MB or p.flag_bits & 1 for p in parts
            ):
                raise InputError("ไฟล์ Excel ขยายแล้วมีขนาดใหญ่เกินไปหรือมีรหัสผ่าน")
            sheets = sorted(n for n in names if re.fullmatch("xl/worksheets/[^/]+[.]xml", n))
            if len(sheets) > 160:
                raise InputError("ไฟล์มีเกิน 160 ชีต")
            cells = 0
            for path in sheets:
                with archive.open(path) as part:
                    cells += _sheet_bounds(part)
                if cells > 3_000_000:
                    raise InputError("พื้นที่ข้อมูลรวมใหญ่เกินไป")
            return size
    except (BadZipFile, RuntimeError, DefusedXmlException, ET.ParseError, EOFError) as err:
        raise InputError("อ่านไฟล์ Excel ไม่ได้ กรุณาตรวจสอบไฟล์หรือลบการป้องกันด้วยรหัสผ่าน") from err
