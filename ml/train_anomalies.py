"""Entrena Isolation Forest y lo compara con dos referencias financieras."""

import json
from collections import Counter
from dataclasses import dataclass
from math import nextafter
from statistics import median
from struct import pack, unpack
from time import perf_counter_ns

import numpy as np
from sklearn.ensemble import IsolationForest
from threadpoolctl import threadpool_limits

from admin_data import (
    MONTHS, SEED, Indicator, finite_number, read_panel, training_arguments, training_versions,
    verify_written_json, write_json,
)


TRAIN_LAST = 2017
CALIBRATION_YEAR = 2018
ESTIMATORS = 100
MAX_SAMPLES = 256
PERCENTILE = 99
ROBUST_MIN_THRESHOLD = 3.5
MAD_NORMALIZATION = 0.6744897501960817
PARITY_ATOL = 1e-12
REFERENCE_IDS = (693, 1222)


@dataclass(frozen=True)
class Observation:
    record: Indicator
    ratio: float


def observations(rows: list[Indicator]) -> list[Observation]:
    return [Observation(row, float(row.expenses_mxn / row.budget_mxn)) for row in rows if row.budget_mxn > 0]


def monthly_centers(training: list[Observation]) -> tuple[dict[str, float], dict[str, float | None]]:
    all_ratios = [point.ratio for point in training]
    global_center = median(all_ratios)
    global_mad = median(abs(ratio - global_center) for ratio in all_ratios)
    centers, scales = {}, {}
    for month in MONTHS:
        ratios = [point.ratio for point in training if point.record.month == month]
        if not ratios:
            raise ValueError(f"Mes {month} sin presupuestos positivos en entrenamiento.")
        center = median(ratios)
        monthly_mad = median(abs(ratio - center) for ratio in ratios)
        centers[str(month)] = center
        scales[str(month)] = monthly_mad or global_mad or None
    return centers, scales


def residuals(points: list[Observation], centers: dict[str, float]) -> np.ndarray:
    return np.array([point.ratio - centers[str(point.record.month)] for point in points])


def percentile(values) -> float:
    if len(values) == 0:
        raise ValueError("La calibración no contiene observaciones puntuables para la cola superior.")
    return float(np.percentile(values, PERCENTILE, method="linear"))


def average_path_adjustments(samples: np.ndarray) -> np.ndarray:
    counts = np.asarray(samples, dtype=np.float64)
    lengths = np.zeros_like(counts)
    lengths[counts == 2] = 1
    large = counts > 2
    lengths[large] = (
        2 * (np.log(counts[large] - 1) + np.euler_gamma)
        - 2 * (counts[large] - 1) / counts[large]
    )
    return lengths


def export_tree(estimator) -> list[list]:
    tree = estimator.tree_
    lengths = average_path_adjustments(tree.n_node_samples)
    return [
        [float(lengths[index])] if left == -1 else [int(left), int(right), float(threshold)]
        for index, (left, right, threshold) in enumerate(zip(
            tree.children_left, tree.children_right, tree.threshold, strict=True,
        ))
    ]


def export_forest(model: IsolationForest, centers: dict, threshold: float, data: dict) -> dict:
    if model.n_features_in_ != 1 or any(list(columns) != [0] for columns in model.estimators_features_):
        raise ValueError("El formato JSON requiere un bosque univariado.")
    sample_count = int(model.max_samples_)
    return {
        "schema_version": 1, "algorithm": "isolation_forest", "seed": SEED, "n_jobs": 1,
        "feature": "expenses_mxn/budget_mxn - training_month_median",
        "trained_from": 2014, "trained_through": TRAIN_LAST, "calibration_year": CALIBRATION_YEAR,
        "monthly_centers": centers, "score": "negative_score_samples", "threshold": threshold,
        "decision": "residual > 0 and score > threshold",
        "max_samples": sample_count,
        "path_normalizer": ESTIMATORS * float(average_path_adjustments(np.array([sample_count]))[0]),
        "trees": [export_tree(estimator) for estimator in model.estimators_],
        "dataset": data, "versions": training_versions(),
    }


def validate_tree(nodes: list) -> None:
    if not isinstance(nodes, list) or not nodes:
        raise ValueError("Árbol JSON vacío o inválido.")
    parents = Counter()
    for index, node in enumerate(nodes):
        if isinstance(node, list) and len(node) == 1 and finite_number(node[0]) and node[0] >= 0:
            continue
        if not isinstance(node, list) or len(node) != 3:
            raise ValueError("Nodo JSON inválido.")
        left, right, threshold = node
        if (
            not all(type(child) is int and index < child < len(nodes) for child in (left, right))
            or left == right or not finite_number(threshold)
        ):
            raise ValueError("División o índice de árbol inválido.")
        parents.update((left, right))
    if len(parents) != len(nodes) - 1 or any(degree != 1 for degree in parents.values()):
        raise ValueError("El árbol contiene nodos desconectados o compartidos.")


