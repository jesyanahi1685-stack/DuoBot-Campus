"""Gráficas e inferencias sobre los indicadores sintéticos de Administrativo."""

import math
from datetime import date
from decimal import Decimal, InvalidOperation
from itertools import product
from typing import Annotated, Literal

import pymongo
from mcp.server.fastmcp import Context, FastMCP
from mcp.server.fastmcp.exceptions import ToolError
from pydantic import Field
from pymongo.errors import ConfigurationError, ConnectionFailure, PyMongoError
from starlette.concurrency import run_in_threadpool

from app import ml_models
from app.auth import AUTHENTICATION_CODE
from app.career_catalog import CareerName, resolve_career_id
from app.charts import ChartAxis, ChartSeries, ChartSpec
from app.db import get_mongo_db
from app.guards import authenticate, require_premium, require_role
from app.tools.admin_indicators import FLOW_FIELDS, MONEY_FIELDS, SNAPSHOT_FIELDS, Month, Year


Indicator = Literal[*FLOW_FIELDS, *MONEY_FIELDS, *SNAPSHOT_FIELDS]
Grouping = Literal["month", "career"]
ChartKind = ChartSpec.model_fields["type"].annotation
Horizon = Annotated[int, Field(strict=True, ge=1, le=ml_models.MAX_HORIZON)]
_MONTHS = tuple(range(1, 13))
_CAREERS = ml_models.CAREERS
_CENT = Decimal("0.01")
_LABELS = {
    "applications": "Solicitudes de admisión",
    "admitted": "Admisiones",
    "new_enrollments": "Nuevas inscripciones",
    "dropouts": "Bajas",
    "graduates": "Egresos",
    "budget_mxn": "Presupuesto (MXN)",
    "expenses_mxn": "Gasto (MXN)",
    "total_enrollment": "Matrícula",
    "scholarships": "Becas activas",
    "capacity": "Capacidad",
    "teachers": "Docentes",
}
_CHART_KINDS = {"month": ("bar", "line", "scatter"), "career": ("bar", "pie")}
_ADMIN_ACCESS = {"authentication": "jwt", "profile_required": True, "role": "admin", "plans": ["free", "premium"]}
_PREMIUM_ACCESS = {**_ADMIN_ACCESS, "plans": ["premium"]}
_COMMON_ERRORS = {
    AUTHENTICATION_CODE: "Falta el JWT o es inválido o vencido.",
    "permission_denied": "El perfil no existe o carece del rol requerido.",
    "profile_unavailable": "No se pudo comprobar el perfil.",
    "career_not_found": "El código o nombre oficial de la carrera no existe.",
    "mongo_unavailable": "MongoDB no está disponible.",
    "mongo_query_failed": "Falló la consulta de indicadores.",
    "data_invalid": "Los indicadores contienen datos malformados.",
}
_ML_ERRORS = {
    "premium_required": "Se requiere el plan Premium.",
    "model_unavailable": "El modelo correspondiente falta o es inválido.",
}


def _meta(access: dict, errors: dict) -> dict:
    return {"duobot": {
        "version": 1,
        "access": access,
        "errors": [{"code": code, "description": description} for code, description in errors.items()],
    }}


def _authorize(ctx: Context, access: dict) -> None:
    profile = authenticate(ctx)
    require_role(profile, access["role"])
    if access["plans"] == ["premium"]:
        require_premium(profile)


def _career(career: str | None) -> str | None:
    if career is None:
        return None
    code = career.strip()
    if code in _CAREERS:
        return resolve_career_id(code, None)
    return resolve_career_id(None, career)


def _fetch(query: dict, fields: tuple[str, ...], limit: int, *, sort=()) -> list[dict]:
    projection = {"_id": 0, **dict.fromkeys(("year", "month", "career_id", *fields), 1)}
    try:
        with pymongo.timeout(2):
            collection = get_mongo_db()["admin_indicators"]
            with collection.find(query, projection, max_time_ms=2000) as cursor:
                if sort:
                    cursor.sort(list(sort))
                return list(cursor.limit(limit))
    except (ConfigurationError, ConnectionFailure):
        raise ToolError("mongo_unavailable: MongoDB no está disponible.") from None
    except PyMongoError:
        raise ToolError("mongo_query_failed: No se pudieron consultar los indicadores.") from None


def _invalid_data() -> ToolError:
    return ToolError("data_invalid: Los indicadores contienen valores o claves incompatibles.")


def _integer(row: dict, name: str) -> int:
    value = row.get(name)
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise _invalid_data()
    return int(value)


def _money(row: dict, name: str) -> Decimal:
    value = row.get(name)
    if isinstance(value, bool) or not isinstance(value, (float, int)) or not math.isfinite(value) or value < 0:
        raise _invalid_data()
    try:
        amount = Decimal(str(value))
        if amount != amount.quantize(_CENT):
            raise _invalid_data()
    except InvalidOperation:
        raise _invalid_data() from None
    return amount


