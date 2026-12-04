"""Comprueba integridad y paridad de los JSON aprobados sin reajustarlos."""

import json
from dataclasses import replace
from hashlib import sha256
from math import nextafter

import numpy as np
import pytest
from mcp.server.fastmcp.exceptions import ToolError
from sklearn.linear_model import Ridge

from app import ml_models


LAGS_2025 = {
    "01": (47, 44), "02": (63, 46), "03": (48, 61), "04": (63, 30), "05": (70, 44),
    "06": (35, 55), "07": (56, 67), "08": (44, 50), "09": (44, 32), "10": (40, 48),
}


def approved(name):
    return json.loads((ml_models.MODEL_DIR / f"{name}.json").read_bytes())


def test_ridge_matches_sklearn_using_approved_parameters():
    artifact = approved("forecast")
    model = ml_models.load_forecast()
    reference = Ridge()
    reference.intercept_ = artifact["intercept"]
    reference.coef_ = np.array(artifact["coefficients"])
    reference.n_features_in_ = len(reference.coef_)
    for career, observed in LAGS_2025.items():
        lags = dict(zip((2, 8), observed, strict=True))
        window = [[f"2025-{month:02d}", lags.get(month, 0)] for month in range(1, 13)]
        assert ml_models.forecast_window_sha256(window) == model.window_hashes[career]
        for month in range(1, 13):
            lag = lags.get(month, 0)
            if month in lags:
                active = {f"career_{career}", f"month_{month:02d}", f"career_{career}_month_{month:02d}"}
                encoded = [float(field in active) for field in artifact["features"][:-1]] + [lag]
                expected = max(0, round(reference.predict([encoded])[0]))
            else:
                expected = 0
            assert model.predict(career, month, lag) == expected


def _forest_reference(artifact, feature_values):
    """Recorre en lote los arrays exportados con las operaciones float32 de sklearn."""
    depth_sum = np.zeros(len(feature_values), dtype=np.float64)
    for tree in artifact["trees"]:
        children = np.array([node[:2] if len(node) == 3 else (-1, -1) for node in tree], dtype=int)
        thresholds = np.array([node[2] if len(node) == 3 else 0 for node in tree])
        corrections = np.array([node[0] if len(node) == 1 else 0 for node in tree])
        node_ids = np.zeros(len(feature_values), dtype=int)
        counts = np.ones(len(feature_values), dtype=int)
        moving = np.flatnonzero(children[node_ids, 0] >= 0)
        while moving.size:
            current = node_ids[moving]
            side = (feature_values[moving] > thresholds[current]).astype(int)
            node_ids[moving] = children[current, side]
            counts[moving] += 1
            moving = np.flatnonzero(children[node_ids, 0] >= 0)
        depth_sum += counts + corrections[node_ids] - 1.0
    return np.exp2(-depth_sum / artifact["path_normalizer"])


def test_forest_matches_exported_reference_near_tree_splits_and_threshold():
    artifact = approved("anomalies")
    model = ml_models.load_anomalies()
    month = 3
    center = artifact["monthly_centers"][str(month)]
    splits = np.array([node[2] for tree in artifact["trees"] for node in tree if len(node) == 3], dtype=np.float32)
    probes = np.unique(np.concatenate([
        splits, np.nextafter(splits, np.float32(-np.inf)), np.nextafter(splits, np.float32(np.inf)), [0.0],
    ]))
    ratios = center + probes
    residuals = ratios - center
    references = _forest_reference(artifact, residuals.astype(np.float32))
    results = [model.score(month, float(ratio)) for ratio in ratios]
    scores = [result[0] for result in results]
    flags = [result[1] for result in results]
    assert len(results) == 27684
    np.testing.assert_allclose(scores, references, atol=1e-12, rtol=0)
    np.testing.assert_array_equal(flags, (residuals > 0) & (references > artifact["threshold"]))

    seeded, flagged = model.score(month, 1.45)
    assert flagged and seeded == pytest.approx(0.7235182447398661, abs=1e-12)
    assert replace(model, threshold=nextafter(seeded, 0)).score(month, 1.45)[1]
    assert not replace(model, threshold=seeded).score(month, 1.45)[1]
    assert not replace(model, threshold=nextafter(seeded, 1)).score(month, 1.45)[1]
    assert not model.score(month, 0.01)[1]


@pytest.fixture
def local_model_dir(tmp_path, monkeypatch):
    for path in ml_models.MODEL_DIR.glob("*.json"):
        (tmp_path / path.name).write_bytes(path.read_bytes())
    monkeypatch.setattr(ml_models, "MODEL_DIR", tmp_path)
    ml_models.load_forecast.cache_clear()
    ml_models.load_anomalies.cache_clear()
    yield tmp_path
    ml_models.load_forecast.cache_clear()
    ml_models.load_anomalies.cache_clear()


@pytest.mark.parametrize(("name", "load"), [("forecast", ml_models.load_forecast), ("anomalies", ml_models.load_anomalies)])
def test_cache_starts_empty_and_keeps_success(local_model_dir, name, load):
    assert load.cache_info().currsize == 0
    model = load()
    (local_model_dir / f"{name}.json").unlink()
    assert load() is model
    load.cache_clear()
    with pytest.raises(ToolError, match="^model_unavailable:"):
        load()
    assert load.cache_info().currsize == 0


@pytest.mark.parametrize(("name", "load"), [("forecast", ml_models.load_forecast), ("anomalies", ml_models.load_anomalies)])
@pytest.mark.parametrize("suffix", ["", "_metrics"])
def test_tampered_artifact_or_metrics_are_rejected(local_model_dir, name, load, suffix):
    path = local_model_dir / f"{name}{suffix}.json"
    path.write_bytes(path.read_bytes() + b" ")
    with pytest.raises(ToolError, match="^model_unavailable:"):
        load()


@pytest.mark.parametrize(("name", "load", "changes"), [
    ("forecast", ml_models.load_forecast, {"coefficients": [1]}),
    ("forecast", ml_models.load_forecast, {"intercept": float("nan")}),
    ("forecast", ml_models.load_forecast, {"schema_version": 2}),
    ("forecast", ml_models.load_forecast, {"versions": {"python": "0"}}),
    ("anomalies", ml_models.load_anomalies, {"trees": []}),
    ("anomalies", ml_models.load_anomalies, {"trees": [[[1, 3, 0.0], [0.0]]] * 100}),
    ("anomalies", ml_models.load_anomalies, {"threshold": float("inf")}),
    ("anomalies", ml_models.load_anomalies, {"schema_version": 2}),
])
def test_schema_dimensions_and_versions_are_checked_even_after_integrity(
    local_model_dir, monkeypatch, name, load, changes,
):
    # Permite superar la comprobación de huellas para probar la segunda barrera.
    path = local_model_dir / f"{name}.json"
    content = json.dumps({**json.loads(path.read_bytes()), **changes}).encode()
    path.write_bytes(content)
    metrics_path = local_model_dir / f"{name}_metrics.json"
    metrics = json.loads(metrics_path.read_bytes())
    metrics["artifact"].update(bytes=len(content), sha256=sha256(content).hexdigest())
    metrics_content = json.dumps(metrics).encode()
    metrics_path.write_bytes(metrics_content)
    monkeypatch.setitem(ml_models._METRICS_HASHES, name, sha256(metrics_content).hexdigest())
    with pytest.raises(ToolError, match="^model_unavailable:"):
        load()