def validate_model(model: dict) -> None:
    centers = model.get("monthly_centers")
    trees = model.get("trees")
    if (
        model.get("schema_version") != 1 or model.get("algorithm") != "isolation_forest"
        or model.get("seed") != SEED or model.get("trained_through") != TRAIN_LAST
        or model.get("calibration_year") != CALIBRATION_YEAR
        or not isinstance(centers, dict) or set(centers) != {str(month) for month in MONTHS}
        or not all(finite_number(center) and center >= 0 for center in centers.values())
        or not finite_number(model.get("threshold")) or not 0 < model["threshold"] <= 1
        or type(model.get("max_samples")) is not int or not 3 <= model["max_samples"] <= MAX_SAMPLES
        or not finite_number(model.get("path_normalizer")) or model["path_normalizer"] <= 0
        or not isinstance(trees, list) or len(trees) != ESTIMATORS
    ):
        raise ValueError("Estructura o parámetros de Isolation Forest incompatibles.")
    for tree in trees:
        validate_tree(tree)


def score_json(model: dict, residual: float) -> float:
    # scikit-learn convierte X a float32 durante el recorrido de los árboles.
    value = unpack("<f", pack("<f", residual))[0]
    total_depth = 0.0
    for nodes in model["trees"]:
        node = nodes[0]
        depth = 1
        while len(node) == 3:
            left, right, split = node
            node = nodes[left if value <= split else right]
            depth += 1
        total_depth += depth + node[0] - 1.0
    return 2.0 ** (-total_depth / model["path_normalizer"])


def upper_tail(residual: float, score: float, threshold: float) -> bool:
    return residual > 0 and score > threshold


def robust_scores(points: list[Observation], centered: np.ndarray, scales: dict) -> list[float | None]:
    scores = []
    for point, residual in zip(points, centered, strict=True):
        scale = scales[str(point.record.month)]
        scores.append(float(MAD_NORMALIZATION * residual / scale) if scale is not None else None)
    return scores


def evaluate(
    points: list[Observation], scores: list[float | None], eligible: list[bool], threshold: float,
) -> dict:
    ranked_scores = [score for score, is_eligible in zip(scores, eligible, strict=True) if is_eligible]
    alerts = Counter()
    cases = {}
    for point, score, is_eligible in zip(points, scores, eligible, strict=True):
        record = point.record
        is_alert = is_eligible and score > threshold
        if is_alert:
            alerts[record.year] += 1
        if record.record_id in REFERENCE_IDS:
            cases[str(record.record_id)] = {
                "career_id": record.career_id, "period": f"{record.year}-{record.month:02d}",
                "ratio": point.ratio, "score": score, "detected": is_alert,
                "rank": 1 + sum(other > score for other in ranked_scores) if is_eligible else None,
                "tie_size": sum(other == score for other in ranked_scores) if is_eligible else 0,
            }
    if set(cases) != set(map(str, REFERENCE_IDS)):
        raise ValueError("La evaluación debe contener ambas referencias con presupuesto positivo.")
    alerts_total = sum(alerts.values())
    scored_by_year = Counter(
        point.record.year for point, score in zip(points, scores, strict=True) if score is not None
    )
    return {
        "threshold": threshold, "cases": cases,
        "scored": sum(scored_by_year.values()), "eligible_upper_tail": len(ranked_scores),
        "alerts": alerts_total, "additional_alerts": alerts_total - sum(case["detected"] for case in cases.values()),
        "by_year": {
            str(year): {
                "scored": count, "alerts": alerts[year],
                "alert_rate": alerts[year] / count,
            }
            for year, count in sorted(scored_by_year.items())
        },
    }


def verify_parity(model: IsolationForest, artifact: dict, holdout: np.ndarray) -> dict:
    validate_model(artifact)
    points = np.array([
        node[2] for tree in artifact["trees"] for node in tree
        if len(node) == 3
    ], dtype=np.float32)
    points = np.unique(np.concatenate([
        points, np.nextafter(points, np.float32(-np.inf)), np.nextafter(points, np.float32(np.inf)), [0.0],
    ]))
    threshold = artifact["threshold"]
    cases = np.concatenate([holdout, points])
    reference = -model.score_samples(cases.reshape(-1, 1))
    exported = np.array([score_json(artifact, residual) for residual in cases])
    expected_alerts = (cases > 0) & (reference > threshold)
    exported_alerts = np.array([
        upper_tail(residual, score, threshold) for residual, score in zip(cases, exported, strict=True)
    ])
    error = float(np.max(np.abs(reference - exported)))
    same_decisions = bool(np.array_equal(expected_alerts, exported_alerts))
    if error > PARITY_ATOL or not same_decisions:
        raise ValueError(f"Inferencia JSON distinta de Isolation Forest: error {error:g}, "
                         f"decisiones distintas {np.count_nonzero(expected_alerts != exported_alerts)}.")

    # Verifica la política de comparación justo antes, en y después del umbral.
    boundary = [nextafter(threshold, 0), threshold, nextafter(threshold, 1)]
    if [upper_tail(1, score, threshold) for score in boundary] != [False, False, True]:
        raise ValueError("La comparación del umbral no cumple la política de cola superior.")
    if upper_tail(0, boundary[-1], threshold) or upper_tail(-1, boundary[-1], threshold):
        raise ValueError("La clasificación debe excluir residuos sin exceso relativo.")
    positive = reference[cases > 0]
    below = positive[positive <= threshold]
    above = positive[positive > threshold]
    return {
        "evaluation_rows": len(holdout), "tree_boundary_probes": len(points),
        "absolute_tolerance": PARITY_ATOL, "max_absolute_difference": error, "identical_decisions": same_decisions,
        "nearest_score_at_or_below_threshold": float(max(below)) if below.size else None,
        "nearest_score_above_threshold": float(min(above)) if above.size else None,
        "strict_threshold_probes": True,
    }


