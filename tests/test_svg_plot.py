"""Tests of the standard-library SVG charts (DEV-008, AC-12)."""

import math
import xml.etree.ElementTree as ET

import pytest

from experiments.svg_plot import SYNTHETIC_NOTE, BarGroup, Series, bar_chart, line_chart, write_svg

SVG = "{http://www.w3.org/2000/svg}"


def parse(text: str) -> ET.Element:
    return ET.fromstring(text)


def texts(root: ET.Element) -> list[str]:
    return [element.text or "" for element in root.iter(f"{SVG}text")]


def test_line_chart_is_well_formed_with_title_note_and_legend() -> None:
    series = [
        Series("learner", [(0.0, 1.0), (25.0, 2.0), (50.0, 3.5)], band=[(0.0, 0.5, 1.5), (25.0, 1.5, 2.5), (50.0, 3.0, 4.0)]),
        Series("baseline", [(0.0, 2.0), (50.0, 2.0)], dashed=True),
    ]
    root = parse(line_chart("Return", "episodes", "return", series))
    assert root.tag == f"{SVG}svg"
    title = root.find(f"{SVG}title")
    assert title is not None
    assert title.text == "Return"
    assert SYNTHETIC_NOTE in texts(root)
    assert {"learner", "baseline"} <= set(texts(root))
    assert len(list(root.iter(f"{SVG}polyline"))) == 2 and len(list(root.iter(f"{SVG}polygon"))) == 1


def test_special_characters_in_titles_and_names_are_escaped() -> None:
    text = line_chart("A & B < C", "x & y", "<y>", [Series("a<b & c", [(0.0, 1.0), (1.0, 2.0)])])
    root = parse(text)  # would raise ParseError if anything were unescaped
    title = root.find(f"{SVG}title")
    assert title is not None
    assert title.text == "A & B < C"
    assert "a<b & c" in texts(root)
    assert "<y>" not in text.replace("&lt;y&gt;", "")


def test_non_finite_and_missing_values_are_skipped_and_never_written() -> None:
    series = [Series("s", [(0.0, 1.0), (1.0, math.nan), (2.0, math.inf), (3.0, 2.0), (math.nan, 5.0)],
                     band=[(0.0, 0.5, 1.5), (1.0, math.nan, 2.0), (3.0, 1.0, 3.0)])]  # fmt: skip
    text = line_chart("Chart", "x", "y", series)
    parse(text)
    lowered = text.lower()
    assert "nan" not in lowered and "inf" not in lowered
    bars = bar_chart("Bars", "y", ["a", "b", "c"],
                     [BarGroup("g", [1.0, None, math.nan], [(0.5, 1.5), None, (math.nan, math.inf)])])  # fmt: skip
    parse(bars)
    assert "nan" not in bars.lower() and "inf" not in bars.lower()


@pytest.mark.parametrize(
    "series",
    [
        [],
        [Series("empty", [])],
        [Series("one point", [(1.0, 1.0)])],
        [Series("constant", [(0.0, 3.0), (1.0, 3.0), (2.0, 3.0)])],
        [Series("same x", [(1.0, 1.0), (1.0, 2.0)])],
        [Series("only bad", [(0.0, math.nan)])],
    ],
)
def test_empty_and_constant_series_do_not_raise(series: list[Series]) -> None:
    text = line_chart("Edge", "x", "y", series)
    assert SYNTHETIC_NOTE in texts(parse(text))
    assert "nan" not in text.lower() and "inf" not in text.lower()


def test_bar_chart_structure() -> None:
    groups = [BarGroup("m1", [1.0, 2.0], [(0.8, 1.2), (1.5, 2.5)]), BarGroup("m2", [0.5, None])]
    root = parse(bar_chart("Final", "completion", ["p1", "p2"], groups))
    assert SYNTHETIC_NOTE in texts(root)
    assert {"p1", "p2", "m1", "m2"} <= set(texts(root))
    bars = [e for e in root.iter(f"{SVG}rect") if e.get("fill") not in ("white", "none")]
    assert len(bars) == 3  # the None value has no bar
    parse(bar_chart("Empty", "y", [], []))
    parse(bar_chart("All constant", "y", ["a"], [BarGroup("g", [0.0])]))


def test_negative_bars_and_a_custom_note() -> None:
    root = parse(bar_chart("Neg", "y", ["a"], [BarGroup("g", [-2.0], [(-3.0, -1.0)])], note="custom note"))
    assert "custom note" in texts(root)


def test_output_is_deterministic() -> None:
    series = [Series("a", [(0.0, 1.0), (1.0, 2.0)], band=[(0.0, 0.5, 1.5), (1.0, 1.5, 2.5)])]
    assert line_chart("t", "x", "y", series) == line_chart("t", "x", "y", series)


def test_write_svg_is_utf8_with_unix_newlines(tmp_path) -> None:
    path = tmp_path / "chart.svg"
    write_svg(path, line_chart("café", "x", "y", [Series("a", [(0.0, 1.0), (1.0, 2.0)])]))
    raw = path.read_bytes()
    assert b"\r" not in raw
    assert "café" in raw.decode("utf-8")
    ET.parse(path)
