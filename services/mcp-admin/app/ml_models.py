"""Carga e inferencia de los artefactos aprobados de Administrativo."""

import hashlib
import json
import math
import re
import struct
from collections import Counter
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from functools import lru_cache
from pathlib import Path
from typing import get_args

from mcp.server.fastmcp.exceptions import ToolError

from app.career_catalog import CareerId


MODEL_DIR = Path(__file__).resolve().parents[1] / "models_ml"
CAREERS = get_args(CareerId)
ACTIVE_MONTHS = (2, 8)
MAX_HORIZON = 12
SCHEMA_VERSION = 1
_SHA256 = re.compile(r"[0-9a-f]{64}")
# Las huellas aprobadas en la Fase 2 identifican las métricas y, por medio de
# ellas, los artefactos exactos que puede cargar este servicio.
_METRICS_HASHES = {
    "forecast": "394d475b2c2b6acf84fd93eff71f91d63640d8f97adf23a053bf6af95a533e81",
    "anomalies": "279952011102a1fb370cf7884fbfff6d62610cebe3ef5fe37d3269c8b2e56e5e",
}
_TRAINING_VERSIONS = {
    "python": "3.12.16", "scikit-learn": "1.9.1", "numpy": "2.3.4", "scipy": "1.18.1",
    "joblib": "1.6.0", "threadpoolctl": "3.8.0", "narwhals": "2.30.0", "cloudpickle": "3.1.3",
}
_FEATURES = [
    *(f"career_{career}" for career in CAREERS),
    *(f"month_{month:02d}" for month in ACTIVE_MONTHS),
    *(f"career_{career}_month_{month:02d}" for career in CAREERS for month in ACTIVE_MONTHS),
    "applications_lag_12",
]
_FEATURE_INDEX = {feature: index for index, feature in enumerate(_FEATURES)}


def _finite(value) -> bool:
    return type(value) in (int, float) and math.isfinite(value)


def _digest(value) -> bool:
    return isinstance(value, str) and _SHA256.fullmatch(value) is not None


def _read_json(content: bytes) -> dict:
    value = json.loads(content)
    if not isinstance(value, dict):
        raise ValueError("Se esperaba un objeto JSON.")
    return value


def _load_artifact(name: str, algorithm: str) -> tuple[dict, str]:
    metrics_bytes = (MODEL_DIR / f"{name}_metrics.json").read_bytes()
    if hashlib.sha256(metrics_bytes).hexdigest() != _METRICS_HASHES[name]:
        raise ValueError("La huella de las métricas no coincide.")
    metrics = _read_json(metrics_bytes)
    filename = f"{name}.json"
    expected = metrics["artifact"]
    model_bytes = (MODEL_DIR / filename).read_bytes()
    digest = hashlib.sha256(model_bytes).hexdigest()
    if (
        metrics["schema_version"] != SCHEMA_VERSION or metrics["status"] != "accepted"
        or expected["file"] != filename or expected["bytes"] != len(model_bytes)
        or expected["sha256"] != digest
    ):
        raise ValueError("El artefacto no corresponde a las métricas aprobadas.")
    model = _read_json(model_bytes)
    if (
        model["schema_version"] != SCHEMA_VERSION or model["algorithm"] != algorithm
        or model["versions"] != metrics["versions"] or model["versions"] != _TRAINING_VERSIONS
        or model["dataset"] != metrics["dataset"]
        or model["dataset"]["rows"] != 1440
        or not all(_digest(model["dataset"][key]) for key in ("raw_sha256", "normalized_sha256"))
    ):
        raise ValueError("Versión o procedencia incompatible.")
    return model, f"{algorithm}-v{SCHEMA_VERSION}-{digest[:12]}"


@dataclass(frozen=True, slots=True)
class ForecastModel:
    version: str
    cutoff: date
    intercept: float
    coefficients: tuple[float, ...]
    window_hashes: dict[str, str]

    def predict(self, career: str, month: int, lag: int) -> int:
        if month not in ACTIVE_MONTHS:
            return 0
        calendar_month = f"month_{month:02d}"
        active = (f"career_{career}", calendar_month, f"career_{career}_{calendar_month}")
        estimate = self.intercept + sum(self.coefficients[_FEATURE_INDEX[key]] for key in active)
        estimate += self.coefficients[-1] * lag
        return max(0, round(estimate))


