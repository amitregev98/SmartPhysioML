"""Minimal SVG charts with the standard library only (DEV-008).

No NumPy, no backend import, no matplotlib: plotting is isolated from the RL core. The
functions are pure and return SVG text; `write_svg` writes it (UTF-8, `\\n` line endings).
Output is deterministic: coordinates use fixed decimals and the palette is fixed.

Rules: the root is `<svg xmlns="http://www.w3.org/2000/svg">` with a `<title>`; every text is
escaped; None, NaN and infinite values are skipped (never written); an empty or constant range
is padded; every chart carries the footer note "SYNTHETIC - simulation only - not clinical".
"""

import math
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import TypeGuard
from xml.sax.saxutils import escape

SYNTHETIC_NOTE = "SYNTHETIC - simulation only - not clinical"
PALETTE = (
    "#1f77b4", "#d62728", "#2ca02c", "#ff7f0e", "#9467bd",
    "#8c564b", "#e377c2", "#7f7f7f", "#bcbd22", "#17becf",
)  # fmt: skip
SVG_NAMESPACE = "http://www.w3.org/2000/svg"

_LEFT, _RIGHT, _TOP, _BOTTOM = 70, 190, 50, 70  # margins in pixels (the right one holds the legend)
_TICKS = 5


@dataclass(frozen=True)
class Series:
    """A line: `points` are (x, y); `band` is (x, low, high) triples drawn as a shaded area."""

    name: str
    points: Sequence[tuple[float, float]]
    band: Sequence[tuple[float, float, float]] = ()
    dashed: bool = False


@dataclass(frozen=True)
class BarGroup:
    """One bar per category; `intervals` are optional (low, high) error bars, one per value."""

    name: str
    values: Sequence[float | None]
    intervals: Sequence[tuple[float, float] | None] = ()


def _finite(value: object) -> TypeGuard[float]:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _num(value: float) -> str:
    """Coordinate text with fixed decimals (deterministic)."""
    return f"{value:.2f}"


def _tick_text(value: float) -> str:
    return f"{value:.3g}"


def _padded_range(values: Sequence[float], *, include_zero: bool = False) -> tuple[float, float]:
    """(low, high) of the values; padded when empty or constant so the scale never collapses."""
    if include_zero:
        values = [*values, 0.0]
    if not values:
        return (0.0, 1.0)
    low, high = min(values), max(values)
    if high - low < 1e-12:
        pad = abs(low) * 0.1 if low != 0 else 1.0
        return (low - pad, high + pad)
    return (low, high)


def _ticks(low: float, high: float) -> list[float]:
    return [low + (high - low) * i / _TICKS for i in range(_TICKS + 1)]


def _frame(title: str, note: str, width: int, height: int) -> list[str]:
    return [
        f'<svg xmlns="{SVG_NAMESPACE}" width="{width}" height="{height}" viewBox="0 0 {width} {height}" '
        'font-family="sans-serif" font-size="12">',
        f"<title>{escape(title)}</title>",
        f'<rect x="0" y="0" width="{width}" height="{height}" fill="white"/>',
        f'<text x="{_num(width / 2)}" y="24" text-anchor="middle" font-size="15" font-weight="bold">{escape(title)}</text>',
        f'<text x="{_num(_LEFT)}" y="{height - 10}" font-size="11" fill="#b00000">{escape(note)}</text>',
    ]


def _axes(
    x_label: str, y_label: str, width: int, height: int, x_range: tuple[float, float], y_range: tuple[float, float],
    *, x_ticks: bool = True,
) -> list[str]:  # fmt: skip
    """Axis lines, grid, tick labels and axis titles for a plot area."""
    left, right, top, bottom = _LEFT, width - _RIGHT, _TOP, height - _BOTTOM
    parts = [f'<rect x="{left}" y="{top}" width="{right - left}" height="{bottom - top}" fill="none" stroke="#444"/>']
    for value in _ticks(*y_range):
        y = bottom - (value - y_range[0]) / (y_range[1] - y_range[0]) * (bottom - top)
        parts.append(f'<line x1="{left}" y1="{_num(y)}" x2="{right}" y2="{_num(y)}" stroke="#ddd"/>')
        parts.append(f'<text x="{left - 6}" y="{_num(y + 4)}" text-anchor="end">{escape(_tick_text(value))}</text>')
    if x_ticks:
        for value in _ticks(*x_range):
            x = left + (value - x_range[0]) / (x_range[1] - x_range[0]) * (right - left)
            parts.append(f'<line x1="{_num(x)}" y1="{top}" x2="{_num(x)}" y2="{bottom}" stroke="#eee"/>')
            parts.append(f'<text x="{_num(x)}" y="{bottom + 16}" text-anchor="middle">{escape(_tick_text(value))}</text>')
    parts.append(f'<text x="{_num((left + right) / 2)}" y="{bottom + 36}" text-anchor="middle">{escape(x_label)}</text>')
    parts.append(
        f'<text x="16" y="{_num((top + bottom) / 2)}" text-anchor="middle" '
        f'transform="rotate(-90 16 {_num((top + bottom) / 2)})">{escape(y_label)}</text>'
    )
    return parts


