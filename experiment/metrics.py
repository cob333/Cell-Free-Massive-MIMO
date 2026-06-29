"""Performance metrics for the simulation experiments."""

from __future__ import annotations

import math
from dataclasses import dataclass

from .config import NOISE_W, PC_W


@dataclass
class Metrics:
    avg_se: float
    sum_se: float
    ee: float
    fairness: float
    min_se: float
    total_power_w: float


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

