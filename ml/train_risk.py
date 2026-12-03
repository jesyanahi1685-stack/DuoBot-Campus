"""Clasificador de deserción retrospectiva sintética, con métricas en holdout."""
import argparse
import hashlib
import json
from pathlib import Path

import joblib
import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (accuracy_score, confusion_matrix, f1_score,
                             precision_score, recall_score, roc_auc_score)
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from common import DEFAULT_DATA, DEFAULT_OUTPUT, FEATURES, SEED, read_dataset


def train(csv_path: Path = DEFAULT_DATA, output: Path = DEFAULT_OUTPUT) -> dict:
    rows, x = read_dataset(csv_path)
    # Activo = caso censurado: todavía no se sabe si desertará.
    observed = [(idx, row["academic_status"]) for idx, row in enumerate(rows)
                if row.get("academic_status") in ("Graduado", "Desertor")]
    if len(observed) < 50:
        raise ValueError("Hay menos de 50 estudiantes con resultado histórico conocido.")
    indices, states = zip(*observed)
    labels = np.asarray([int(state == "Desertor") for state in states])
    if min(np.bincount(labels, minlength=2)) < 10:
        raise ValueError("Cada clase necesita al menos 10 muestras para evaluación.")
    X_train, X_test, y_train, y_test = train_test_split(
        x[list(indices)], labels, test_size=0.2, random_state=SEED, stratify=labels
    )
    pipeline = Pipeline([
        ("scaler", StandardScaler()),
        ("model", LogisticRegression(max_iter=1000, random_state=SEED)),
    ])
    pipeline.fit(X_train, y_train)
    proba = pipeline.predict_proba(X_test)[:, 1]
    # Umbral operativo explícito para priorizar sensibilidad en este ejemplo sintético.
    threshold = 0.20
    predicted = (proba >= threshold).astype(int)
    metrics = {
        "model": "logistic_regression", "seed": SEED,
        "features": list(FEATURES), "samples_total": len(rows),
        "samples_labeled": len(labels), "samples_active_excluded": len(rows) - len(labels),
        "train_count": len(y_train), "test_count": len(y_test),
        "positive_class": "Desertor", "negative_class": "Graduado",
        "decision_threshold": threshold,
        "desertor_prevalence_test": round(float(y_test.mean()), 5),
        "accuracy": round(float(accuracy_score(y_test, predicted)), 5),
        "precision": round(float(precision_score(y_test, predicted, zero_division=0)), 5),
        "recall": round(float(recall_score(y_test, predicted, zero_division=0)), 5),
        "f1": round(float(f1_score(y_test, predicted, zero_division=0)), 5),
        "roc_auc": round(float(roc_auc_score(y_test, proba)), 5),
        "confusion_matrix_tn_fp_fn_tp": [int(v) for v in confusion_matrix(y_test, predicted).ravel()],
        "dataset_sha256": hashlib.sha256(csv_path.read_bytes()).hexdigest(),
        "note": "Solo datos sintéticos; no validado para decisiones sobre alumnos reales. Los activos están censurados.",
    }
    output.mkdir(parents=True, exist_ok=True)
    joblib.dump({"pipeline": pipeline, "features": list(FEATURES), "seed": SEED}, output / "risk.joblib")
    scaler = pipeline.named_steps["scaler"]
    classifier = pipeline.named_steps["model"]
    parameters = {"schema_version": 1, "seed": SEED, "features": list(FEATURES),
                  "scaler_mean": scaler.mean_.tolist(), "scaler_scale": scaler.scale_.tolist(),
                  "coefficients": classifier.coef_[0].tolist(),
                  "intercept": float(classifier.intercept_[0])}
    (output / "risk_parameters.json").write_text(
        json.dumps(parameters, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (output / "risk_metrics.json").write_text(json.dumps(metrics, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return metrics


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--data", type=Path, default=DEFAULT_DATA)
    p.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    a = p.parse_args()
    print(json.dumps(train(a.data, a.output), ensure_ascii=False, indent=2))
