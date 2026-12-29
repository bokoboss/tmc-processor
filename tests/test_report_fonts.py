"""Check the Thai glyphs and font files actually used by the PNG renderer."""

from pathlib import Path

import matplotlib as mpl
from matplotlib.backends.backend_agg import RendererAgg
from matplotlib.figure import Figure
from matplotlib.ft2font import FT2Font
from matplotlib.patches import Rectangle
import pandas as pd
import pytest

from tmc_processor.charts import hourly_pcu_chart_png, report_chart_pngs
from tmc_processor.diagram import generate_four_leg_tmc_diagram


FONTS = Path(__file__).resolve().parents[1] / "src/tmc_processor/fonts"


@pytest.mark.parametrize("weight", ["Regular", "Bold"])
def test_packaged_font_covers_thai_and_mixed_report_text(weight):
    font = FT2Font(str(FONTS / f"Sarabun-{weight}.ttf"))
    # The unassigned code points U+0E3B to U+0E3E are not Thai letters.
    required = set(range(0x0E01, 0x0E3B)) | set(range(0x0E3F, 0x0E5C))
    required.update(map(ord, "AM PM Peak 07:00–08:00 (PCU/ชม.) 12.5%"))
    assert not required.difference(font.get_charmap())


def test_thai_labels_reach_renderer_with_packaged_fonts(monkeypatch, tmp_path):
    drawn = {}
    draw_text = RendererAgg.draw_text

    def record_text(self, gc, x, y, s, prop, *args, **kwargs):
        if any("\u0e01" <= char <= "\u0e5b" for char in s):
            drawn[s] = prop.get_file()
        return draw_text(self, gc, x, y, s, prop, *args, **kwargs)

    monkeypatch.setattr(RendererAgg, "draw_text", record_text)
    hourly = pd.DataFrame({"เวลา": ["07:00-08:00", "08:00-09:00"], "Total": [80, 125]})
    vehicles = pd.DataFrame({"ประเภทยานพาหนะ": ["รถตู้"], "จำนวนคัน": [20], "สัดส่วน (%)": [1.0]})
    title = "แยกน้ำพุ ทางขึ้นสะพาน ๑๒"
    keys = ("font.family", "font.sans-serif", "axes.unicode_minus")
    before = {key: mpl.rcParams[key] for key in keys}
    charts = report_chart_pngs(hourly, vehicles, tmp_path, setup={"tmc_title": title})
    diagram = generate_four_leg_tmc_diagram(
        hourly, pd.DataFrame(), {"north_road": "ถนนศรีอยุธยา"}, tmp_path / "diagram.png"
    )

    for key, png in charts.items():
        assert (tmp_path / f"{key}_chart.png").read_bytes() == png
    assert (tmp_path / "diagram.png").read_bytes() == diagram
    for label in ["เวลา", "ปริมาณจราจร (PCU/ชม.)", "รถตู้", "สัดส่วน (%)", "ถนนศรีอยุธยา"]:
        assert drawn[label] == str(FONTS / "Sarabun-Regular.ttf")
    for label in [title, "ปริมาณจราจรรายชั่วโมง (PCU)", "สัดส่วนประเภทยานพาหนะ"]:
        assert drawn[label] == str(FONTS / "Sarabun-Bold.ttf")
    assert {key: mpl.rcParams[key] for key in keys} == before


def test_peak_values_and_thai_road_names_are_clear_of_other_labels(monkeypatch):
    # Measure real text and table bounds on the renderer used by savefig.
    bounds = {}
    tables = []
    draw = Figure.draw

    def record_bounds(self, renderer):
        draw(self, renderer)
        ax = self.axes[0]
        bounds.update({t.get_text(): t.get_window_extent(renderer) for t in ax.texts})
        tables[:] = [p.get_window_extent(renderer) for p in ax.patches if isinstance(p, Rectangle)]

    monkeypatch.setattr(Figure, "draw", record_bounds)
    hourly = pd.DataFrame({"เวลา": ["08:00-09:00", "17:00-18:00"], "Total": [2981, 3153]})
    setup = {"am_peak_start": "08:00", "am_peak_end": "09:00", "pm_peak_start": "17:00", "pm_peak_end": "18:00"}
    hourly_pcu_chart_png(hourly, setup=setup)
    assert bounds["AM Peak"].y0 > bounds["2,981"].y1
    assert bounds["PM Peak"].y0 > bounds["3,153"].y1

    roads = {
        "north_road": "ถนนศรีอยุธยา", "south_road": "ถนนพญาไท",
        "west_road": "ถนนเพชรบุรี", "east_road": "ถนนสุขุมวิท",
    }
    generate_four_leg_tmc_diagram(hourly, pd.DataFrame(), roads)
    assert tables
    for road in roads.values():
        assert not any(bounds[road].overlaps(table) for table in tables)
