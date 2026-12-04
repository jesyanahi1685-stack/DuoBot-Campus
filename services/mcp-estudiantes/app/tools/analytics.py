"""Graficas agregadas y análisis exploratorios con datos sintéticos de Estudiantes.

Autenticación y plan verificados en el servidor MCP, no en el cliente.
Los límites mínimos de grupo evitan difundir estadísticas de cohortes diminutas.
"""
import json
import math
from pathlib import Path
from typing import Annotated, Literal

import numpy as np
import pymongo
from mcp.server.fastmcp import Context, FastMCP
from mcp.server.fastmcp.exceptions import ToolError
from pydantic import Field
from pymongo.errors import ConfigurationError, ConnectionFailure, PyMongoError
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score
from starlette.concurrency import run_in_threadpool

from app.charts import ChartSpec
from app.db import get_mongo_db
from app.guards import authenticate, authenticated_user, require_premium
from app.tool_meta import tool_meta

Indicador = Literal["student_count", "average_grade", "average_attendance", "average_failed_subjects"]
Agrupacion = Literal["career", "semester", "enrollment_year", "academic_status"]
Tipo = Literal["bar", "line", "pie", "scatter"]
K = Annotated[int, Field(strict=True, ge=2, le=8)]
StudentId = Annotated[int, Field(strict=True, ge=1, le=999999999)]

MIN_GROUP = 10
MAX_STUDENTS = 5000
MODELS = Path(__file__).resolve().parents[2] / "models_ml"

METRICS = {
    "student_count": ("Cantidad de estudiantes", None),
    "average_grade": ("Promedio académico", "$current_average"),
    "average_attendance": ("Asistencia promedio (%)", "$attendance_rate"),
    "average_failed_subjects": ("Materias reprobadas (promedio)", "$subjects_failed"),
}
try:
    CAREER_NAMES = {entry["career_id"]: entry["career"] for entry in json.loads(
        (Path(__file__).resolve().parents[1] / "carreras.json").read_text(encoding="utf-8"))}
except (OSError, ValueError, KeyError):
    CAREER_NAMES = {}

GROUPS = {
    "career": ("Carrera", "$career_id"),
    "semester": ("Semestre", "$semester"),
    "enrollment_year": ("Año de ingreso", "$enrollment_year"),
    "academic_status": ("Estado académico", "$academic_status"),
}


def _load_parameters(filename: str) -> dict:
    try:
        data = json.loads((MODELS / filename).read_text(encoding="utf-8"))
        if data.get("schema_version") != 1 or data.get("seed") != 42:
            raise ValueError("Esquema de modelo incompatible")
        return data
    except (OSError, ValueError, TypeError):
        raise ToolError("model_unavailable: No están disponibles los parámetros del modelo.") from None


def _vector(record: dict, features: list[str]) -> list[float]:
    values = []
    for key in features:
        value = record.get(key)
        if isinstance(value, bool):
            value = float(value)
        try:
            number = float(value)
        except (ValueError, TypeError):
            raise ValueError(f"Dato faltante o inválido: {key}") from None
        if not math.isfinite(number):
            raise ValueError(f"Dato no finito: {key}")
        values.append(number)
    return values


def _normalize_features(rows: list[dict], params: dict) -> np.ndarray:
    try:
        x = np.asarray([_vector(row, params["features"]) for row in rows], dtype=np.float64)
        mean = np.asarray(params["scaler_mean"], dtype=np.float64)
        scale = np.asarray(params["scaler_scale"], dtype=np.float64)
        if x.shape[1] != len(mean) or len(mean) != len(scale) or np.any(scale <= 0):
            raise ValueError("Metadatos incompatibles")
        return (x - mean) / scale
    except (KeyError, IndexError, TypeError, ValueError):
        raise ToolError("invalid_data: Las variables académicas son incompletas o inválidas.") from None


