"""Entrena y evalúa un pronóstico Ridge de solicitudes administrativas."""

import json
from math import isclose, sqrt
from statistics import mean, median
from time import perf_counter_ns

import numpy as np
from sklearn.linear_model import Ridge
from threadpoolctl import threadpool_limits

from admin_data import (
    CAREERS, MONTHS, SEED, YEARS, Indicator, finite_number, json_bytes, read_panel,
    training_arguments, training_versions, valid_sha256, verify_written_json, write_json,
)
from hashlib import sha256


ACTIVE_MONTHS = (2, 8)
ALPHAS = (1, 10, 100)
VALIDATION_ORIGINS = (2022, 2023)
EVALUATION_ORIGIN = 2024
HORIZON = 12
PARITY_ATOL = 1e-10
FEATURES = (
    *(f"career_{career}" for career in CAREERS),
    *(f"month_{month:02d}" for month in ACTIVE_MONTHS),
    *(f"career_{career}_month_{month:02d}" for career in CAREERS for month in ACTIVE_MONTHS),
    "applications_lag_12",
)


def feature_indices(career: str, month: int) -> tuple[int, int, int]:
    career_index = CAREERS.index(career)
    month_index = ACTIVE_MONTHS.index(month)
    return career_index, len(CAREERS) + month_index, len(CAREERS) + len(ACTIVE_MONTHS) * (1 + career_index) + month_index


def feature_matrix(cases: list[tuple[str, int, int]]) -> np.ndarray:
    design = np.zeros((len(cases), len(FEATURES)))
    for row_index, (career, month, lag) in enumerate(cases):
        design[row_index, list(feature_indices(career, month))] = 1
        design[row_index, -1] = lag
    return design


def forecast_inputs(observed: dict, origin: int) -> list[tuple[str, int, int]]:
    return [(career, month, observed[origin, month, career]) for month in MONTHS for career in CAREERS]


def fit_ridge(observed: dict, origin: int, alpha: int) -> Ridge:
    keys = [
        (year, month, career)
        for year in range(YEARS.start + 1, origin + 1)
        for month in ACTIVE_MONTHS
        for career in CAREERS
    ]
    design = feature_matrix([
        (career, month, observed[year - 1, month, career])
        for year, month, career in keys
    ])
    return Ridge(alpha=alpha, solver="svd").fit(design, [observed[key] for key in keys])


def sklearn_predictions(model: Ridge, cases: list[tuple[str, int, int]]) -> list[float]:
    active = [(index, case) for index, case in enumerate(cases) if case[1] in ACTIVE_MONTHS]
    values = [0.0] * len(cases)
    for (index, _), prediction in zip(
        active, model.predict(feature_matrix([case for _, case in active])), strict=True,
    ):
        values[index] = float(prediction)
    return values


def counts(values: list[float]) -> list[int]:
    return [max(0, round(value)) for value in values]


def evaluate(rows: list[Indicator], predicted: list[int]) -> dict:
    entries = list(zip(rows, predicted, strict=True))
    return {
        "global": error_metrics(entries),
        "active_months": error_metrics([(row, value) for row, value in entries if row.month in ACTIVE_MONTHS]),
        "by_career": {
            career: {
                "global": error_metrics([(row, value) for row, value in entries if row.career_id == career]),
                "active_months": error_metrics([
                    (row, value) for row, value in entries
                    if row.career_id == career and row.month in ACTIVE_MONTHS
                ]),
            }
            for career in CAREERS
        },
    }


def error_metrics(entries: list[tuple[Indicator, int]]) -> dict:
    errors = [row.applications - predicted for row, predicted in entries]
    return {"n": len(errors), "mae": mean(abs(error) for error in errors),
            "rmse": sqrt(mean(error ** 2 for error in errors))}


def lag_sha256(observed: dict, origin: int, career: str) -> str:
    window = [[f"{origin:04d}-{month:02d}", observed[origin, month, career]] for month in MONTHS]
    return sha256(json_bytes(window)).hexdigest()


def export_parameters(model: Ridge, alpha: int, observed: dict, origin: int, data: dict) -> dict:
    return {
        "schema_version": 1, "algorithm": "ridge", "target": "applications", "seed": SEED,
        "randomized": False, "max_horizon_months": HORIZON, "trained_through": f"{origin}-12",
        "trained_from": f"{YEARS.start + 1}-02",
        "active_months": list(ACTIVE_MONTHS), "features": list(FEATURES), "alpha": alpha,
        "intercept": float(model.intercept_), "coefficients": model.coef_.tolist(),
        "lag_window_sha256_by_career": {career: lag_sha256(observed, origin, career) for career in CAREERS},
        "dataset": data, "versions": training_versions(),
    }


