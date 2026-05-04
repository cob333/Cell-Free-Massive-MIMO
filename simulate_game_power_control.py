#!/usr/bin/env python3
"""Generate reproducible simulation figures for the cell-free MIMO paper.

The script intentionally uses only the Python standard library so that the
figures can be regenerated on a clean machine without installing packages.
"""

from __future__ import annotations

import csv
import math
import os
import random
from dataclasses import dataclass
from typing import Iterable


AREA_SIZE = 500.0
PMAX_MW = 100.0
PMIN_MW = 5.0
NOISE_W = 10 ** ((-94.0 - 30.0) / 10.0)
PC_W = 0.1
MAX_ITER = 100
EPS = 1e-3
RELAXATION = 0.55
SEED = 20260504

SCHEMES = ("Full Power", "Equal Power", "Random Power", "Game-Based")
COLORS = {
    "Full Power": (190, 55, 45),
    "Equal Power": (55, 110, 180),
    "Random Power": (120, 120, 120),
    "Game-Based": (35, 145, 95),
}
MARKERS = {
    "Full Power": "circle",
    "Equal Power": "square",
    "Random Power": "diamond",
    "Game-Based": "triangle",
}


@dataclass
class Metrics:
    avg_se: float
    sum_se: float
    ee: float
    fairness: float
    min_se: float
    total_power_w: float


def db_to_linear(db: float) -> float:
    return 10 ** (db / 10.0)


def distance(a: tuple[float, float], b: tuple[float, float]) -> float:
    return math.hypot(a[0] - b[0], a[1] - b[1])


def make_positions(count: int, rng: random.Random) -> list[tuple[float, float]]:
    return [(rng.random() * AREA_SIZE, rng.random() * AREA_SIZE) for _ in range(count)]


def make_gain_matrix(m_ap: int, k_user: int, rng: random.Random) -> list[list[float]]:
    """Build an effective gain matrix using MR-combining-inspired gains."""
    aps = make_positions(m_ap, rng)
    users = make_positions(k_user, rng)
    channels: list[list[complex]] = [[0j for _ in range(k_user)] for _ in range(m_ap)]

    pathloss_exp = 3.7
    reference_distance = 10.0
    pathloss_constant = 1e-3
    shadow_std_db = 4.0

    for m, ap in enumerate(aps):
        for k, user in enumerate(users):
            d_mk = max(distance(ap, user), reference_distance)
            shadow = db_to_linear(rng.gauss(0.0, shadow_std_db))
            beta = pathloss_constant * (d_mk / reference_distance) ** (-pathloss_exp) * shadow
            h = complex(rng.gauss(0.0, 1.0 / math.sqrt(2.0)), rng.gauss(0.0, 1.0 / math.sqrt(2.0)))
            channels[m][k] = math.sqrt(beta) * h

    norms = []
    for k in range(k_user):
        norms.append(sum(abs(channels[m][k]) ** 2 for m in range(m_ap)) + 1e-30)

    gains = [[0.0 for _ in range(k_user)] for _ in range(k_user)]
    for k in range(k_user):
        gains[k][k] = norms[k]
        for j in range(k_user):
            if j == k:
                continue
            inner = sum(channels[m][k].conjugate() * channels[m][j] for m in range(m_ap))
            gains[k][j] = abs(inner) ** 2 / norms[k]
    return gains


def rates_from_power(gains: list[list[float]], power_mw: list[float]) -> list[float]:
    rates = []
    k_user = len(power_mw)
    power_w = [p / 1000.0 for p in power_mw]
    for k in range(k_user):
        signal = power_w[k] * gains[k][k]
        interference = NOISE_W
        for j in range(k_user):
            if j != k:
                interference += power_w[j] * gains[k][j]
        sinr = signal / max(interference, 1e-30)
        rates.append(math.log2(1.0 + sinr))
    return rates


def utility_sum(gains: list[list[float]], power_mw: list[float], lambda_cost: float) -> float:
    rates = rates_from_power(gains, power_mw)
    weights = fairness_weights(gains)
    return sum(weights[k] * rates[k] - lambda_cost * power_mw[k] for k in range(len(power_mw)))


def fairness_weights(gains: list[list[float]]) -> list[float]:
    desired = [gains[k][k] for k in range(len(gains))]
    avg_desired = sum(desired) / len(desired)
    weights = []
    for gain in desired:
        raw = math.sqrt(avg_desired / max(gain, 1e-30))
        weights.append(min(max(raw, 0.6), 2.5))
    return weights


