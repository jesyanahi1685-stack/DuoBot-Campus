"""Resumen de cohortes del dataset sintético de Estudiantes."""

from typing import Annotated

import pymongo
from mcp.server.fastmcp import Context, FastMCP
from mcp.server.fastmcp.exceptions import ToolError
from pydantic import Field
from pymongo.errors import ConfigurationError, ConnectionFailure, PyMongoError
from starlette.concurrency import run_in_threadpool

from app.auth import AUTHENTICATION_CODE
from app.career_catalog import CareerId, CareerName, resolve_career_id
from app.db import get_mongo_db
from app.guards import authenticated_user
from app.tool_meta import tool_meta


EnrollmentYear = Annotated[int, Field(strict=True, ge=2014, le=2025)]
DATASET_CUTOFF = "2025-12-31"
MIN_STUDENTS = 10


def _query_summary(career_id: CareerId | None, enrollment_year: int | None) -> dict:
    filters = {"career_id": career_id, "enrollment_year": enrollment_year}
    match = {field: value for field, value in filters.items() if value is not None}
    pipeline = [
        {"$match": match},
        {"$group": {
            "_id": None,
            "student_count": {"$sum": 1},
            "average_grade": {"$avg": "$current_average"},
            "average_attendance": {"$avg": "$attendance_rate"},
            "grade_count": {"$sum": {"$cond": [{"$isNumber": "$current_average"}, 1, 0]}},
            "attendance_count": {"$sum": {"$cond": [{"$isNumber": "$attendance_rate"}, 1, 0]}},
        }},
    ]
    try:
        with pymongo.timeout(2):
            collection = get_mongo_db()["students"]
            with collection.aggregate(pipeline, maxTimeMS=2000) as cursor:
                summary = next(cursor, None)
    except (ConfigurationError, ConnectionFailure):
        raise ToolError("mongo_unavailable: MongoDB no esta disponible.") from None
    except PyMongoError:
        raise ToolError("mongo_query_failed: No se pudo consultar el resumen.") from None

    result = {"as_of": DATASET_CUTOFF, **filters}
    if summary is None:
        return {**result, "status": "no_data"}
    if summary["student_count"] < MIN_STUDENTS:
        return {**result, "status": "suppressed", "minimum_students": MIN_STUDENTS}

    # Un promedio también necesita al menos diez valores numéricos propios.
    grade = summary["average_grade"] if summary["grade_count"] >= MIN_STUDENTS else None
    attendance = summary["average_attendance"] if summary["attendance_count"] >= MIN_STUDENTS else None
    return {
        **result,
        "status": "ok",
        "student_count": summary["student_count"],
        "average_grade": round(grade, 2) if grade is not None else None,
        "average_attendance": round(attendance, 2) if attendance is not None else None,
    }


def register(mcp: FastMCP) -> None:
    @mcp.tool(meta=tool_meta(
        access={
            "authentication": "jwt",
            "profile_required": False,
            "role": None,
            "plans": None,
        },
        errors={
            AUTHENTICATION_CODE: "Falta el JWT o es inválido o vencido.",
            "career_not_found": "El nombre indicado no coincide con una carrera oficial.",
            "career_mismatch": "El nombre y el código corresponden a carreras distintas.",
            "mongo_unavailable": "MongoDB no está disponible.",
            "mongo_query_failed": "No se pudo consultar el resumen.",
        },
    ))
    async def query_dataset_summary(
        ctx: Context,
        career_id: CareerId | None = None,
        enrollment_year: EnrollmentYear | None = None,
        career_name: CareerName | None = None,
    ) -> dict:
        """Resume una cohorte sintética por carrera y año de ingreso. Requiere un JWT válido.

        Usa career_name para el nombre que escribió el usuario y career_id para un código explícito de dos caracteres.
        Omite ambos filtros solo para una consulta general. Ante career_not_found o career_mismatch, pide aclaración.
        El promedio académico y el porcentaje de asistencia se expresan en escala de 0 a 100.
        Un grupo de menos de diez estudiantes devuelve suppressed sin estadísticas.
        """
        authenticated_user(ctx)
        resolved_id = resolve_career_id(career_id, career_name)
        return await run_in_threadpool(_query_summary, resolved_id, enrollment_year)

    # Aplicar el rechazo de campos extra tanto en el esquema MCP como en Pydantic.
    tool = mcp._tool_manager.get_tool(query_dataset_summary.__name__)
    arguments = tool.fn_metadata.arg_model
    arguments.model_config["extra"] = "forbid"
    arguments.model_rebuild(force=True)
    tool.parameters = arguments.model_json_schema(by_alias=True)