def validate_model(model: dict) -> None:
    coefficients = model.get("coefficients")
    windows = model.get("lag_window_sha256_by_career")
    if (
        model.get("schema_version") != 1 or model.get("algorithm") != "ridge"
        or model.get("target") != "applications" or model.get("features") != list(FEATURES)
        or model.get("active_months") != list(ACTIVE_MONTHS) or model.get("max_horizon_months") != HORIZON
        or model.get("alpha") not in ALPHAS or not finite_number(model.get("intercept"))
        or not isinstance(coefficients, list) or len(coefficients) != len(FEATURES)
        or not all(finite_number(value) for value in coefficients)
        or not isinstance(windows, dict) or set(windows) != set(CAREERS)
        or not all(valid_sha256(digest) for digest in windows.values())
        or model.get("trained_through") not in {f"{year}-12" for year in YEARS}
    ):
        raise ValueError("Estructura o parámetros Ridge incompatibles.")


def predict_json(model: dict, career: str, month: int, lag: int) -> float:
    if month not in ACTIVE_MONTHS:
        return 0.0
    coefficients = model["coefficients"]
    return model["intercept"] + sum(coefficients[index] for index in feature_indices(career, month)) + coefficients[-1] * lag


def verify_parity(model: Ridge, artifact: dict, cases: list[tuple[str, int, int]]) -> dict:
    validate_model(artifact)
    expected = sklearn_predictions(model, cases)
    actual = [predict_json(artifact, *case) for case in cases]
    counts_equal = counts(expected) == counts(actual)
    if not counts_equal or not all(
        isclose(left, right, rel_tol=0, abs_tol=PARITY_ATOL) for left, right in zip(expected, actual, strict=True)
    ):
        raise ValueError("La inferencia JSON no coincide con Ridge.")
    return {"n": len(cases), "absolute_tolerance": PARITY_ATOL, "identical_counts": counts_equal,
            "max_absolute_difference": max(abs(left - right) for left, right in zip(expected, actual, strict=True))}


def benchmark(artifact: dict, cases: list[tuple[str, int, int]]) -> float:
    durations = []
    for _ in range(5):
        started = perf_counter_ns()
        for _ in range(100):
            counts([predict_json(artifact, *case) for case in cases])
        durations.append((perf_counter_ns() - started) / (100 * len(cases) * 1_000))
    return median(durations)


def train(rows: list[Indicator], data: dict, output) -> None:
    observed = {(row.year, row.month, row.career_id): row.applications for row in rows}
    slices = {year: [row for row in rows if row.year == year] for year in YEARS}
    validation = {}
    for alpha in ALPHAS:
        folds = {}
        for origin in VALIDATION_ORIGINS:
            model = fit_ridge(observed, origin, alpha)
            predictions = counts(sklearn_predictions(model, forecast_inputs(observed, origin)))
            folds[str(origin + 1)] = evaluate(slices[origin + 1], predictions)["active_months"]
        validation[alpha] = {"by_year": folds, "mean_active_mae": mean(metrics["mae"] for metrics in folds.values())}
    alpha = min(ALPHAS, key=lambda value: (validation[value]["mean_active_mae"], -value))

    origin = EVALUATION_ORIGIN
    model = fit_ridge(observed, origin, alpha)
    cases = forecast_inputs(observed, origin)
    actual = slices[origin + 1]
    references = {
        "seasonal_naive": evaluate(actual, [lag for _, _, lag in cases]),
        "historical_mean": evaluate(actual, counts([
            mean(observed[year, month, career] for year in range(YEARS.start, origin + 1))
            for career, month, _ in cases
        ])),
    }
    evaluated = evaluate(actual, counts(sklearn_predictions(model, cases)))
    evaluated_model = export_parameters(model, alpha, observed, origin, data)
    evaluation_parity = verify_parity(model, json.loads(json_bytes(evaluated_model)), cases)

    worse = [
        f"{name}/{scope}/{metric}"
        for name, reference in references.items()
        for scope in ("global", "active_months")
        for metric in ("mae", "rmse")
        if evaluated[scope][metric] > reference[scope][metric]
    ]
    if not worse:
        origin = YEARS.stop - 1
        model = fit_ridge(observed, origin, alpha)
    artifact = export_parameters(model, alpha, observed, origin, data)
    metadata = write_json(output / "forecast.json", artifact)
    loaded = verify_written_json(output / metadata["file"], metadata["sha256"])
    artifact_cases = forecast_inputs(observed, origin)
    parity = verify_parity(model, loaded, artifact_cases)
    write_json(output / "forecast_metrics.json", {
        "schema_version": 1, "dataset": data, "versions": training_versions(),
        "selection": {"criterion": "active_mae", "tie_break": "higher_alpha",
                      "validation_origins": list(VALIDATION_ORIGINS), "alphas": validation, "selected_alpha": alpha},
        "evaluation": {"origin": f"{EVALUATION_ORIGIN}-12", "year": EVALUATION_ORIGIN + 1,
                       "ridge": evaluated, **references, "parity": evaluation_parity},
        "parity": parity, "tamper_rejected": True, "artifact": metadata,
        "status": "candidate" if worse else "accepted", "worse_than_reference": worse,
    }, pretty=True)
    print(json.dumps({"model": "ridge", "status": "candidate" if worse else "accepted",
                      "inference_us_per_row_median": benchmark(loaded, artifact_cases)}))


def main() -> None:
    args = training_arguments(__doc__)
    rows, data = read_panel(args.csv, args.catalog)
    with threadpool_limits(limits=1):
        train(rows, data, args.output_dir)


if __name__ == "__main__":
    main()