def evaluate(gains: list[list[float]], power_mw: list[float]) -> Metrics:
    rates = rates_from_power(gains, power_mw)
    k_user = len(rates)
    sum_se = sum(rates)
    total_power_w = sum(power_mw) / 1000.0
    fairness_den = k_user * sum(r * r for r in rates)
    fairness = (sum_se * sum_se / fairness_den) if fairness_den > 0 else 0.0
    return Metrics(
        avg_se=sum_se / k_user,
        sum_se=sum_se,
        ee=sum_se / (total_power_w + PC_W),
        fairness=fairness,
        min_se=min(rates),
        total_power_w=total_power_w,
    )


def game_power_control(
    gains: list[list[float]],
    lambda_cost: float,
    rng: random.Random,
    trace: bool = False,
) -> tuple[list[float], list[float], list[float]]:
    k_user = len(gains)
    power = [rng.uniform(0.1 * PMAX_MW, 0.9 * PMAX_MW) for _ in range(k_user)]
    weights = fairness_weights(gains)
    utility_trace = [utility_sum(gains, power, lambda_cost)]
    delta_trace = []

    for _ in range(MAX_ITER):
        updated = power[:]
        for k in range(k_user):
            interference_w = NOISE_W
            for j in range(k_user):
                if j != k:
                    interference_w += (power[j] / 1000.0) * gains[k][j]
            br_mw = weights[k] / (lambda_cost * math.log(2.0)) - 1000.0 * interference_w / max(gains[k][k], 1e-30)
            br_mw = min(max(br_mw, PMIN_MW), PMAX_MW)
            updated[k] = (1.0 - RELAXATION) * power[k] + RELAXATION * br_mw

        delta = math.sqrt(sum((updated[k] - power[k]) ** 2 for k in range(k_user)))
        power = updated
        delta_trace.append(delta)
        utility_trace.append(utility_sum(gains, power, lambda_cost))
        if delta < EPS:
            break

    if trace:
        return power, utility_trace, delta_trace
    return power, [], []


def powers_for_scheme(
    scheme: str,
    gains: list[list[float]],
    lambda_cost: float,
    rng: random.Random,
) -> list[float]:
    k_user = len(gains)
    if scheme == "Full Power":
        return [PMAX_MW for _ in range(k_user)]
    if scheme == "Equal Power":
        return [0.5 * PMAX_MW for _ in range(k_user)]
    if scheme == "Random Power":
        return [rng.uniform(0.0, PMAX_MW) for _ in range(k_user)]
    if scheme == "Game-Based":
        power, _, _ = game_power_control(gains, lambda_cost, rng)
        return power
    raise ValueError(f"Unknown scheme: {scheme}")


def average_metrics(
    m_ap: int,
    k_user: int,
    lambda_cost: float,
    trials: int,
    seed_offset: int,
) -> dict[str, Metrics]:
    totals = {
        scheme: [0.0, 0.0, 0.0, 0.0, 0.0, 0.0]
        for scheme in SCHEMES
    }
    for trial in range(trials):
        channel_rng = random.Random(SEED + seed_offset * 10000 + trial)
        gains = make_gain_matrix(m_ap, k_user, channel_rng)
        for idx, scheme in enumerate(SCHEMES):
            scheme_rng = random.Random(SEED + seed_offset * 10000 + trial * 97 + idx)
            power = powers_for_scheme(scheme, gains, lambda_cost, scheme_rng)
            metrics = evaluate(gains, power)
            values = (
                metrics.avg_se,
                metrics.sum_se,
                metrics.ee,
                metrics.fairness,
                metrics.min_se,
                metrics.total_power_w,
            )
            for i, value in enumerate(values):
                totals[scheme][i] += value

    output = {}
    for scheme, values in totals.items():
        averaged = [value / trials for value in values]
        output[scheme] = Metrics(*averaged)
    return output


def pdf_escape(text: str) -> str:
    return text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


