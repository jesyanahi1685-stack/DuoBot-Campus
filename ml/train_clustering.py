"""Entrena K-Means de forma reproducible y guarda modelo y métricas JSON."""
import argparse
import hashlib
import json
from pathlib import Path

import joblib
from sklearn.cluster import KMeans
from sklearn.metrics import davies_bouldin_score, silhouette_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from common import DEFAULT_DATA, DEFAULT_OUTPUT, FEATURES, SEED, read_dataset


def train(csv_path: Path = DEFAULT_DATA, output: Path = DEFAULT_OUTPUT, k: int = 3) -> dict:
    if not 2 <= k <= 8:
        raise ValueError("k debe estar entre 2 y 8.")
    rows, x = read_dataset(csv_path)
    if len(rows) < max(50, k * 10):
        raise ValueError("Dataset insuficiente para formar grupos representativos.")
    pipeline = Pipeline([
        ("scaler", StandardScaler()),
        ("model", KMeans(n_clusters=k, n_init=10, random_state=SEED)),
    ])
    labels = pipeline.fit_predict(x)
    scaled = pipeline.named_steps["scaler"].transform(x)
    # Submuestreo con semilla fija para evitar una matriz de distancias enorme.
    silhouette = silhouette_score(scaled, labels, sample_size=min(1000, len(rows)), random_state=SEED)
    metrics = {
        "model": "kmeans", "seed": SEED, "k": k,
        "features": list(FEATURES), "samples": len(rows),
        "cluster_counts": {str(i): int((labels == i).sum()) for i in range(k)},
        "silhouette": round(float(silhouette), 5),
        "davies_bouldin": round(float(davies_bouldin_score(scaled, labels)), 5),
        "dataset_sha256": hashlib.sha256(csv_path.read_bytes()).hexdigest(),
        "note": "Agrupamientos exploratorios sobre registros sintéticos; no son diagnósticos.",
    }
    output.mkdir(parents=True, exist_ok=True)
    joblib.dump({"pipeline": pipeline, "features": list(FEATURES), "seed": SEED, "k": k}, output / "clustering.joblib")
    scaler = pipeline.named_steps["scaler"]
    centers = pipeline.named_steps["model"].cluster_centers_
    parameters = {"schema_version": 1, "seed": SEED, "features": list(FEATURES),
                  "training_k": k, "scaler_mean": scaler.mean_.tolist(),
                  "scaler_scale": scaler.scale_.tolist(), "centers": centers.tolist()}
    (output / "clustering_parameters.json").write_text(
        json.dumps(parameters, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (output / "clustering_metrics.json").write_text(json.dumps(metrics, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return metrics


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--data", type=Path, default=DEFAULT_DATA)
    p.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    p.add_argument("--k", type=int, default=3)
    a = p.parse_args()
    print(json.dumps(train(a.data, a.output, a.k), ensure_ascii=False, indent=2))
