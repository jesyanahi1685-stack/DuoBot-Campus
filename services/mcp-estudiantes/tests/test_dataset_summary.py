import asyncio
import csv
import json
import os
import time
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace
from typing import get_args
from unittest.mock import Mock
from uuid import UUID

import httpx
import jwt
import pytest
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client
from pymongo.errors import OperationFailure, ServerSelectionTimeoutError

from app import chat, db, guards
from app.career_catalog import CareerId, resolve_career_id
from app.config import settings
from app.models import Profile
from app.tools import dataset_summary


SERVICE = Path(__file__).resolve().parents[1]
DATA = SERVICE.parents[1] / "data"
TOOL = "query_dataset_summary"


async def _mcp(url, token, tool=None, args=None):
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    async with streamablehttp_client(url, headers=headers) as (read, write, _):
        async with ClientSession(read, write) as session:
            await session.initialize()
            if tool is None:
                return {t.name: t for t in (await session.list_tools()).tools}
            return await session.call_tool(tool, args or {})


def _call(url, token, **args):
    return asyncio.run(_mcp(url, token, TOOL, args))


def _data(result):
    assert not result.isError, result.content
    return json.loads(result.content[0].text)


@pytest.fixture
def make_token(monkeypatch):
    secret = "student-jwt-signing-secret-for-local-tests"
    monkeypatch.setattr(settings, "supabase_jwt_secret", secret)

    def encode(sub="test-student", expires_in=300):
        claims = {
            "aud": "authenticated",
            "iss": f"{settings.supabase_url.rstrip('/')}/auth/v1",
            "exp": int(time.time()) + expires_in,
        }
        if sub is not None:
            claims["sub"] = sub
        return jwt.encode(claims, secret, algorithm="HS256")

    return encode


@pytest.fixture
def mongo(monkeypatch):
    collection = Mock()
    connect = Mock(return_value={"students": collection})
    monkeypatch.setattr(dataset_summary, "get_mongo_db", connect)
    return SimpleNamespace(collection=collection, connect=connect)


def test_discovery_and_catalog(live_server):
    tools = asyncio.run(_mcp(live_server, None))
    assert {"ping", TOOL} <= tools.keys()
    tool = tools[TOOL]
    metadata = tool.model_dump(by_alias=True)["_meta"]["duobot"]
    assert metadata["version"] == 1
    assert metadata["access"] == {
        "authentication": "jwt",
        "profile_required": False,
        "role": None,
        "plans": None,
    }
    assert [(error["code"], error["description"]) for error in metadata["errors"]] == [
        ("authentication_required", "Falta el JWT o es inválido o vencido."),
        ("career_not_found", "El nombre indicado no coincide con una carrera oficial."),
        ("career_mismatch", "El nombre y el código corresponden a carreras distintas."),
        ("mongo_unavailable", "MongoDB no está disponible."),
        ("mongo_query_failed", "No se pudo consultar el resumen."),
    ]
    schema = tool.inputSchema
    assert schema["additionalProperties"] is False
    assert not schema.get("required")
    properties = schema["properties"]
    assert set(properties) == {"career_id", "enrollment_year", "career_name"}
    assert not asyncio.run(_mcp(live_server, None, "ping")).isError
    catalog = json.loads((DATA / "seed" / "shared" / "carreras.json").read_text(encoding="utf-8"))
    assert {career["career_id"] for career in catalog} == set(get_args(CareerId))
    assert {"type": "string", "enum": list(get_args(CareerId))} in properties["career_id"]["anyOf"]
    for career in catalog:
        assert resolve_career_id(None, career["career"]) == career["career_id"]


@pytest.mark.parametrize("kind", ["missing", "invalid", "expired", "no_subject", "empty_subject"])
def test_requires_authentication(live_server, make_token, mongo, kind):
    tokens = {
        "missing": None,
        "invalid": "invalid-token",
        "expired": make_token(expires_in=-60),
        "no_subject": make_token(sub=None),
        "empty_subject": make_token(sub=""),
    }
    result = _call(live_server, tokens[kind], career_name="Ingeniería Ambiental")
    assert result.isError and "authentication_required" in result.content[0].text
    mongo.connect.assert_not_called()