class PdfCanvas:
    def __init__(self, path: str, width: int = 420, height: int = 300) -> None:
        self.path = path
        self.width = width
        self.height = height
        self.ops: list[str] = []

    def color(self, rgb: tuple[int, int, int]) -> None:
        r, g, b = (v / 255.0 for v in rgb)
        self.ops.append(f"{r:.4f} {g:.4f} {b:.4f} RG {r:.4f} {g:.4f} {b:.4f} rg")

    def line_width(self, width: float) -> None:
        self.ops.append(f"{width:.3f} w")

    def line(self, x1: float, y1: float, x2: float, y2: float) -> None:
        self.ops.append(f"{x1:.2f} {y1:.2f} m {x2:.2f} {y2:.2f} l S")

    def rect_stroke(self, x: float, y: float, w: float, h: float) -> None:
        self.ops.append(f"{x:.2f} {y:.2f} {w:.2f} {h:.2f} re S")

    def polyline(self, points: list[tuple[float, float]]) -> None:
        if not points:
            return
        chunks = [f"{points[0][0]:.2f} {points[0][1]:.2f} m"]
        for x, y in points[1:]:
            chunks.append(f"{x:.2f} {y:.2f} l")
        chunks.append("S")
        self.ops.append(" ".join(chunks))

    def rect_fill(self, x: float, y: float, w: float, h: float) -> None:
        self.ops.append(f"{x:.2f} {y:.2f} {w:.2f} {h:.2f} re f")

    def text(self, x: float, y: float, text: str, size: int = 9, align: str = "left") -> None:
        escaped = pdf_escape(text)
        if align == "center":
            x -= 0.25 * size * len(text)
        elif align == "right":
            x -= 0.5 * size * len(text)
        self.ops.append(f"BT /F1 {size} Tf {x:.2f} {y:.2f} Td ({escaped}) Tj ET")

    def rotated_text(self, x: float, y: float, text: str, size: int = 9, align: str = "center") -> None:
        escaped = pdf_escape(text)
        if align == "center":
            y -= 0.25 * size * len(text)
        elif align == "right":
            y -= 0.5 * size * len(text)
        self.ops.append(f"BT /F1 {size} Tf 0 1 -1 0 {x:.2f} {y:.2f} Tm ({escaped}) Tj ET")

    def marker(self, x: float, y: float, shape: str, size: float = 3.4) -> None:
        if shape == "circle":
            self.ops.append(
                f"{x-size:.2f} {y:.2f} m {x-size:.2f} {y+size:.2f} {x:.2f} {y+size:.2f} {x:.2f} {y+size:.2f} c "
                f"{x+size:.2f} {y+size:.2f} {x+size:.2f} {y:.2f} {x+size:.2f} {y:.2f} c "
                f"{x+size:.2f} {y-size:.2f} {x:.2f} {y-size:.2f} {x:.2f} {y-size:.2f} c "
                f"{x-size:.2f} {y-size:.2f} {x-size:.2f} {y:.2f} {x-size:.2f} {y:.2f} c f"
            )
        elif shape == "square":
            self.rect_fill(x - size, y - size, 2 * size, 2 * size)
        elif shape == "diamond":
            self.ops.append(
                f"{x:.2f} {y+size:.2f} m {x+size:.2f} {y:.2f} l {x:.2f} {y-size:.2f} l {x-size:.2f} {y:.2f} l h f"
            )
        else:
            self.ops.append(
                f"{x:.2f} {y+size:.2f} m {x+size:.2f} {y-size:.2f} l {x-size:.2f} {y-size:.2f} l h f"
            )

    def save(self) -> None:
        stream = "\n".join(self.ops).encode("latin-1")
        objects: list[bytes] = [
            b"<< /Type /Catalog /Pages 2 0 R >>",
            b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
            (
                f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {self.width} {self.height}] "
                f"/Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>"
            ).encode("latin-1"),
            b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
            b"<< /Length " + str(len(stream)).encode("latin-1") + b" >>\nstream\n" + stream + b"\nendstream",
        ]
        with open(self.path, "wb") as fh:
            fh.write(b"%PDF-1.4\n")
            offsets = [0]
            for i, obj in enumerate(objects, start=1):
                offsets.append(fh.tell())
                fh.write(f"{i} 0 obj\n".encode("latin-1"))
                fh.write(obj)
                fh.write(b"\nendobj\n")
            xref = fh.tell()
            fh.write(f"xref\n0 {len(objects)+1}\n".encode("latin-1"))
            fh.write(b"0000000000 65535 f \n")
            for offset in offsets[1:]:
                fh.write(f"{offset:010d} 00000 n \n".encode("latin-1"))
            fh.write(
                f"trailer << /Size {len(objects)+1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode("latin-1")
            )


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

    def sx(x: float) -> float:
        return left + (x - xmin) / max(xmax - xmin, 1e-12) * (right - left)

    def sy(y: float) -> float:
        return bottom + (y - ymin) / max(ymax - ymin, 1e-12) * (top - bottom)

    canvas.color((255, 255, 255))
    canvas.rect_fill(0, 0, canvas.width, canvas.height)
    canvas.color((30, 30, 30))
    canvas.text(canvas.width / 2, 282, title, 11, "center")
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
        canvas.color(COLORS.get(name, (0, 0, 0)))
        canvas.line_width(1.4 if name == "Game-Based" else 1.0)
        pts = [(sx(x), sy(y)) for x, y in zip(xs, ys)]
        canvas.polyline(pts)
        for px, py in pts:
            canvas.marker(px, py, MARKERS.get(name, "circle"), 3.0)

    names = list(series.keys())
    if len(names) <= 1:
        legend_cols = 1
    else:
        legend_cols = 2
    legend_rows = math.ceil(len(names) / legend_cols)
    legend_x, legend_y = 74.0, 244.0
    item_w, row_h = 150.0, 13.0
    box_w = item_w * legend_cols + 14.0
    box_h = row_h * legend_rows + 10.0
    canvas.color((255, 255, 255))
    canvas.rect_fill(legend_x - 8, legend_y - box_h + 8, box_w, box_h)
    canvas.color((160, 160, 160))
    canvas.line_width(0.5)
    canvas.rect_stroke(legend_x - 8, legend_y - box_h + 8, box_w, box_h)

    for i, name in enumerate(names):
        col = i % legend_cols
        row = i // legend_cols
        x = legend_x + col * item_w
        y = legend_y - row * row_h
        canvas.color(COLORS.get(name, (0, 0, 0)))
        canvas.line_width(1.2)
        canvas.line(x, y + 3, x + 16, y + 3)
        canvas.marker(x + 8, y + 3, MARKERS.get(name, "circle"), 2.8)
        canvas.color((30, 30, 30))
        canvas.text(x + 22, y, name, 8)

    canvas.color((30, 30, 30))
    canvas.text((left + right) / 2, 22, xlabel, 9, "center")
    canvas.rotated_text(16, (bottom + top) / 2, ylabel, 9, "center")
    canvas.save()