def _date(row: dict) -> date:
    year, month = _integer(row, "year"), _integer(row, "month")
    try:
        return date(year, month, 1)
    except ValueError:
        raise _invalid_data() from None


def _period(value: date) -> str:
    return value.isoformat()[:7]


def _offset(value: date, months: int) -> date:
    year, index = divmod(value.year * 12 + value.month - 1 + months, 12)
    return date(year, index + 1, 1)


def _panel(year: int, months: tuple, careers: tuple, fields: tuple) -> tuple[dict, list[dict]]:
    expected = list(product(months, careers))
    query = {"year": year, "month": {"$in": list(months)}, "career_id": {"$in": list(careers)}}
    rows = _fetch(query, fields, len(expected) + 1)
    keys = set(expected)
    indexed = {}
    for row in rows:
        period = _date(row)
        career = row.get("career_id")
        if not isinstance(career, str) or period.year != year:
            raise _invalid_data()
        key = (period.month, career)
        if key not in keys or key in indexed:
            raise _invalid_data()
        indexed[key] = row
    missing = [{"month": month, "career_id": career} for month, career in expected if (month, career) not in indexed]
    return indexed, missing


def _chart_combination(group_by: Grouping, chart_type: ChartKind, career: str | None, month: int | None) -> None:
    if (
        chart_type not in _CHART_KINDS[group_by]
        or (group_by == "month" and month is not None)
        or (group_by == "career" and career is not None)
    ):
        raise ToolError("invalid_chart_combination: Combina mes con bar, line o scatter y filtro de carrera; "
                        "o carrera con bar o pie y filtro de mes.")


def _generate_chart(indicator: Indicator, group_by: Grouping, chart_type: ChartKind,
                    year: int, career: str | None, month: int | None) -> dict:
    careers = (career,) if career is not None else _CAREERS
    if group_by == "career" and month is None and indicator in SNAPSHOT_FIELDS:
        months = (12,)
    else:
        months = (month,) if month is not None else _MONTHS
    rows, missing = _panel(year, months, careers, (indicator,))
    money = indicator in MONEY_FIELDS
    values = {key: _money(row, indicator) if money else _integer(row, indicator) for key, row in rows.items()}
    by_month = group_by == "month"
    groups = {
        label: [(label, item) for item in careers] if by_month else [(item, label) for item in months]
        for label in (months if by_month else careers)
    }
    group_key = "month" if by_month else "career_id"
    data = []
    for label, keys in groups.items():
        if all(key in values for key in keys):
            subtotal = sum(values[key] for key in keys)
            data.append({group_key: label, "value": float(subtotal) if money else subtotal})
    title = f"{_LABELS[indicator]} · {year}"
    if month is not None:
        title += f"-{month:02d}"
    if career is not None:
        title += f" · Carrera {career}"
    result = {
        "year": year, "indicator": indicator, "group_by": group_by, "chart_type": chart_type,
        "career_id": career, "month": month, "summary": title, "data": data, "missing": missing,
        "status": ("partial" if missing else "ok") if rows else "no_data",
    }
    if not data:
        return result
    if chart_type == "pie" and not any(point["value"] > 0 for point in data):
        return {**result, "status": "no_data", "reason": "zero_total"}
    chart = ChartSpec(
        type=chart_type, title=title,
        x=ChartAxis(label="Mes" if by_month else "Carrera (código)", values=[point[group_key] for point in data]),
        series=[ChartSeries(name=_LABELS[indicator], values=[point["value"] for point in data])],
    )
    return {**result, "chart": chart.model_dump(mode="json")}


def _mismatch() -> ToolError:
    return ToolError("model_data_mismatch: El corte o la ventana observada difieren del artefacto aprobado.")


def _forecast_demand(career: str, months: int) -> dict:
    model = ml_models.load_forecast()
    rows = _fetch({"career_id": career}, ("applications",), ml_models.MAX_HORIZON,
                  sort=(("year", -1), ("month", -1)))
    observed = {}
    for row in rows:
        period = _date(row)
        if row.get("career_id") != career or period in observed:
            raise _invalid_data()
        observed[period] = row
    latest = max(observed, default=None)
    result = {
        "career_id": career, "as_of": _period(latest) if latest else None, "target": "applications",
        "model_version": model.version, "method": "ridge", "predictions": [],
        "summary": "Pronóstico académico a partir del último periodo disponible en el dataset sintético.",
    }
    if latest is None:
        return {**result, "status": "no_data", "reason": "no_history"}
    if latest != model.cutoff:
        raise _mismatch()
    periods = [_offset(latest, offset) for offset in range(1 - ml_models.MAX_HORIZON, 1)]
    missing = [_period(period) for period in periods if period not in observed]
    if missing:
        return {**result, "status": "no_data", "reason": "incomplete_history", "missing": missing}
    lagged = {period: _integer(observed[period], "applications") for period in periods}
    window = [[_period(period), lagged[period]] for period in periods]
    if ml_models.forecast_window_sha256(window) != model.window_hashes[career]:
        raise _mismatch()
    predictions = [
        {"period": _period(_offset(period, ml_models.MAX_HORIZON)),
         "applications": model.predict(career, period.month, lagged[period])}
        for period in periods[:months]
    ]
    return {**result, "status": "ok", "predictions": predictions}