def test_valid_jwt_does_not_require_a_profile(live_server, make_token, mongo, monkeypatch):
    user_id = "dataset-summary-without-profile"
    with db.SessionLocal() as session:
        assert session.get(Profile, user_id) is None
    profile_session = Mock(side_effect=AssertionError("El resumen no debe abrir una sesión SQL."))
    monkeypatch.setattr(guards, "SessionLocal", profile_session)
    mongo.collection.aggregate.return_value = nullcontext(iter(()))

    result = _data(_call(live_server, make_token(sub=user_id)))

    assert result["status"] == "no_data"
    mongo.connect.assert_called_once_with()
    profile_session.assert_not_called()
    with db.SessionLocal() as session:
        assert session.get(Profile, user_id) is None


@pytest.mark.parametrize("args", [
    {"career_id": "11"}, {"career_id": 2}, {"career_id": "2"}, {"career_id": {"$ne": "01"}},
    {"career_name": 2}, {"enrollment_year": 2013},
    {"enrollment_year": "2025"}, {"enrollment_year": True}, {"collection": "students"}, {"student_id": 100001},
])
def test_rejects_invalid_arguments(live_server, make_token, mongo, args):
    result = _call(live_server, make_token(), **args)
    assert result.isError and "validation error" in result.content[0].text.lower()
    mongo.connect.assert_not_called()


@pytest.mark.parametrize("args, error", [
    ({"career_name": "Ingeniería Ambiental"}, "career_not_found"),
    ({"career_name": "Electrónica"}, "career_not_found"),
    ({"career_name": ""}, "career_not_found"),
    ({"career_name": "Ingeniería Ambiental", "career_id": "02"}, "career_not_found"),
    ({"career_name": "Ingeniería Electrónica", "career_id": "06"}, "career_mismatch"),
])
def test_career_errors_do_not_query_mongo(live_server, make_token, mongo, args, error):
    result = _call(live_server, make_token(), **args)
    assert result.isError and error in result.content[0].text
    mongo.connect.assert_not_called()


@pytest.mark.parametrize("count, grade_count, expected", [
    (0, 0, {"status": "no_data"}),
    (9, 9, {"status": "suppressed", "minimum_students": 10}),
    (10, 10, {"status": "ok", "student_count": 10, "average_grade": 87.54, "average_attendance": 91.25}),
    (10, 9, {"status": "ok", "student_count": 10, "average_grade": None, "average_attendance": 91.25}),
])
def test_summary_privacy(live_server, make_token, mongo, count, grade_count, expected):
    groups = [{
        "student_count": count, "grade_count": grade_count, "attendance_count": count,
        "average_grade": 87.542, "average_attendance": 91.25,
    }] if count else []
    for career_filter in ({"career_id": "01"}, {"career_name": "  INGENIERIA EN SISTEMAS COMPUTACIONALES  "}):
        mongo.collection.aggregate.return_value = nullcontext(iter(groups))
        result = _data(_call(live_server, make_token(), **career_filter, enrollment_year=2025))
        assert result == {"as_of": "2025-12-31", "career_id": "01", "enrollment_year": 2025, **expected}
        pipeline, kwargs = mongo.collection.aggregate.call_args
        assert pipeline[0][0] == {"$match": {"career_id": "01", "enrollment_year": 2025}}
        assert kwargs == {"maxTimeMS": 2000}


def test_summary_without_career_filter(live_server, make_token, mongo):
    mongo.collection.aggregate.return_value = nullcontext(iter(()))
    result = _data(_call(live_server, make_token(), enrollment_year=2025))
    assert result == {"as_of": "2025-12-31", "career_id": None, "enrollment_year": 2025, "status": "no_data"}
    assert mongo.collection.aggregate.call_args.args[0][0] == {"$match": {"enrollment_year": 2025}}


