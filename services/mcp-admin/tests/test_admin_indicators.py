import asyncio
import csv
import json
import os
import runpy
import socket
import threading
import time
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from typing import get_args
from unittest.mock import Mock
from uuid import UUID

import httpx
import pytest
import uvicorn
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client
from pymongo.errors import OperationFailure, ServerSelectionTimeoutError
from sqlalchemy.exc import OperationalError

from app import chat, db, guards
from app.career_catalog import CareerId, resolve_career_id
from app.config import settings
from app.models import Profile
from app.tools import admin_indicators


SERVICE = Path(__file__).resolve().parents[1]
DATA = SERVICE.parents[1] / "data"
TOOL = "query_admin_indicators"


@pytest.fixture(scope="module")
def mcp_url():
    # FastMCP necesita un gestor de sesiones nuevo por cada servidor de pruebas.
    app = runpy.run_path(str(SERVICE / "app" / "main.py"))["app"]
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
        server = uvicorn.Server(uvicorn.Config(app, log_level="warning"))
        thread = threading.Thread(target=server.run, kwargs={"sockets": [listener]}, daemon=True)
        thread.start()
        try:
            for _ in range(100):
                if server.started:
                    break
                time.sleep(0.02)
            assert server.started, "El servidor MCP de pruebas no inició"
            yield f"http://127.0.0.1:{port}/mcp"
        finally:
            server.should_exit = True
            thread.join(timeout=5)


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


@pytest.fixture(scope="module")
def profiles():
    with db.SessionLocal() as session:
        session.add_all([
            Profile(user_id="indicators-admin", email="indicators-admin@test.local", role="admin", plan="free"),
            Profile(user_id="indicators-admin-premium", email="indicators-admin-premium@test.local",
                    role="admin", plan="premium"),
            Profile(user_id="indicators-user", email="indicators-user@test.local", role="user", plan="premium"),
        ])
        session.commit()


@pytest.fixture
def admin_token(profiles, make_token):
    return make_token(sub="indicators-admin")


@pytest.fixture
def mongo(monkeypatch):
    rows = [
        dict(year=2025, month=month, career_id=career, applications=3, admitted=2, new_enrollments=1,
             dropouts=0, graduates=0, budget_mxn=100.01, expenses_mxn=80.02, total_enrollment=month,
             scholarships=2, capacity=350, teachers=3)
        for month in range(1, 13)
        for career in ("01", "02")
    ]

    def find(query, projection, *, max_time_ms):
        assert max_time_ms == 2000 and projection["_id"] == 0
        return iter([
            {field: row[field] for field, included in projection.items() if included}
            for row in rows
            if row["year"] == query["year"]
            and row["month"] in query["month"]["$in"]
            and row["career_id"] in query["career_id"]["$in"]
        ])

    collection = Mock()
    collection.find.side_effect = find
    connect = Mock(return_value={"admin_indicators": collection})
    monkeypatch.setattr(admin_indicators, "get_mongo_db", connect)
    return SimpleNamespace(rows=rows, collection=collection, connect=connect)


def test_discovery_and_catalog(mcp_url):
    tools = asyncio.run(_mcp(mcp_url, None))
    assert {"ping", "get_user_profile", "get_subscription_status", TOOL} <= tools.keys()
    tool = tools[TOOL]
    metadata = tool.model_dump(by_alias=True)["_meta"]["duobot"]
    assert metadata["version"] == 1
    assert metadata["access"] == {
        "authentication": "jwt",
        "profile_required": True,
        "role": "admin",
        "plans": ["free", "premium"],
    }
    assert [(error["code"], error["description"]) for error in metadata["errors"]] == [
        ("authentication_required", "Falta el JWT o es inválido o vencido."),
        ("permission_denied", "El perfil no existe o carece del rol requerido."),
        ("profile_unavailable", "No se pudo comprobar el perfil."),
        ("career_not_found", "El nombre indicado no coincide con una carrera oficial."),
        ("career_mismatch", "El nombre y el código corresponden a carreras distintas."),
        ("mongo_unavailable", "MongoDB no está disponible."),
        ("mongo_query_failed", "No se pudieron consultar los indicadores."),
    ]
    schema = tool.inputSchema
    assert schema["additionalProperties"] is False
    assert schema["required"] == ["year"]
    properties = schema["properties"]
    assert set(properties) == {"year", "month", "career_id", "career_name"}
    catalog = json.loads((DATA / "seed" / "shared" / "carreras.json").read_text(encoding="utf-8"))
    assert {career["career_id"] for career in catalog} == set(get_args(CareerId))
    assert {"type": "string", "enum": list(get_args(CareerId))} in properties["career_id"]["anyOf"]
    for career in catalog:
        assert resolve_career_id(None, career["career"]) == career["career_id"]


@pytest.mark.parametrize("kind", ["missing", "invalid", "expired"])
def test_requires_authentication(mcp_url, make_token, mongo, kind):
    token = {"missing": None, "invalid": "invalid-token", "expired": make_token(expires_in=-60)}[kind]
    result = _call(mcp_url, token, year=2025, career_name="Ingeniería Ambiental")
    assert result.isError and "authentication_required" in result.content[0].text
    mongo.connect.assert_not_called()


