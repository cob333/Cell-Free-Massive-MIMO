"""Top-level experiment runner."""

from __future__ import annotations

import csv
import os
import random

from .channel import make_gain_matrix
from .config import SCHEMES, SEED
from .metrics import Metrics, evaluate
from .plots import draw_line_chart, draw_network_architecture
from .power_control import game_power_control, operator_objective, powers_for_scheme


def average_metrics(
    m_ap: int,
    k_user: int,
    lambda_cost: float,
    trials: int,
    seed_offset: int,
) -> dict[str, Metrics]:
    totals = {scheme: [0.0, 0.0, 0.0, 0.0, 0.0, 0.0] for scheme in SCHEMES}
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


def average_operator_scores(
    m_ap: int,
    k_user: int,
    lambdas: list[float],
    trials: int,
    seed_offset: int,
) -> dict[float, float]:
    totals = {lam: 0.0 for lam in lambdas}
    for trial in range(trials):
        channel_rng = random.Random(SEED + seed_offset * 10000 + trial)
        gains = make_gain_matrix(m_ap, k_user, channel_rng)
        for idx, lam in enumerate(lambdas):
            scheme_rng = random.Random(SEED + seed_offset * 10000 + trial * 113 + idx)
            power = powers_for_scheme("Game-Based", gains, lam, scheme_rng)
            totals[lam] += operator_objective(gains, power)
    return {lam: totals[lam] / trials for lam in lambdas}


def write_results_csv(path: str, rows: list[dict[str, object]]) -> None:
    fieldnames: list[str] = []
    for row in rows:
        for key in row.keys():
            if key not in fieldnames:
                fieldnames.append(key)
    with open(path, "w", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def run_all() -> None:
    os.makedirs("figures", exist_ok=True)
    os.makedirs("results", exist_ok=True)
    rows: list[dict[str, object]] = []

    draw_network_architecture("figures/cell_free_network_architecture.pdf")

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
    ablation_fairness_series = {"Unweighted Game": (users[:], []), "Game-Based": (users[:], [])}
    for k_user in users:
        metrics = average_metrics(40, k_user, 0.05, trials=50, seed_offset=10 + k_user)
        for scheme in SCHEMES:
            avg_se_series[scheme][1].append(metrics[scheme].avg_se)
            rows.append({"experiment": "avg_se_vs_users", "x": k_user, "scheme": scheme, **metrics[scheme].__dict__})
        for scheme in ablation_fairness_series:
            ablation_fairness_series[scheme][1].append(metrics[scheme].fairness)
            rows.append({"experiment": "fairness_ablation_vs_users", "x": k_user, "scheme": scheme, **metrics[scheme].__dict__})
    draw_line_chart(
        "figures/avg_se_vs_users.pdf",
        avg_se_series,
        "Number of users K",
        "Average SE (bit/s/Hz/user)",
        "Average Spectral Efficiency Versus User Number",
    )
    draw_line_chart(
        "figures/fairness_ablation_vs_users.pdf",
        ablation_fairness_series,
        "Number of users K",
        "Jain's fairness index",
        "Fairness Weight Ablation Versus User Number",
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

    operator_scores = average_operator_scores(40, 10, lambdas, trials=50, seed_offset=70)
    best_lambda = max(operator_scores, key=operator_scores.get)
    objective_series = {
        "Operator Objective": (lambdas[:], [operator_scores[lam] for lam in lambdas]),
        "Selected Price": ([best_lambda], [operator_scores[best_lambda]]),
    }
    for lam in lambdas:
        rows.append(
            {
                "experiment": "operator_objective_vs_lambda",
                "x": lam,
                "scheme": "Game-Based",
                "operator_objective": operator_scores[lam],
                "selected_lambda": best_lambda,
            }
        )
    draw_line_chart(
        "figures/operator_objective_vs_lambda.pdf",
        objective_series,
        "Power cost coefficient lambda",
        "Operator objective",
        "Operator Price Selection",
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
    run_all()
