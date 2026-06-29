"""Power-control schemes used in the experiments."""

from __future__ import annotations

import math
import random

from .config import EPS, FPC_EXPONENT, MAX_ITER, NOISE_W, PMAX_MW, PMIN_MW, RELAXATION, W_MAX, W_MIN
from .metrics import evaluate, rates_from_power


def fairness_weights(gains: list[list[float]]) -> list[float]:
    """Assign larger weights to users with weaker effective desired channels."""
    desired = [gains[k][k] for k in range(len(gains))]
    avg_desired = sum(desired) / len(desired)
    weights = []
    for gain in desired:
        raw = math.sqrt(avg_desired / max(gain, 1e-30))
        weights.append(min(max(raw, W_MIN), W_MAX))
    return weights


def utility_sum(
    gains: list[list[float]],
    power_mw: list[float],
    lambda_cost: float,
    weighted: bool = True,
) -> float:
    rates = rates_from_power(gains, power_mw)
    weights = fairness_weights(gains) if weighted else [1.0 for _ in range(len(gains))]
    return sum(weights[k] * rates[k] - lambda_cost * power_mw[k] for k in range(len(power_mw)))


def operator_objective(gains: list[list[float]], power_mw: list[float]) -> float:
    """Network-side score used to select the operator price in the simulations."""
    metrics = evaluate(gains, power_mw)
    alpha, beta, gamma = 1.0, 5.0, 5.0
    return alpha * metrics.sum_se + beta * metrics.fairness - gamma * metrics.total_power_w


def game_power_control(
    gains: list[list[float]],
    lambda_cost: float,
    rng: random.Random,
    trace: bool = False,
    weighted: bool = True,
) -> tuple[list[float], list[float], list[float]]:
    """Run relaxed best-response updates for the user-side power-control game."""
    k_user = len(gains)
    power = [rng.uniform(0.1 * PMAX_MW, 0.9 * PMAX_MW) for _ in range(k_user)]
    weights = fairness_weights(gains) if weighted else [1.0 for _ in range(k_user)]
    utility_trace = [utility_sum(gains, power, lambda_cost, weighted=weighted)]
    delta_trace = []

    for _ in range(MAX_ITER):
        updated = power[:]
        for k in range(k_user):
            # User k only needs its aggregate interference-plus-noise term,
            # desired effective gain, fairness weight, and operator price lambda.
            interference_w = NOISE_W
            for j in range(k_user):
                if j != k:
                    interference_w += (power[j] / 1000.0) * gains[k][j]
            br_mw = weights[k] / (lambda_cost * math.log(2.0)) - 1000.0 * interference_w / max(gains[k][k], 1e-30)
            br_mw = min(max(br_mw, PMIN_MW), PMAX_MW)
            # Relaxation damps oscillations in strongly coupled interference regimes.
            updated[k] = (1.0 - RELAXATION) * power[k] + RELAXATION * br_mw

        delta = math.sqrt(sum((updated[k] - power[k]) ** 2 for k in range(k_user)))
        power = updated
        delta_trace.append(delta)
        utility_trace.append(utility_sum(gains, power, lambda_cost, weighted=weighted))
        if delta < EPS:
            break

    if trace:
        return power, utility_trace, delta_trace
    return power, [], []


def fractional_power_control(gains: list[list[float]]) -> list[float]:
    """Channel-compensating heuristic baseline for fairness comparison."""
    desired = [gains[k][k] for k in range(len(gains))]
    avg_desired = sum(desired) / len(desired)
    power = []
    for gain in desired:
        compensation = (avg_desired / max(gain, 1e-30)) ** FPC_EXPONENT
        power.append(min(max(0.5 * PMAX_MW * compensation, PMIN_MW), PMAX_MW))
    return power


def centralized_search_power_control(gains: list[list[float]], lambda_cost: float) -> list[float]:
    """Coordinate-search reference with global channel knowledge at the CPU.

    The search maximizes the same weighted global utility used by the proposed
    game, but it updates powers centrally over a discrete candidate set.
    """
    k_user = len(gains)
    candidates = [PMIN_MW, 0.25 * PMAX_MW, 0.5 * PMAX_MW, 0.75 * PMAX_MW, PMAX_MW]
    power = [0.5 * PMAX_MW for _ in range(k_user)]
    best_value = utility_sum(gains, power, lambda_cost, weighted=True)

    improved = True
    passes = 0
    while improved and passes < 8:
        improved = False
        passes += 1
        for k in range(k_user):
            current_best_power = power[k]
            current_best_value = best_value
            for candidate in candidates:
                trial = power[:]
                trial[k] = candidate
                value = utility_sum(gains, trial, lambda_cost, weighted=True)
                if value > current_best_value + 1e-9:
                    current_best_value = value
                    current_best_power = candidate
            if current_best_power != power[k]:
                power[k] = current_best_power
                best_value = current_best_value
                improved = True
    return power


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
        return [rng.uniform(PMIN_MW, PMAX_MW) for _ in range(k_user)]
    if scheme == "Fractional Power":
        return fractional_power_control(gains)
    if scheme == "Centralized Search":
        return centralized_search_power_control(gains, lambda_cost)
    if scheme == "Unweighted Game":
        power, _, _ = game_power_control(gains, lambda_cost, rng, weighted=False)
        return power
    if scheme == "Game-Based":
        power, _, _ = game_power_control(gains, lambda_cost, rng, weighted=True)
        return power
    raise ValueError(f"Unknown scheme: {scheme}")