@pytest.mark.parametrize("user", ["indicators-user", "indicators-no-profile"])
def test_requires_admin_and_never_creates_a_profile(mcp_url, make_token, profiles, mongo, user):
    result = _call(mcp_url, make_token(sub=user), year=2025, career_name="Ingeniería Ambiental")
    assert result.isError and "permission_denied" in result.content[0].text
    mongo.connect.assert_not_called()
    with db.SessionLocal() as session:
        assert session.get(Profile, "indicators-no-profile") is None
        assert session.get(Profile, "indicators-user").role == "user"


def test_profile_unavailable(mcp_url, admin_token, mongo, monkeypatch):
    session = Mock(side_effect=OperationalError(None, None, Exception("detalle interno")))
    monkeypatch.setattr(guards, "SessionLocal", session)
    result = _call(mcp_url, admin_token, year=2025)
    assert result.isError and "profile_unavailable:" in result.content[0].text
    assert "detalle interno" not in result.content[0].text
    session.assert_called_once_with()
    mongo.connect.assert_not_called()


@pytest.mark.parametrize("user", ["indicators-admin", "indicators-admin-premium"], ids=["free", "premium"])
def test_admin_access_for_both_plans(mcp_url, make_token, profiles, mongo, user):
    result = _data(_call(mcp_url, make_token(sub=user), year=2025, month=3, career_id="01"))
    assert result["status"] == "ok"
    mongo.connect.assert_called_once_with()


@pytest.mark.parametrize("args", [
    {}, {"year": 2026}, {"year": "2025"}, {"year": {"$eq": 2025}}, {"year": 2025, "month": 13},
    {"year": 2025, "career_id": "1"}, {"year": 2025, "career_id": 2}, {"year": 2025, "career_id": "11"},
    {"year": 2025, "career_name": 2}, {"year": 2025, "pipeline": []}, {"year": 2025, "ctx": {}},
])
def test_rejects_invalid_arguments(mcp_url, admin_token, mongo, args):
    result = _call(mcp_url, admin_token, **args)
    assert result.isError and "validation error" in result.content[0].text.lower()
    mongo.connect.assert_not_called()


@pytest.mark.parametrize("name, career_id", [
    ("  INGENIERIA   ELECTRONICA  ", "02"),
    ("Ingeniería Eléctrica", "06"),
])
def test_name_and_code_select_same_career(mcp_url, admin_token, mongo, name, career_id):
    filters = {"year": 2025, "month": 3}
    by_name = _data(_call(mcp_url, admin_token, **filters, career_name=name))
    assert mongo.collection.find.call_args.args[0]["career_id"] == {"$in": [career_id]}
    assert by_name["career_id"] == career_id
    assert by_name == _data(_call(mcp_url, admin_token, **filters, career_id=career_id))
    assert by_name == _data(_call(mcp_url, admin_token, **filters, career_id=career_id, career_name=name))


@pytest.mark.parametrize("args, error", [
    ({"career_name": "Ingeniería Ambiental"}, "career_not_found"),
    ({"career_name": "Electrónica"}, "career_not_found"),
    ({"career_name": " "}, "career_not_found"),
    ({"career_name": "Ingeniería Ambiental", "career_id": "02"}, "career_not_found"),
    ({"career_name": "Ingeniería Electrónica", "career_id": "06"}, "career_mismatch"),
])
def test_career_errors_do_not_query_mongo(mcp_url, admin_token, mongo, args, error):
    result = _call(mcp_url, admin_token, year=2025, **args)
    assert result.isError and error in result.content[0].text
    mongo.connect.assert_not_called()


def test_month_and_year(mcp_url, admin_token, mongo):
    month = _data(_call(mcp_url, admin_token, year=2025, month=3, career_id="01"))
    assert month["status"] == "ok" and month["career_id"] == "01" and month["missing"] == []
    assert month["monthly"]["total_enrollment"] == 3
    assert month["monthly"]["expenses_mxn"] == 80.02

    year = _data(_call(mcp_url, admin_token, year=2025, career_id="01"))
    assert year["status"] == "ok" and year["missing"] == []
    assert year["accumulated"]["new_enrollments"] == 12
    assert year["accumulated"]["budget_mxn"] == 1200.12
    assert "total_enrollment" not in year["accumulated"]
    assert year["year_end"] == {"total_enrollment": 12, "scholarships": 2, "capacity": 350, "teachers": 3}


@pytest.mark.parametrize("month", [4, 12])
def test_annual_missing_rows(mcp_url, admin_token, mongo, month):
    mongo.rows[:] = [row for row in mongo.rows if (row["month"], row["career_id"]) != (month, "02")]
    result = _data(_call(mcp_url, admin_token, year=2025, career_id="02"))
    assert result["status"] == "partial"
    assert result["missing"] == [{"month": month, "career_id": "02"}]
    assert result["accumulated"]["new_enrollments"] == 11
    assert (result["year_end"] is None) == (month == 12)


