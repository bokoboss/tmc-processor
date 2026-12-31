"""Small SVG drawing primitives for the fixed-size print layouts."""

from __future__ import annotations

import math
import re
from contextlib import contextmanager
from decimal import Decimal, ROUND_HALF_UP
from functools import lru_cache
from html import escape
from pathlib import Path

from PIL import ImageFont

FONTS = Path(__file__).resolve().parents[1] / "fonts"
WHITE = "#ffffff"
INK = "#102d46"
SUB = "#47637a"
BLUE = "#075f94"
GOLD = "#96662a"
MID = "#527ba2"
PALE = "#e8f0f6"
LINE = "#b8cbd7"
ORANGE = "#b1480a"
SIDE = {"N": "#195785", "E": "#a44822", "S": "#236671", "W": "#6c5582"}
ACCENT = {"AM": "#285188", "PM": GOLD, "": INK}
WASH = {"AM": "#e7eff9", "PM": "#faf0dc", "": WHITE}
CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]")


def clean(value) -> str:
    return CONTROL.sub("", str(value))


def number(value) -> str:
    if value is None or not math.isfinite(value):
        return "—"
    rounded = Decimal(str(value)).to_integral_value(rounding=ROUND_HALF_UP)
    if not rounded and value > 0:
        return "<1"
    return f"{rounded:,}"


@lru_cache(maxsize=2)
def _font(bold):
    variant = "Bold" if bold else "Regular"
    return ImageFont.truetype(str(FONTS / f"Sarabun-{variant}.ttf"), 100, layout_engine=ImageFont.Layout.BASIC)


@lru_cache(maxsize=500)
def _glyph(ch, bold):
    return _font(bold).getlength(ch) / 100


class Art:
    """Only trusted drawing controls reach SVG attributes. External text is escaped."""

    def __init__(self, width, height):
        self.width = width
        self.height = height
        self.parts = []
        self.rect(0, 0, width, height, WHITE)

    @contextmanager
    def group(self, x=0, y=0, rotate=0, scale=1):
        self.parts.append(f'<g transform="translate({x} {y}) rotate({rotate}) scale({scale})">')
        yield
        self.parts.append("</g>")

    def text(self, x, y, label, size=17, bold=False, color=INK, align="start", width=None):
        value = " ".join(clean(label).split())
        if not value:
            return
        # The nominal advance is a conservative upper bound on shaped text.
        # Preserve the baseline and shrink long road names within their columns.
        scale = 1.0
        if width:
            advance = sum(_glyph(c, bool(bold)) for c in value) * size
            if advance > width:
                scale = width / advance
        self.parts.append(
            f'<text transform="translate({x} {y}) scale({scale:.5f} 1)" text-anchor="{align}" '
            f'fill="{color}" font-size="{size}" font-weight="{700 if bold else 400}">'
            f'{escape(value)}</text>'
        )

    def rect(self, x, y, w, h, fill, radius=0):
        if w > 0 and h > 0:
            self.parts.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{fill}" rx="{radius}"/>')

    def line(self, x, y, x2, y2, color=LINE, width=1, dash=None):
        self.path(f"M{x} {y} L{x2} {y2}", color, width, dash=dash)

    def circle(self, x, y, r, fill):
        self.parts.append(f'<circle cx="{x}" cy="{y}" r="{r}" fill="{fill}"/>')

    def path(self, d, color="none", width=1, fill="none", dash=None):
        dashed = f' stroke-dasharray="{dash}"' if dash else ""
        self.parts.append(
            f'<path d="{d}" stroke="{color}" stroke-width="{width}" stroke-linejoin="round" '
            f'fill="{fill}"{dashed}/>'
        )

    def title(self, w, name, subtitle=""):
        self.rect(0, 2, 6, 24, BLUE)
        self.text(18, 22, name, 22, True, width=w * 0.56)
        self.text(w, 21, subtitle, 16.5, False, SUB, "end", w * 0.4)

    def badge(self, x, y, label, r=11, rotate=0):
        with self.group(x, y, rotate):
            if label == "F":
                self.rect(-r, -r, 2 * r, 2 * r, ORANGE, 2)
            else:
                self.circle(0, 0, r, BLUE if label == "M" else INK)
            self.text(0, r * 0.47, label, r * 1.4, True, WHITE, "middle")

    def svg(self) -> str:
        return (
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {self.width} {self.height}" '
            f'width="{self.width}" height="{self.height}" font-family="Sarabun">'
            '<defs><pattern id="median" width="6" height="6" patternUnits="userSpaceOnUse" '
            'patternTransform="rotate(35)"><rect width="6" height="6" fill="#f8fcfa"/>'
            '<path d="M1 0 V6" stroke="#92aaa2" stroke-width="2"/></pattern></defs>'
            + "".join(self.parts) + "</svg>"
        )

    def png(self, width: int) -> bytes:
        from resvg_py import svg_to_bytes

        return svg_to_bytes(
            svg_string=self.svg(), width=width, skip_system_fonts=True, font_dirs=[str(FONTS)],
            font_family="Sarabun", background=WHITE,
        )