def _detect_anomalies(year: int, career: str | None) -> dict:
    model = ml_models.load_anomalies()
    careers = (career,) if career is not None else _CAREERS
    rows, missing = _panel(year, _MONTHS, careers, ("record_id", *MONEY_FIELDS))
    alerts = []
    unscored = []
    record_ids = set()
    for (month, career_id), row in rows.items():
        record_id = _integer(row, "record_id")
        if record_id == 0 or record_id in record_ids:
            raise _invalid_data()
        record_ids.add(record_id)
        budget, expenses = (_money(row, field) for field in MONEY_FIELDS)
        identity = {"record_id": record_id, "career_id": career_id, "period": f"{year}-{month:02d}"}
        if budget == 0:
            unscored.append({**identity, "reason": "zero_budget"})
            continue
        ratio, score, flagged = model.assess(month, budget, expenses)
        if flagged:
            alerts.append({**identity, "budget_mxn": float(budget), "expenses_mxn": float(expenses),
                           "ratio": ratio, "score": score, "threshold": model.threshold})
    scored = len(rows) - len(unscored)
    status = "no_data" if not scored else ("partial" if missing or unscored else "ok")
    result = {
        "year": year, "career_id": career, "model_version": model.version, "threshold": model.threshold,
        "status": status, "summary": "Alertas exploratorias en datos sintéticos. Requieren revisión financiera.",
        "coverage": {"expected": len(_MONTHS) * len(careers), "observed": len(rows), "scored": scored},
        "missing": missing, "unscored": sorted(unscored, key=lambda row: (row["period"], row["career_id"])),
        "alerts": sorted(alerts, key=lambda row: (-row["score"], row["period"], row["career_id"])),
    }
    if status == "no_data":
        result["reason"] = "no_scorable_rows" if rows else "no_observations"
    return result


def register(mcp: FastMCP) -> None:
    @mcp.tool(meta=_meta(_ADMIN_ACCESS, {
        **_COMMON_ERRORS, "invalid_chart_combination": "El agrupamiento no admite el tipo de gráfica o el filtro.",
    }))
    async def generate_chart(
        ctx: Context, indicator: Indicator, group_by: Grouping, chart_type: ChartKind, year: Year,
        career: CareerName | None = None, month: Month | None = None,
    ) -> dict:
        """Grafica indicadores sintéticos. Requiere rol admin, plan Free o Premium.

        Agrupa por month con bar, line o scatter y una carrera opcional. Agrupa por career
        con bar o pie y un mes opcional. Usa un código de dos caracteres o un nombre oficial.
        Para inventarios anuales usa el cierre de diciembre. Los grupos incompletos se omiten.
        """
        await run_in_threadpool(_authorize, ctx, _ADMIN_ACCESS)
        _chart_combination(group_by, chart_type, career, month)
        return await run_in_threadpool(_generate_chart, indicator, group_by, chart_type, year, _career(career), month)

    @mcp.tool(meta=_meta(_PREMIUM_ACCESS, {
        **_COMMON_ERRORS, **_ML_ERRORS, "model_data_mismatch": "El corte o los rezagos difieren del modelo aprobado.",
    }))
    async def forecast_demand(ctx: Context, career: CareerName, months: Horizon) -> dict:
        """Pronostica solicitudes sintéticas de una carrera desde el corte del dataset.

        Requiere rol admin y plan Premium. Usa el código de dos caracteres o el nombre oficial
        de la carrera y un horizonte de 1 a 12 meses. El corte puede diferir de la fecha actual.
        """
        await run_in_threadpool(_authorize, ctx, _PREMIUM_ACCESS)
        return await run_in_threadpool(_forecast_demand, _career(career), months)

    @mcp.tool(meta=_meta(_PREMIUM_ACCESS, {**_COMMON_ERRORS, **_ML_ERRORS}))
    async def detect_anomalies(ctx: Context, year: Year, career: CareerName | None = None) -> dict:
        """Señala gastos atípicos en indicadores sintéticos. Requiere rol admin y plan Premium.

        Usa un año histórico y, opcionalmente, el código de dos caracteres o el nombre oficial de una carrera.
        Las alertas exploran desviaciones y requieren revisión financiera.
        """
        await run_in_threadpool(_authorize, ctx, _PREMIUM_ACCESS)
        return await run_in_threadpool(_detect_anomalies, year, _career(career))

    # FastMCP genera el modelo de argumentos a partir de cada firma.
    for function in (generate_chart, forecast_demand, detect_anomalies):
        tool = mcp._tool_manager.get_tool(function.__name__)
        arguments = tool.fn_metadata.arg_model
        arguments.model_config["extra"] = "forbid"
        arguments.model_rebuild(force=True)
        tool.parameters = arguments.model_json_schema(by_alias=True)
