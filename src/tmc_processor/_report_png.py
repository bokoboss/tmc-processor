"""Render report figures with package-local fonts, independent of the host."""

from io import BytesIO
from pathlib import Path

from matplotlib.figure import Figure
from matplotlib.text import Text


_FONTS = Path(__file__).resolve().with_name("fonts")
_REGULAR = str(_FONTS / "Sarabun-Regular.ttf")
_BOLD = str(_FONTS / "Sarabun-Bold.ttf")


def write_report_png(fig: Figure, output_path: str | Path | None = None, **layout) -> bytes:
    """Use the same typefaces for measuring and drawing, including axis ticks."""
    for text in fig.findobj(Text):
        # Copy the properties so parallel Streamlit sessions never change a
        # shared font configuration. A file path also bypasses system font lookup.
        font = text.get_fontproperties().copy()
        font.set_file(_BOLD if font.get_weight() in ("bold", 700) else _REGULAR)
        text.set_fontproperties(font)

    fig.tight_layout(**layout)
    buffer = BytesIO()
    fig.savefig(buffer, format="png", dpi=180, bbox_inches="tight", facecolor="white")
    png = buffer.getvalue()
    if output_path is not None:
        Path(output_path).write_bytes(png)
    return png