def write_results_csv(path: str, rows: list[dict[str, object]]) -> None:
    with open(path, "w", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    os.makedirs("figures", exist_ok=True)
    os.makedirs("results", exist_ok=True)
    rows: list[dict[str, object]] = []

    conv_rng = random.Random(SEED)
    gains = make_gain_matrix(40, 10, conv_rng)
    _, utility_trace, delta_trace = game_power_control(gains, 0.05, random.Random(SEED + 1), trace=True)
    draw_line_chart(
        "figures/convergence_utility.pdf",
        {"Game-Based": (list(range(len(utility_trace))), utility_trace)},
        "Iteration index",
        "Total utility",
        "Convergence of the Proposed Algorithm",
    )
    draw_line_chart(
        "figures/convergence_power_delta.pdf",
        {"Game-Based": (list(range(1, len(delta_trace) + 1)), delta_trace)},
        "Iteration index",
        "Power variation (mW)",
        "Transmit-Power Variation During Iteration",
    )

    users = [5, 10, 15, 20]
    avg_se_series = {scheme: (users[:], []) for scheme in SCHEMES}
    for k_user in users:
        metrics = average_metrics(40, k_user, 0.05, trials=50, seed_offset=10 + k_user)
        for scheme in SCHEMES:
            avg_se_series[scheme][1].append(metrics[scheme].avg_se)
            rows.append({"experiment": "avg_se_vs_users", "x": k_user, "scheme": scheme, **metrics[scheme].__dict__})
    draw_line_chart(
        "figures/avg_se_vs_users.pdf",
        avg_se_series,
        "Number of users K",
        "Average SE (bit/s/Hz/user)",
        "Average Spectral Efficiency Versus User Number",
    )

    lambdas = [0.01, 0.03, 0.05, 0.07, 0.10]
    ee_series = {scheme: (lambdas[:], []) for scheme in SCHEMES}
    for lam in lambdas:
        metrics = average_metrics(40, 10, lam, trials=50, seed_offset=30 + int(lam * 1000))
        for scheme in SCHEMES:
            ee_series[scheme][1].append(metrics[scheme].ee)
            rows.append({"experiment": "ee_vs_lambda", "x": lam, "scheme": scheme, **metrics[scheme].__dict__})
    draw_line_chart(
        "figures/ee_vs_lambda.pdf",
        ee_series,
        "Power cost coefficient lambda",
        "Energy efficiency (bit/s/Hz/W)",
        "Energy Efficiency Versus Power Cost",
    )

    aps = [20, 40, 60]
    fairness_series = {scheme: (aps[:], []) for scheme in SCHEMES}
    min_se_series = {scheme: (aps[:], []) for scheme in SCHEMES}
    for m_ap in aps:
        metrics = average_metrics(m_ap, 20, 0.05, trials=50, seed_offset=50 + m_ap)
        for scheme in SCHEMES:
            fairness_series[scheme][1].append(metrics[scheme].fairness)
            min_se_series[scheme][1].append(metrics[scheme].min_se)
            rows.append({"experiment": "fairness_vs_aps", "x": m_ap, "scheme": scheme, **metrics[scheme].__dict__})
    draw_line_chart(
        "figures/fairness_vs_aps.pdf",
        fairness_series,
        "Number of APs M",
        "Jain's fairness index",
        "Fairness Versus AP Density",
    )
    draw_line_chart(
        "figures/min_se_vs_aps.pdf",
        min_se_series,
        "Number of APs M",
        "Minimum SE (bit/s/Hz)",
        "Minimum User Rate Versus AP Density",
    )

    write_results_csv("results/simulation_summary.csv", rows)


if __name__ == "__main__":
    main()