def _query_chart(indicador: Indicador, agrupacion: Agrupacion, tipo: Tipo) -> dict:
    if tipo == "pie" and indicador != "student_count":
        raise ToolError("invalid_combination: La gráfica circular solo admite conteos.")
    if tipo in {"line", "scatter"} and agrupacion not in {"semester", "enrollment_year"}:
        raise ToolError("invalid_combination: Líneas y dispersión requieren un eje numérico.")
    group_label, group_field = GROUPS[agrupacion]
    metric_label, metric_field = METRICS[indicador]
    group = {"_id": group_field, "student_count": {"$sum": 1}}
    if metric_field is not None:
        group["value"] = {"$avg": metric_field}
        group["valid_count"] = {"$sum": {"$cond": [{"$isNumber": metric_field}, 1, 0]}}
    pipeline = [{"$group": group}, {"$sort": {"_id": 1}}]
    try:
        with pymongo.timeout(3):
            with get_mongo_db()["students"].aggregate(pipeline, maxTimeMS=2500) as cursor:
                results = list(cursor)
    except (ConfigurationError, ConnectionFailure):
        raise ToolError("mongo_unavailable: MongoDB no está disponible.") from None
    except PyMongoError:
        raise ToolError("mongo_query_failed: No se pudo generar la gráfica.") from None
    groups = [r for r in results if r.get("_id") is not None and r.get("student_count", 0) >= MIN_GROUP
              and (metric_field is None or r.get("valid_count", 0) >= MIN_GROUP)
              and (metric_field is None or isinstance(r.get("value"), (int, float))
                   and math.isfinite(float(r["value"]))) ]
    if not groups:
        return {"status": "no_data" if not results else "suppressed", "minimum_students": MIN_GROUP}
    x_values = [
        int(r["_id"]) if tipo == "scatter" else
        CAREER_NAMES.get(str(r["_id"]), str(r["_id"])) if agrupacion == "career" else str(r["_id"])
        for r in groups
    ]
    values = [int(r["student_count"]) if metric_field is None else round(float(r["value"]), 2) for r in groups]
    chart = ChartSpec.model_validate({
        "type": tipo,
        "title": f"{metric_label} por {group_label.lower()}",
        "x": {"label": group_label, "values": x_values},
        "series": [{"name": metric_label, "values": values}],
    })
    return {
        "status": "ok", "indicador": indicador, "agrupacion": agrupacion, "tipo": tipo,
        "as_of": "2025-12-31", "minimum_students": MIN_GROUP,
        "excluded_groups": len(results) - len(groups), "chart": chart.model_dump(),
    }


def _query_students() -> list[dict]:
    """Lee como máximo 5001 documentos para detectar un dataset demasiado grande."""
    try:
        with pymongo.timeout(4):
            cursor = get_mongo_db()["students"].find({}, {"_id": 1, "student_id": 1,
                "previous_average": 1, "current_average": 1, "attendance_rate": 1,
                "subjects_failed": 1, "study_hours": 1, "subjects_enrolled": 1,
                "scholarship": 1, "employment_status": 1})
            rows = list(cursor.sort("_id", 1).limit(MAX_STUDENTS + 1))
    except (ConfigurationError, ConnectionFailure):
        raise ToolError("mongo_unavailable: MongoDB no está disponible.") from None
    except PyMongoError:
        raise ToolError("mongo_query_failed: No se pudieron obtener los datos.") from None
    if len(rows) > MAX_STUDENTS:
        raise ToolError("data_limit_exceeded: Máximo 5000 registros para este análisis.")
    return rows


def _run_clustering(k: int) -> dict:
    params = _load_parameters("clustering_parameters.json")
    rows = _query_students()
    if not rows:
        return {"status": "no_data"}
    if len(rows) < max(50, k * MIN_GROUP):
        return {"status": "suppressed", "minimum_students": MIN_GROUP, "minimum_sample": max(50, k * MIN_GROUP)}
    x = _normalize_features(rows, params)
    labels = KMeans(n_clusters=k, random_state=params["seed"], n_init=10).fit_predict(x)
    groups = []
    for index in range(k):
        subset = [rows[i] for i in range(len(rows)) if labels[i] == index]
        if len(subset) < MIN_GROUP:
            return {"status": "suppressed", "minimum_students": MIN_GROUP}
        groups.append({
            "cluster": index, "student_count": len(subset),
            "average_grade": round(float(np.mean([s["current_average"] for s in subset])), 2),
            "average_attendance": round(float(np.mean([s["attendance_rate"] for s in subset])), 2),
            "average_failed_subjects": round(float(np.mean([s["subjects_failed"] for s in subset])), 2),
        })
    silhouette = silhouette_score(x, labels, sample_size=min(1000, len(rows)), random_state=params["seed"])
    return {"status": "ok", "k": k, "student_count": len(rows), "seed": params["seed"],
            "silhouette": round(float(silhouette), 5), "clusters": groups,
            "warning": "Grupos exploratorios sobre datos sintéticos; no implican diagnósticos individuales."}


def _predict_risk(student_id: int) -> dict:
    params = _load_parameters("risk_parameters.json")
    try:
        with pymongo.timeout(3):
            record = get_mongo_db()["students"].find_one({"student_id": student_id},
                {"_id": 0, "academic_status": 1, **{name: 1 for name in params["features"]}})
    except (ConfigurationError, ConnectionFailure):
        raise ToolError("mongo_unavailable: MongoDB no está disponible.") from None
    except PyMongoError:
        raise ToolError("mongo_query_failed: No se pudo consultar el estudiante.") from None
    if record is None:
        return {"status": "no_data", "student_id": student_id}
    if record.get("academic_status") != "Activo":
        return {"status": "not_applicable", "student_id": student_id,
                "message": "La predicción se limita a estudiantes sintéticos activos."}
    x = _normalize_features([record], params)[0]
    try:
        coefs = np.asarray(params["coefficients"], dtype=float)
        if len(x) != len(coefs):
            raise ValueError("Modelo incompatible")
        logit = float(np.dot(x, coefs) + float(params["intercept"]))
        # Logística numéricamente estable.
        probability = math.exp(-np.logaddexp(0, -logit))
    except (ValueError, KeyError, TypeError):
        raise ToolError("model_unavailable: Modelo de riesgo incompatible.") from None
    category = "bajo" if probability < 0.15 else "moderado" if probability < 0.35 else "alto"
    return {"status": "ok", "student_id": student_id,
            "risk_score": round(probability, 4), "risk_level": category,
            "as_of": "2025-12-31", "model": "logistic_regression",
            "warning": "Puntaje ilustrativo con datos sintéticos, no validado para decisiones sobre personas reales."}


