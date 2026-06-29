"""Plot and diagram generation for the experiment figures."""

from __future__ import annotations

import math
from typing import Iterable

from .config import COLORS, CONTRAST_COLORS, LINE_DASHES, MARKERS
from .pdf_canvas import PdfCanvas


def nice_range(values: Iterable[float]) -> tuple[float, float]:
    vals = list(values)
    low = min(vals)
    high = max(vals)
    if math.isclose(low, high):
        return low - 1.0, high + 1.0
    pad = 0.08 * (high - low)
    return max(0.0, low - pad), high + pad


def draw_line_chart(
    path: str,
    series: dict[str, tuple[list[float], list[float]]],
    xlabel: str,
    ylabel: str,
    title: str,
) -> None:
    canvas = PdfCanvas(path)
    left, right, bottom, top = 62.0, 395.0, 54.0, 222.0
    all_x = [x for xs, _ in series.values() for x in xs]
    all_y = [y for _, ys in series.values() for y in ys]
    xmin, xmax = min(all_x), max(all_x)
    ymin, ymax = nice_range(all_y)
    if title in (
        "Energy Efficiency Versus Power Cost",
        "Fairness Versus AP Density",
    ):
        ymax += 0.32 * max(ymax - ymin, 1e-12)

    def sx(x: float) -> float:
        return left + (x - xmin) / max(xmax - xmin, 1e-12) * (right - left)

    def sy(y: float) -> float:
        return bottom + (y - ymin) / max(ymax - ymin, 1e-12) * (top - bottom)

    use_contrast_style = len(series) > 1

    def series_color(name: str) -> tuple[int, int, int]:
        if use_contrast_style:
            return CONTRAST_COLORS.get(name, COLORS.get(name, (0, 0, 0)))
        return COLORS.get(name, (0, 0, 0))

    def series_dash(name: str) -> list[float] | None:
        if use_contrast_style:
            return LINE_DASHES.get(name)
        return [4.0, 2.5] if name == "Equal Power" else None

    canvas.color((255, 255, 255))
    canvas.rect_fill(0, 0, canvas.width, canvas.height)
    canvas.color((30, 30, 30))
    close_title_names = {
        "Convergence of the Proposed Algorithm",
        "Transmit-Power Variation During Iteration",
        "Average Spectral Efficiency Versus User Number",
        "Energy Efficiency Versus Power Cost",
        "Fairness Versus AP Density",
    }
    title_y = 266 if title in close_title_names else 282
    canvas.text(canvas.width / 2, title_y, title, 11, "center")
    canvas.line_width(0.7)
    canvas.line(left, bottom, right, bottom)
    canvas.line(left, bottom, left, top)

    for i in range(5):
        y = bottom + i * (top - bottom) / 4
        value = ymin + i * (ymax - ymin) / 4
        canvas.color((220, 220, 220))
        canvas.line(left, y, right, y)
        canvas.color((40, 40, 40))
        canvas.text(left - 8, y - 3, f"{value:.2f}", 8, "right")

    x_ticks = sorted(set(all_x))
    if len(x_ticks) > 12:
        step = max(1, len(x_ticks) // 6)
        x_ticks = x_ticks[::step]
    for x in x_ticks:
        px = sx(x)
        canvas.color((40, 40, 40))
        label = f"{int(x)}" if abs(x - int(x)) < 1e-9 else f"{x:.2f}"
        canvas.text(px, bottom - 18, label, 8, "center")
        canvas.line(px, bottom - 3, px, bottom)

    for name, (xs, ys) in series.items():
        canvas.color(series_color(name))
        canvas.line_width(1.6 if name == "Game-Based" else 1.15)
        canvas.line_dash(series_dash(name))
        pts = [(sx(x), sy(y)) for x, y in zip(xs, ys)]
        canvas.polyline(pts)
        canvas.line_dash(None)
        for px, py in pts:
            canvas.marker(px, py, MARKERS.get(name, "circle"), 3.0)

    _draw_legend(canvas, list(series.keys()), title, left, right, bottom, top)

    canvas.color((30, 30, 30))
    canvas.text((left + right) / 2, 22, xlabel, 9, "center")
    canvas.rotated_text(16, (bottom + top) / 2, ylabel, 9, "center")
    canvas.save()


def _draw_legend(
    canvas: PdfCanvas,
    names: list[str],
    title: str,
    left: float,
    right: float,
    bottom: float,
    top: float,
) -> None:
    row_h = 10.0
    line_len, text_gap = 10.0, 14.0
    text_size = 7
    text_width = max(0.46 * text_size * len(name) for name in names)
    pad_x, pad_y = 4.0, 3.0
    box_w = line_len + text_gap + text_width + 2 * pad_x
    box_h = row_h * len(names) + 2 * pad_y

    if title == "Convergence of the Proposed Algorithm":
        box_x = right - box_w - 10.0
        box_y = bottom + 0.50 * (top - bottom) - box_h / 2
    elif title in (
        "Transmit-Power Variation During Iteration",
        "Average Spectral Efficiency Versus User Number",
    ):
        box_x = right - box_w - 10.0
        box_y = top - box_h - 8.0
    elif title in (
        "Energy Efficiency Versus Power Cost",
        "Fairness Versus AP Density",
    ):
        box_x = left + 10.0
        box_y = top - box_h + 4.0
    elif title == "Operator Price Selection":
        box_x = right - box_w - 10.0
        box_y = bottom + 8.0
    else:
        box_x = right - box_w - 10.0
        box_y = top - box_h - 8.0

    canvas.color((255, 255, 255))
    canvas.rect_fill(box_x, box_y, box_w, box_h)
    canvas.color((160, 160, 160))
    canvas.line_width(0.5)
    canvas.rect_stroke(box_x, box_y, box_w, box_h)

    for row, name in enumerate(names):
        x = box_x + pad_x
        y = box_y + box_h - pad_y - row_h * (row + 1) + 2.0
        use_contrast_style = len(names) > 1
        color = CONTRAST_COLORS.get(name, COLORS.get(name, (0, 0, 0))) if use_contrast_style else COLORS.get(name, (0, 0, 0))
        dash = LINE_DASHES.get(name) if use_contrast_style else ([4.0, 2.5] if name == "Equal Power" else None)
        canvas.color(color)
        canvas.line_width(1.2)
        canvas.line_dash(dash)
        if title == "Operator Price Selection" and name == "Selected Price":
            canvas.marker(x + line_len / 2, y + 3, MARKERS.get(name, "circle"), 2.8)
        else:
            canvas.line(x, y + 3, x + line_len, y + 3)
            canvas.marker(x + line_len / 2, y + 3, MARKERS.get(name, "circle"), 2.3)
        canvas.line_dash(None)
        canvas.color((30, 30, 30))
        canvas.text(x + text_gap, y, name, text_size)


def draw_network_architecture(path: str) -> None:
    canvas = PdfCanvas(path, width=420, height=260)
    canvas.color((255, 255, 255))
    canvas.rect_fill(0, 0, canvas.width, canvas.height)

    canvas.color((30, 30, 30))
    canvas.text(210, 239, "Cell-Free Massive MIMO Network Architecture", 11, "center")

    # Layer bands.
    band_x, band_w = 38.0, 344.0
    bands = [
        (band_x, 184, band_w, 42, "Central processing layer"),
        (band_x, 104, band_w, 52, "Distributed AP layer"),
        (band_x, 28, band_w, 48, "User layer"),
    ]
    for x, y, w, h, label in bands:
        canvas.color((247, 249, 252))
        canvas.rect_fill(x, y, w, h)
        canvas.color((198, 205, 214))
        canvas.line_width(0.6)
        canvas.rect_stroke(x, y, w, h)
        canvas.color((75, 82, 92))
        canvas.text(x + w - 8, y + h - 11, label, 7, "right")

    # CPU block.
    cpu_x, cpu_y, cpu_w, cpu_h = 150.0, 190.0, 120.0, 26.0
    cpu_center = (cpu_x + cpu_w / 2, cpu_y)
    canvas.color((232, 238, 247))
    canvas.rect_fill(cpu_x, cpu_y, cpu_w, cpu_h)
    canvas.color((70, 82, 100))
    canvas.line_width(0.9)
    canvas.rect_stroke(cpu_x, cpu_y, cpu_w, cpu_h)
    canvas.color((25, 30, 38))
    canvas.text(cpu_x + cpu_w / 2, cpu_y + 15, "CPU / Central Processing Unit", 8, "center")
    canvas.text(cpu_x + cpu_w / 2, cpu_y + 6, "joint detection and power control", 6, "center")

    ap_positions = [(82, 125), (137, 125), (192, 125), (247, 125), (302, 125)]
    user_positions = [(96, 50), (155, 50), (214, 50), (273, 50), (332, 50)]

    # Fronthaul links.
    canvas.color((110, 118, 130))
    canvas.line_width(0.7)
    for x, y in ap_positions:
        canvas.line(cpu_center[0], cpu_center[1], x, y + 16)

    # Wireless cooperative links.
    coop_links = [
        (0, 0), (1, 0), (1, 1), (2, 1), (2, 2),
        (3, 2), (3, 3), (4, 3), (4, 4), (2, 4),
    ]
    canvas.color((55, 130, 205))
    canvas.line_width(0.8)
    for ap_idx, ue_idx in coop_links:
        x1, y1 = ap_positions[ap_idx]
        x2, y2 = user_positions[ue_idx]
        canvas.line(x1, y1 - 14, x2, y2 + 12)

    for i, (x, y) in enumerate(ap_positions, start=1):
        canvas.color((35, 145, 95))
        canvas.marker(x, y, "triangle", 6.2)
        canvas.color((25, 80, 55))
        canvas.text(x, y + 10, f"AP{i}", 7, "center")

    for i, (x, y) in enumerate(user_positions, start=1):
        canvas.color((190, 55, 45))
        canvas.marker(x, y, "circle", 5.4)
        canvas.color((95, 30, 25))
        canvas.text(x, y - 18, f"UE{i}", 7, "center")

    canvas.color((80, 80, 80))
    canvas.text(210, 10, "No fixed cell boundaries: APs jointly serve users on shared resources.", 7, "center")
    canvas.save()