def _legend(names: Sequence[str], colours: Sequence[str], width: int, dashed: Sequence[bool]) -> list[str]:
    parts = []
    x = width - _RIGHT + 14
    for i, (name, colour) in enumerate(zip(names, colours)):
        y = _TOP + 16 + 20 * i
        dash = ' stroke-dasharray="5,3"' if dashed[i] else ""
        parts.append(f'<line x1="{x}" y1="{y - 4}" x2="{x + 22}" y2="{y - 4}" stroke="{colour}" stroke-width="2"{dash}/>')
        parts.append(f'<text x="{x + 28}" y="{y}">{escape(name)}</text>')
    return parts


def line_chart(
    title: str,
    x_label: str,
    y_label: str,
    series: Sequence[Series],
    *,
    note: str = SYNTHETIC_NOTE,
    width: int = 720,
    height: int = 440,
) -> str:
    """Line chart with optional confidence bands. Non-finite points are skipped."""
    clean = []
    for item in series:
        points = [(x, y) for x, y in item.points if _finite(x) and _finite(y)]
        band = [(x, lo, hi) for x, lo, hi in item.band if _finite(x) and _finite(lo) and _finite(hi)]
        clean.append((item, points, band))
    xs = [x for _, points, band in clean for x, _ in points] + [x for _, _, band in clean for x, _, _ in band]
    ys = [y for _, points, _ in clean for _, y in points]
    ys += [v for _, _, band in clean for _, lo, hi in band for v in (lo, hi)]
    x_range, y_range = _padded_range(xs), _padded_range(ys)

    left, right, top, bottom = _LEFT, width - _RIGHT, _TOP, height - _BOTTOM

    def px(x: float) -> float:
        return left + (x - x_range[0]) / (x_range[1] - x_range[0]) * (right - left)

    def py(y: float) -> float:
        return bottom - (y - y_range[0]) / (y_range[1] - y_range[0]) * (bottom - top)

    parts = _frame(title, note, width, height) + _axes(x_label, y_label, width, height, x_range, y_range)
    colours = [PALETTE[i % len(PALETTE)] for i in range(len(clean))]
    for (item, points, band), colour in zip(clean, colours):
        if len(band) >= 2:
            upper = [f"{_num(px(x))},{_num(py(hi))}" for x, _, hi in band]
            lower = [f"{_num(px(x))},{_num(py(lo))}" for x, lo, _ in reversed(band)]
            parts.append(f'<polygon points="{" ".join(upper + lower)}" fill="{colour}" fill-opacity="0.18" stroke="none"/>')
        if points:
            coordinates = " ".join(f"{_num(px(x))},{_num(py(y))}" for x, y in points)
            dash = ' stroke-dasharray="6,4"' if item.dashed else ""
            parts.append(f'<polyline points="{coordinates}" fill="none" stroke="{colour}" stroke-width="2"{dash}/>')
    parts += _legend([item.name for item, _, _ in clean], colours, width, [item.dashed for item, _, _ in clean])
    parts.append("</svg>")
    return "\n".join(parts) + "\n"


def bar_chart(
    title: str,
    y_label: str,
    categories: Sequence[str],
    groups: Sequence[BarGroup],
    *,
    note: str = SYNTHETIC_NOTE,
    width: int = 900,
    height: int = 460,
) -> str:
    """Grouped bar chart: one group of bars per category. Non-finite values are skipped."""
    ys: list[float] = []
    for group in groups:
        ys += [v for v in group.values if _finite(v)]
        ys += [v for interval in group.intervals if interval is not None for v in interval if _finite(v)]
    y_range = _padded_range(ys, include_zero=True)

    left, right, top, bottom = _LEFT, width - _RIGHT, _TOP, height - _BOTTOM

    def py(y: float) -> float:
        return bottom - (y - y_range[0]) / (y_range[1] - y_range[0]) * (bottom - top)

    parts = _frame(title, note, width, height) + _axes("", y_label, width, height, (0.0, 1.0), y_range, x_ticks=False)
    n_categories = max(len(categories), 1)
    slot = (right - left) / n_categories
    bar = slot * 0.8 / max(len(groups), 1)
    zero = py(0.0)
    colours = [PALETTE[i % len(PALETTE)] for i in range(len(groups))]
    for c, category in enumerate(categories):
        centre = left + slot * (c + 0.5)
        parts.append(f'<text x="{_num(centre)}" y="{bottom + 16}" text-anchor="middle">{escape(category)}</text>')
        for g, group in enumerate(groups):
            x = left + slot * c + slot * 0.1 + bar * g
            value = group.values[c] if c < len(group.values) else None
            if _finite(value):
                top_y, height_px = min(py(value), zero), abs(py(value) - zero)
                parts.append(
                    f'<rect x="{_num(x)}" y="{_num(top_y)}" width="{_num(bar)}" height="{_num(height_px)}" fill="{colours[g]}"/>'
                )
            interval = group.intervals[c] if c < len(group.intervals) else None
            if interval is not None and _finite(interval[0]) and _finite(interval[1]):
                mid = x + bar / 2
                parts.append(
                    f'<line x1="{_num(mid)}" y1="{_num(py(interval[0]))}" x2="{_num(mid)}" y2="{_num(py(interval[1]))}" stroke="#222"/>'
                )
    parts += _legend([g.name for g in groups], colours, width, [False] * len(groups))
    parts.append("</svg>")
    return "\n".join(parts) + "\n"


def write_svg(path: Path, text: str) -> None:
    """Write SVG text as UTF-8 with `\\n` line endings."""
    with path.open("w", encoding="utf-8", newline="") as handle:
        handle.write(text)