def test_monthly_partial_and_no_data(mcp_url, admin_token, mongo):
    partial = _data(_call(mcp_url, admin_token, year=2025, month=7))
    assert partial["status"] == "partial" and len(partial["missing"]) == 8
    assert partial["monthly"]["total_enrollment"] == 14
    empty = _data(_call(mcp_url, admin_token, year=2024, month=7, career_id="10"))
    assert empty["status"] == "no_data" and "monthly" not in empty


@pytest.mark.parametrize("error, code", [
    (ServerSelectionTimeoutError, "mongo_unavailable"), (OperationFailure, "mongo_query_failed"),
])
def test_mongo_errors(mcp_url, admin_token, mongo, error, code):
    mongo.collection.find.side_effect = error("internal detail")
    result = _call(mcp_url, admin_token, year=2025)
    assert result.isError and code in result.content[0].text
    assert "internal detail" not in result.content[0].text


def test_chat_queries_career_by_name(mcp_url, admin_token, mongo, monkeypatch):
    row = next(row for row in mongo.rows if row["career_id"] == "02" and row["month"] == 3)
    mongo.rows.append({**row, "year": 2024, "budget_mxn": 231300, "expenses_mxn": 335385})
    calls = []

    async def create(**kwargs):
        calls.append(kwargs)
        if len(calls) == 1:
            tool = next(tool for tool in kwargs["tools"] if tool["name"] == TOOL)
            assert "career_name" in tool["input_schema"]["properties"]
            assert "career_not_found" in tool["description"]
            query = SimpleNamespace(
                type="tool_use", id="tu_1", name=TOOL,
                input={"year": 2024, "month": 3, "career_name": "Ingeniería Electrónica"},
            )
            return SimpleNamespace(stop_reason="tool_use", content=[query])
        tool_result = kwargs["messages"][-1]["content"][0]
        assert not tool_result["is_error"]
        data = json.loads(tool_result["content"])
        assert data["career_id"] == "02"
        monthly = data["monthly"]
        reply = f'{monthly["budget_mxn"]:.0f} MXN de presupuesto y {monthly["expenses_mxn"]:.0f} MXN de gasto'
        return SimpleNamespace(stop_reason="end_turn", content=[SimpleNamespace(type="text", text=reply)])

    monkeypatch.setattr(chat, "AsyncAnthropic", lambda **_: SimpleNamespace(messages=SimpleNamespace(create=create)))
    monkeypatch.setattr(settings, "anthropic_api_key", "local-test")
    monkeypatch.setattr(settings, "mcp_internal_url", mcp_url)
    response = httpx.post(
        mcp_url.removesuffix("/mcp") + "/chat",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"messages": [{"role": "user", "content": "¿Cuál fue el presupuesto y el gasto de Ingeniería Electrónica en marzo de 2024?"}]},
        trust_env=False,
    )
    assert response.status_code == 200
    body = response.json()
    assert UUID(body.pop("conversation_id")).version == 4
    assert body == {
        "reply": "231300 MXN de presupuesto y 335385 MXN de gasto",
        "charts": [],
        "tools_used": [TOOL],
        "premium_required": False,
        "quota": {"limit": 15, "used": 1, "remaining": 14},
    }
    assert len(calls) == 2


@pytest.mark.skipif(os.getenv("DUOBOT_TEST_LOCAL_MONGO") != "1", reason="requiere MongoDB local y el CSV")
def test_local_mongo_matches_admin_csv(mcp_url, admin_token, monkeypatch):
    monkeypatch.setattr(settings, "mongo_url", "mongodb://127.0.0.1:27017/duobot_admin_analytics")
    monkeypatch.setattr(db, "_mongo_client", None)
    with (DATA / "raw" / "administrativo.csv").open(encoding="utf-8", newline="") as file:
        rows = list(csv.DictReader(file))
    try:
        assert db.get_mongo_db()["admin_indicators"].count_documents({}, maxTimeMS=2000) == len(rows) == 1440
        results = {year: _data(_call(mcp_url, admin_token, year=year)) for year in range(2014, 2026)}
        assert all(result["status"] == "ok" for result in results.values())
        for field, known in {"graduates": 2817, "dropouts": 470}.items():
            assert sum(result["accumulated"][field] for result in results.values()) == sum(int(row[field]) for row in rows) == known
        assert results[2025]["accumulated"]["new_enrollments"] == sum(
            int(row["new_enrollments"]) for row in rows if row["year"] == "2025"
        ) == 416
        assert results[2025]["year_end"]["total_enrollment"] == sum(
            int(row["total_enrollment"]) for row in rows if row["year"] == "2025" and row["month"] == "12"
        ) == 1713
        march = _data(_call(mcp_url, admin_token, year=2024, month=3, career_id="02"))["monthly"]
        row = next(row for row in rows if (row["year"], row["month"], row["career_id"]) == ("2024", "3", "02"))
        assert Decimal(str(march["budget_mxn"])) == Decimal(row["budget_mxn"]) == 231300
        assert Decimal(str(march["expenses_mxn"])) == Decimal(row["expenses_mxn"]) == 335385
    finally:
        if db._mongo_client is not None:
            db._mongo_client.close()
