"""La misma entrada + semilla producen el mismo modelo y las mismas métricas."""
import csv
import json
import subprocess
import sys
from pathlib import Path

import pytest

SERVICE = Path(__file__).resolve().parents[1]
ROOT = SERVICE.parents[1]


def _test_data(path):
    # Muestra estrictamente sintética, suficiente para probar el entrenamiento.
    headers = ["previous_average", "current_average", "attendance_rate", "subjects_failed",
               "study_hours", "subjects_enrolled", "scholarship", "employment_status", "academic_status"]
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=headers)
        writer.writeheader()
        for i in range(200):
            dropout = i % 5 == 0
            writer.writerow({"previous_average": 64 + i % 25,
                             "current_average": 60 + i % 32 - (8 if dropout else 0),
                             "attendance_rate": 65 + i % 30 - (9 if dropout else 0),
                             "subjects_failed": (i % 4) + int(dropout),
                             "study_hours": 3 + i % 18, "subjects_enrolled": 6,
                             "scholarship": str(bool(i % 2)),
                             "employment_status": str(bool(i % 3)),
                             "academic_status": "Desertor" if dropout else "Graduado"})


@pytest.mark.parametrize("script,metrics", [
    ("train_clustering.py", "clustering_metrics.json"),
    ("train_risk.py", "risk_metrics.json"),
])
def test_training_reproducible(tmp_path, script, metrics):
    input_csv = tmp_path / "synthetic.csv"
    _test_data(input_csv)
    results = []
    for run in ("a", "b"):
        output = tmp_path / run
        completed = subprocess.run(
            [sys.executable, str(ROOT / "ml" / script), "--data", str(input_csv), "--output", str(output)],
            capture_output=True, text=True, timeout=90,
        )
        assert completed.returncode == 0, completed.stderr
        results.append(json.loads((output / metrics).read_text(encoding="utf-8")))
    assert results[0] == results[1]
    assert results[0]["seed"] == 42
    assert results[0]["features"]
    if script == "train_risk.py":
        assert 0 <= results[0]["roc_auc"] <= 1
    else:
        assert 2 <= results[0]["k"] <= 8