def benchmark(artifact: dict, centered: np.ndarray) -> float:
    durations = []
    for _ in range(5):
        started = perf_counter_ns()
        for residual in centered:
            upper_tail(residual, score_json(artifact, residual), artifact["threshold"])
        durations.append((perf_counter_ns() - started) / (len(centered) * 1_000))
    return median(durations)


def train(rows: list[Indicator], data: dict, output) -> None:
    points = observations(rows)
    training = [point for point in points if point.record.year <= TRAIN_LAST]
    calibration = [point for point in points if point.record.year == CALIBRATION_YEAR]
    evaluation = [point for point in points if point.record.year > CALIBRATION_YEAR]
    centers, scales = monthly_centers(training)
    fit_values = residuals(training, centers)
    calibration_values = residuals(calibration, centers)
    evaluation_values = residuals(evaluation, centers)

    model = IsolationForest(
        n_estimators=ESTIMATORS, max_samples=min(MAX_SAMPLES, len(training)),
        n_jobs=1, random_state=SEED, contamination="auto",
    ).fit(fit_values.reshape(-1, 1))
    calibration_scores = -model.score_samples(calibration_values.reshape(-1, 1))
    threshold = percentile(calibration_scores[calibration_values > 0])
    forest_scores = (-model.score_samples(evaluation_values.reshape(-1, 1))).tolist()
    forest = evaluate(evaluation, forest_scores, (evaluation_values > 0).tolist(), threshold)

    robust_calibration = [score for score in robust_scores(calibration, calibration_values, scales) if score is not None]
    robust_threshold = max(ROBUST_MIN_THRESHOLD, percentile(robust_calibration)) if robust_calibration else None
    robust_evaluation = robust_scores(evaluation, evaluation_values, scales)
    robust = (
        evaluate(evaluation, robust_evaluation, [score is not None for score in robust_evaluation], robust_threshold)
        if robust_threshold is not None else {"status": "unscorable", "reason": "zero_mad_in_training"}
    )
    overspending = evaluate(evaluation, [point.ratio for point in evaluation], [True] * len(evaluation), 1.0)

    artifact = export_forest(model, centers, threshold, data)
    metadata = write_json(output / "anomalies.json", artifact)
    loaded = verify_written_json(output / metadata["file"], metadata["sha256"])
    parity = verify_parity(model, loaded, evaluation_values)
    status = "accepted" if all(case["detected"] for case in forest["cases"].values()) else "candidate"
    write_json(output / "anomalies_metrics.json", {
        "schema_version": 1, "dataset": data, "versions": training_versions(),
        "split": {"training": [2014, TRAIN_LAST], "calibration": CALIBRATION_YEAR, "evaluation": [2019, 2025],
                  "training_rows": len(training), "calibration_rows": len(calibration), "evaluation_rows": len(evaluation),
                  "zero_budget_excluded": len(rows) - len(points)},
        "calibration": {"percentile": PERCENTILE, "quantile_method": "linear",
                        "isolation_forest_upper_tail_n": int(np.count_nonzero(calibration_values > 0)),
                        "robust_scored_n": len(robust_calibration), "robust_scales": scales},
        "evaluation": {"isolation_forest": forest, "robust_mad": robust, "overspending": overspending},
        "parity": parity, "tamper_rejected": True, "artifact": metadata, "status": status,
    }, pretty=True)
    print(json.dumps({"model": "isolation_forest", "status": status,
                      "inference_us_per_row_median": benchmark(loaded, evaluation_values)}))


def main() -> None:
    args = training_arguments(__doc__)
    rows, data = read_panel(args.csv, args.catalog)
    with threadpool_limits(limits=1):
        train(rows, data, args.output_dir)


if __name__ == "__main__":
    main()