def _forecast_model(data: dict, version: str) -> ForecastModel:
    cutoff = date.fromisoformat(data["trained_through"] + "-01")
    coefficients = data["coefficients"]
    windows = data["lag_window_sha256_by_career"]
    if (
        data["features"] != _FEATURES or data["target"] != "applications"
        or data["active_months"] != list(ACTIVE_MONTHS) or data["max_horizon_months"] != MAX_HORIZON
        or not isinstance(coefficients, list) or len(coefficients) != len(_FEATURES)
        or not all(_finite(value) for value in coefficients) or not _finite(data["intercept"])
        or not isinstance(windows, dict) or set(windows) != set(CAREERS)
        or not all(_digest(value) for value in windows.values())
    ):
        raise ValueError("Dimensiones o parámetros Ridge incompatibles.")
    return ForecastModel(version, cutoff, data["intercept"], tuple(coefficients), windows)


def forecast_window_sha256(window: list[list[str | int]]) -> str:
    """Usa la misma codificación canónica que el entrenamiento."""
    encoded = json.dumps(window, ensure_ascii=False, allow_nan=False, separators=(",", ":")) + "\n"
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


Node = tuple[float] | tuple[int, int, float]


@dataclass(frozen=True, slots=True)
class AnomalyModel:
    version: str
    threshold: float
    centers: tuple[float, ...]
    normalizer: float
    trees: tuple[tuple[Node, ...], ...]

    def score(self, month: int, ratio: float) -> tuple[float, bool]:
        residual = ratio - self.centers[month - 1]
        # scikit-learn recorre los árboles con X convertido a float32.
        value = struct.unpack("<f", struct.pack("<f", residual))[0]
        total_depth = 0.0
        for nodes in self.trees:
            node = nodes[0]
            depth = 1
            while len(node) == 3:
                left, right, split = node
                node = nodes[left if value <= split else right]
                depth += 1
            total_depth += depth + node[0] - 1.0
        score = 2.0 ** (-total_depth / self.normalizer)
        return score, residual > 0 and score > self.threshold

    def assess(self, month: int, budget: Decimal, expenses: Decimal) -> tuple[float, float, bool]:
        ratio = float(expenses / budget)
        score, flagged = self.score(month, ratio)
        return ratio, score, flagged


def _tree(nodes: list) -> tuple[Node, ...]:
    if not isinstance(nodes, list) or not nodes:
        raise ValueError("Árbol vacío o incompatible.")
    parents: Counter[int] = Counter()
    for index, node in enumerate(nodes):
        if isinstance(node, list) and len(node) == 1 and _finite(node[0]) and node[0] >= 0:
            continue
        if not isinstance(node, list) or len(node) != 3:
            raise ValueError("Nodo incompatible.")
        left, right, split = node
        if (
            not all(type(child) is int and index < child < len(nodes) for child in (left, right))
            or left == right or not _finite(split)
        ):
            raise ValueError("División de árbol incompatible.")
        parents.update((left, right))
    if len(parents) != len(nodes) - 1 or any(count != 1 for count in parents.values()):
        raise ValueError("El árbol contiene nodos desconectados o compartidos.")
    return tuple(tuple(node) for node in nodes)


def _anomaly_model(data: dict, version: str) -> AnomalyModel:
    centers = data["monthly_centers"]
    trees = data["trees"]
    months = tuple(str(month) for month in range(1, 13))
    if (
        data["score"] != "negative_score_samples" or data["decision"] != "residual > 0 and score > threshold"
        or not isinstance(centers, dict) or set(centers) != set(months)
        or not all(_finite(value) and value >= 0 for value in centers.values())
        or not _finite(data["threshold"]) or not 0 < data["threshold"] <= 1
        or not _finite(data["path_normalizer"]) or data["path_normalizer"] <= 0
        or not isinstance(trees, list) or len(trees) != 100
    ):
        raise ValueError("Dimensiones o parámetros de Isolation Forest incompatibles.")
    return AnomalyModel(
        version, data["threshold"], tuple(centers[month] for month in months),
        data["path_normalizer"], tuple(_tree(tree) for tree in trees),
    )


@lru_cache(maxsize=1)
def load_forecast() -> ForecastModel:
    try:
        return _forecast_model(*_load_artifact("forecast", "ridge"))
    except (OSError, ValueError, KeyError, TypeError, OverflowError):
        raise ToolError("model_unavailable: El modelo de pronóstico no está disponible.") from None


@lru_cache(maxsize=1)
def load_anomalies() -> AnomalyModel:
    try:
        return _anomaly_model(*_load_artifact("anomalies", "isolation_forest"))
    except (OSError, ValueError, KeyError, TypeError, OverflowError):
        raise ToolError("model_unavailable: El modelo de anomalías no está disponible.") from None