@pytest.mark.parametrize("error, code", [
    (ServerSelectionTimeoutError, "mongo_unavailable"), (OperationFailure, "mongo_query_failed"),
])
def test_mongo_errors(live_server, make_token, mongo, error, code):
    mongo.collection.aggregate.side_effect = error("internal detail")
    result = _call(live_server, make_token())
    assert result.isError and code in result.content[0].text
    assert "internal detail" not in result.content[0].text


def test_chat_queries_career_by_name(live_server, make_token, mongo, monkeypatch):
    mongo.collection.aggregate.return_value = nullcontext(iter([{"student_count": 9}]))
    calls = []

    async def create(**kwargs):
        calls.append(kwargs)
        if len(calls) == 1:
            tool = next(tool for tool in kwargs["tools"] if tool["name"] == TOOL)
            assert "career_name" in tool["input_schema"]["properties"]
            assert "career_mismatch" in tool["description"]
            query = SimpleNamespace(
                type="tool_use", id="tu_1", name=TOOL,
                input={"enrollment_year": 2025, "career_name": "Ingeniería Electrónica"},
            )
            return SimpleNamespace(stop_reason="tool_use", content=[query])
        tool_result = kwargs["messages"][-1]["content"][0]
        assert not tool_result["is_error"]
        assert json.loads(tool_result["content"]) == {
            "as_of": "2025-12-31", "career_id": "02", "enrollment_year": 2025,
            "status": "suppressed", "minimum_students": 10,
        }
        reply = SimpleNamespace(type="text", text="La cohorte es demasiado pequeña para mostrar sus estadísticas.")
        return SimpleNamespace(stop_reason="end_turn", content=[reply])

    monkeypatch.setattr(chat, "AsyncAnthropic", lambda **_: SimpleNamespace(messages=SimpleNamespace(create=create)))
    monkeypatch.setattr(settings, "anthropic_api_key", "local-test")
    monkeypatch.setattr(settings, "mcp_internal_url", live_server)
    response = httpx.post(
        live_server.removesuffix("/mcp") + "/chat",
        headers={"Authorization": f"Bearer {make_token()}"},
        json={"messages": [{"role": "user", "content": "¿Cuál fue el promedio de Ingeniería Electrónica, ingreso 2025?"}]},
        trust_env=False,
    )
    assert response.status_code == 200
    body = response.json()
    assert UUID(body.pop("conversation_id")).version == 4
    assert body == {
        "reply": "La cohorte es demasiado pequeña para mostrar sus estadísticas.",
        "charts": [],
        "tools_used": [TOOL],
        "premium_required": False,
        "quota": {"limit": 15, "used": 1, "remaining": 14},
    }
    assert len(calls) == 2
    assert mongo.collection.aggregate.call_args.args[0][0] == {"$match": {"career_id": "02", "enrollment_year": 2025}}


@pytest.mark.skipif(os.getenv("DUOBOT_TEST_LOCAL_MONGO") != "1", reason="requiere MongoDB local y el CSV")
def test_local_mongo_matches_student_csv(live_server, make_token, monkeypatch):
    monkeypatch.setattr(settings, "mongo_url", "mongodb://127.0.0.1:27017/duobot_estudiantes_analytics")
    monkeypatch.setattr(db, "_mongo_client", None)
    with (DATA / "raw" / "estudiantes.csv").open(encoding="utf-8", newline="") as file:
        rows = list(csv.DictReader(file))
    assert len(rows) == 5000
    token = make_token()
    cohorts = [
        ({}, rows),
        ({"career_id": "10", "enrollment_year": 2025}, [
            row for row in rows if row["career_id"] == "10" and row["enrollment_year"] == "2025"
        ]),
    ]
    try:
        for filters, cohort in cohorts:
            result = _data(_call(live_server, token, **filters))
            assert result["status"] == "ok" and result["student_count"] == len(cohort)
            for metric, field in {"average_grade": "current_average", "average_attendance": "attendance_rate"}.items():
                assert result[metric] == round(sum(float(row[field]) for row in cohort) / len(cohort), 2)
    finally:
        if db._mongo_client is not None:
            db._mongo_client.close()
