"""Network geometry and channel generation."""

from __future__ import annotations

import math
import random

from .config import (
    AREA_SIZE,
    PATHLOSS_CONSTANT,
    PATHLOSS_EXP,
    REFERENCE_DISTANCE,
    SHADOW_STD_DB,
)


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

    for m, ap in enumerate(aps):
        for k, user in enumerate(users):
            d_mk = max(distance(ap, user), REFERENCE_DISTANCE)
            shadow = db_to_linear(rng.gauss(0.0, SHADOW_STD_DB))
            beta = PATHLOSS_CONSTANT * (d_mk / REFERENCE_DISTANCE) ** (-PATHLOSS_EXP) * shadow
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

