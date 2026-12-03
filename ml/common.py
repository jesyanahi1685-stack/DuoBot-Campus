"""Esquema único para entrenar modelos con datos sintéticos de DuoBot."""
import csv
from pathlib import Path

import numpy as np

SEED = 42
REPO = Path(__file__).resolve().parents[1]
DEFAULT_DATA = REPO / "data" / "raw" / "estudiantes.csv"
DEFAULT_OUTPUT = REPO / "services" / "mcp-estudiantes" / "models_ml"
# No usar academic_status, exit_date ni fechas: filtrarían el resultado a predecir.
FEATURES = (
    "previous_average", "current_average", "attendance_rate",
    "subjects_failed", "study_hours", "subjects_enrolled",
    "scholarship", "employment_status",
)


def feature_vector(record: dict) -> list[float]:
    """Convierte un registro CSV o Mongo en las variables conocidas en el corte."""
    result = []
    for name in FEATURES:
        value = record.get(name)
        if name in ("scholarship", "employment_status"):
            if isinstance(value, bool):
                value = float(value)
            elif isinstance(value, str) and value.lower() in {"true", "false"}:
                value = float(value.lower() == "true")
            else:
                raise ValueError(f"Variable inválida: {name}")
        try:
            num = float(value)
        except (TypeError, ValueError):
            raise ValueError(f"Variable inválida: {name}") from None
        if not np.isfinite(num):
            raise ValueError(f"Variable no finita: {name}")
        result.append(num)
    return result


def read_dataset(csv_path: Path) -> tuple[list[dict], np.ndarray]:
    if not csv_path.is_file():
        raise FileNotFoundError(
            f"Falta {csv_path}. Genera el CSV con: python data/seed/estudiantes/generate_students.py"
        )
    with csv_path.open(newline="", encoding="utf-8-sig") as handle:
        rows = list(csv.DictReader(handle))
    if len(rows) < 50:
        raise ValueError("Se necesitan al menos 50 filas para entrenar; la muestra de 20 filas no basta.")
    x = np.asarray([feature_vector(row) for row in rows], dtype=np.float64)
    return rows, x
