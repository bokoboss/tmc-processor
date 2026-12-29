"""Test helpers for the authored Excel templates."""

import warnings

from openpyxl import load_workbook
import pytest

from tmc_processor.exporter import export_workbook


_UNSUPPORTED_SHAPES = (
    r"^DrawingML support is incomplete and limited to charts and images only\. "
    r"Shapes and drawings will be lost\.$"
)


def load_template_layout(path):
    """Inspect merges, styles and print settings. Never save this workbook."""
    # These properties require the full reader. Drawing fidelity is checked on the ZIP parts.
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", _UNSUPPORTED_SHAPES, UserWarning, r"^openpyxl\.reader\.drawings$")
        return load_workbook(path, data_only=False)


def export_legacy_template(*args, **kwargs):
    """The legacy openpyxl writer drops shapes and must warn its caller."""
    assert kwargs["use_template_report_layout"] and not kwargs.get("use_ooxml_native_template")
    with pytest.warns(UserWarning, match=_UNSUPPORTED_SHAPES):
        return export_workbook(*args, **kwargs)