def register(mcp: FastMCP) -> None:
    @mcp.tool(meta=tool_meta(
        access={
            "authentication": "jwt",
            "profile_required": False,
            "role": None,
            "plans": None,
        },
        errors={
            "authentication_required": "Falta el JWT o es inválido o vencido.",
            "invalid_combination": "La combinación de indicador, agrupación y tipo de gráfica no es válida.",
            "mongo_unavailable": "MongoDB no está disponible.",
            "mongo_query_failed": "No se pudo agregar el indicador por grupo para la gráfica.",
        },
    ))
    async def generate_chart(ctx: Context, indicador: Indicador, agrupacion: Agrupacion, tipo: Tipo) -> dict:
        """Genera una gráfica agregada de datos sintéticos (indicador × agrupación × tipo).

        Indicadores: student_count, average_grade, average_attendance, average_failed_subjects.
        Agrupación: career, semester, enrollment_year, academic_status.
        Tipo: bar, line, pie, scatter. Pie solo con conteos; line/scatter con eje numérico.
        Requiere JWT válido; disponible para plan gratuito y premium.
        """
        authenticated_user(ctx)
        return await run_in_threadpool(_query_chart, indicador, agrupacion, tipo)

    @mcp.tool(meta=tool_meta(
        access={
            "authentication": "jwt",
            "profile_required": True,
            "role": None,
            "plans": ["premium"],
        },
        errors={
            "authentication_required": "Falta el JWT o es inválido o vencido.",
            "profile_unavailable": "No se pudo comprobar el perfil.",
            "premium_required": "Se requiere el plan Premium.",
            "model_unavailable": "El modelo correspondiente falta o es inválido.",
            "invalid_data": "Las variables académicas son incompletas o inválidas.",
            "mongo_unavailable": "MongoDB no está disponible.",
            "mongo_query_failed": "No se pudieron consultar los registros académicos para el agrupamiento.",
            "data_limit_exceeded": "El análisis admite como máximo 5000 registros.",
        },
    ))
    async def run_clustering(ctx: Context, k: K) -> dict:
        """Premium: segmenta estudiantes sintéticos con K-Means; k entero de 2 a 8.

        Devuelve tamaños y promedios por grupo (mínimo 10), nunca filas individuales.
        Se recalcula con datos actuales de MongoDB y semilla 42, sin reentrenar en el chat.
        """
        profile = authenticate(ctx, create_profile=True)
        require_premium(profile)
        return await run_in_threadpool(_run_clustering, k)

    @mcp.tool(meta=tool_meta(
        access={
            "authentication": "jwt",
            "profile_required": True,
            "role": None,
            "plans": ["premium"],
        },
        errors={
            "authentication_required": "Falta el JWT o es inválido o vencido.",
            "profile_unavailable": "No se pudo comprobar el perfil.",
            "premium_required": "Se requiere el plan Premium.",
            "model_unavailable": "El modelo correspondiente falta o es inválido.",
            "invalid_data": "Las variables académicas son incompletas o inválidas.",
            "mongo_unavailable": "MongoDB no está disponible.",
            "mongo_query_failed": "No se pudo consultar el registro académico del estudiante por ID.",
        },
    ))
    async def predict_risk(ctx: Context, student_id: StudentId) -> dict:
        """Premium: puntaje ilustrativo de riesgo de deserción para un ID sintético activo.

        Requiere plan premium y JWT; no devuelve datos identificatorios ni equivale a un diagnóstico.
        """
        profile = authenticate(ctx, create_profile=True)
        require_premium(profile)
        return await run_in_threadpool(_predict_risk, student_id)

    # Mantener el contrato MCP estricto: sin argumentos desconocidos.
    for tool_function in (generate_chart, run_clustering, predict_risk):
        registered = mcp._tool_manager.get_tool(tool_function.__name__)
        arguments = registered.fn_metadata.arg_model
        arguments.model_config["extra"] = "forbid"
        arguments.model_rebuild(force=True)
        registered.parameters = arguments.model_json_schema(by_alias=True)
