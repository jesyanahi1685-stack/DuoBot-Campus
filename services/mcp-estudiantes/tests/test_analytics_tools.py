"""Aporte 1: los cinco escenarios requeridos para cada herramienta MCP."""
import asyncio
import json
import random
import time
from contextlib import nullcontext
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client
from sqlalchemy.orm import Session

from app.db import SessionLocal
from app.models import Profile
from app.tools import analytics


async def _mcp_call(url, name, token, args):
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    async with streamablehttp_client(url, headers=headers) as (read, write, _):
        async with ClientSession(read, write) as session:
            await session.initialize()
            return await session.call_tool(name, args)


def call(url, name, token=None, **args):
    return asyncio.run(_mcp_call(url, name, token, args))


def data(result):
    assert not result.isError, result.content
    return json.loads(result.content[0].text)


def fail(result, code):
    assert result.isError, result.content
    assert code.lower() in result.content[0].text.lower()


@pytest.fixture
def user(make_token):
    def make(plan="free"):
        sub = f"analytics-{plan}-{time.time_ns()}"
        with SessionLocal() as db:
            db.add(Profile(user_id=sub, email=f"{sub}@test.local", role="user", plan=plan))
            db.commit()
        return make_token(sub=sub)
    return make


@pytest.fixture
def mongo(monkeypatch):
    collection = Mock()
    monkeypatch.setattr(analytics, "get_mongo_db", lambda: {"students": collection})
    return collection


class Cursor:
    def __init__(self, rows):
        self.rows = rows

    def sort(self, *_):
        return self

    def limit(self, limit):
        self.rows = self.rows[:limit]
        return self

    def __iter__(self):
        return iter(self.rows)


def fake_students():
    rng = random.Random(42)
    rows = []
    for i in range(120):
        group = i % 3
        rows.append({
            "_id": 100001 + i, "student_id": 100001 + i,
            "previous_average": 58 + 17 * group + rng.random() * 3,
            "current_average": 55 + 19 * group + rng.random() * 3,
            "attendance_rate": 55 + 20 * group + rng.random() * 3,
            "subjects_failed": 4 - group, "study_hours": 5 + 5 * group,
            "subjects_enrolled": 6, "scholarship": bool(group % 2),
            "employment_status": bool(i % 2), "academic_status": "Activo",
        })
    return rows


def test_analytics_tool_metadata(live_server):
    async def list_tools():
        async with streamablehttp_client(live_server) as (read, write, _):
            async with ClientSession(read, write) as session:
                await session.initialize()
                return {tool.name: tool for tool in (await session.list_tools()).tools}

    tools = asyncio.run(list_tools())
    chart_access = {
        "authentication": "jwt",
        "profile_required": False,
        "role": None,
        "plans": None,
    }
    premium_access = {**chart_access, "profile_required": True, "plans": ["premium"]}
    premium_codes = [
        "authentication_required",
        "profile_unavailable",
        "premium_required",
        "model_unavailable",
        "invalid_data",
        "mongo_unavailable",
        "mongo_query_failed",
    ]
    expected = {
        "generate_chart": (
            chart_access,
            ["authentication_required", "invalid_combination", "mongo_unavailable", "mongo_query_failed"],
            {"indicador", "agrupacion", "tipo"},
        ),
        "run_clustering": (premium_access, [*premium_codes, "data_limit_exceeded"], {"k"}),
        "predict_risk": (premium_access, premium_codes, {"student_id"}),
    }
    for name, (access, codes, parameters) in expected.items():
        tool = tools[name]
        meta = tool.model_dump(by_alias=True)["_meta"]
        assert json.loads(json.dumps(meta)) == meta
        duobot = meta["duobot"]
        assert duobot["version"] == 1
        assert duobot["access"] == access
        assert [error["code"] for error in duobot["errors"]] == codes
        assert tool.inputSchema["type"] == "object"
        assert set(tool.inputSchema["properties"]) == parameters
        assert set(tool.inputSchema["required"]) == parameters
        assert tool.inputSchema["additionalProperties"] is False


# === generate_chart (gratuito y premium) ===
def test_generate_chart_valid(live_server, user, mongo):
    mongo.aggregate.return_value = nullcontext(iter([
        {"_id": 1, "student_count": 24, "value": 84.125, "valid_count": 24},
        {"_id": 2, "student_count": 18, "value": 77.5, "valid_count": 18},
    ]))
    result = data(call(live_server, "generate_chart", user("premium"),
                       indicador="average_grade", agrupacion="semester", tipo="bar"))
    assert result["status"] == "ok"
    assert result["chart"]["series"][0]["values"] == [84.12, 77.5]
    assert result["chart"]["x"]["values"] == ["1", "2"]


def test_generate_chart_without_token(live_server, mongo):
    fail(call(live_server, "generate_chart", None,
              indicador="student_count", agrupacion="career", tipo="bar"), "authentication_required")
    mongo.aggregate.assert_not_called()


def test_generate_chart_free_plan_allowed(live_server, user, mongo):
    mongo.aggregate.return_value = nullcontext(iter([{"_id": "01", "student_count": 25}]))
    result = data(call(live_server, "generate_chart", user("free"),
                       indicador="student_count", agrupacion="career", tipo="pie"))
    assert result["status"] == "ok" and result["chart"]["type"] == "pie"


@pytest.mark.parametrize("args", [
    {"indicador": "no-existe", "agrupacion": "career", "tipo": "bar"},
    {"indicador": "student_count", "agrupacion": "career", "tipo": "scatter"},
    {"indicador": "average_grade", "agrupacion": "career", "tipo": "pie"},
    {"indicador": "student_count", "agrupacion": "career", "tipo": "bar", "extra": "x"},
])
def test_generate_chart_invalid_input(live_server, user, mongo, args):
    result = call(live_server, "generate_chart", user(), **args)
    assert result.isError
    mongo.aggregate.assert_not_called()


def test_generate_chart_no_data(live_server, user, mongo):
    mongo.aggregate.return_value = nullcontext(iter([]))
    result = data(call(live_server, "generate_chart", user(),
                       indicador="student_count", agrupacion="career", tipo="bar"))
    assert result["status"] == "no_data"


def test_generate_chart_privacy_small_group(live_server, user, mongo):
    mongo.aggregate.return_value = nullcontext(iter([{"_id": "01", "student_count": 9}]))
    result = data(call(live_server, "generate_chart", user(),
                       indicador="student_count", agrupacion="career", tipo="bar"))
    assert result["status"] == "suppressed" and "chart" not in result


# === run_clustering (premium) ===
def test_run_clustering_valid(live_server, user, mongo):
    mongo.find.return_value = Cursor(fake_students())
    result = data(call(live_server, "run_clustering", user("premium"), k=3))
    assert result["status"] == "ok" and result["k"] == 3
    assert sum(group["student_count"] for group in result["clusters"]) == 120
    assert all(group["student_count"] >= 10 for group in result["clusters"])
    assert 0 <= result["silhouette"] <= 1


def test_run_clustering_without_token(live_server, mongo):
    fail(call(live_server, "run_clustering", k=3), "authentication_required")
    mongo.find.assert_not_called()


def test_run_clustering_free_plan_denied(live_server, user, mongo):
    fail(call(live_server, "run_clustering", user("free"), k=3), "premium_required")
    mongo.find.assert_not_called()


@pytest.mark.parametrize("k", [1, 9, "3", True, 2.5])
def test_run_clustering_invalid_input(live_server, user, mongo, k):
    fail(call(live_server, "run_clustering", user("premium"), k=k), "validation")
    mongo.find.assert_not_called()


def test_run_clustering_no_data(live_server, user, mongo):
    mongo.find.return_value = Cursor([])
    assert data(call(live_server, "run_clustering", user("premium"), k=3))["status"] == "no_data"


# === predict_risk (premium) ===
def test_predict_risk_valid(live_server, user, mongo):
    mongo.find_one.return_value = fake_students()[10]
    result = data(call(live_server, "predict_risk", user("premium"), student_id=100011))
    assert result["status"] == "ok" and 0 <= result["risk_score"] <= 1
    assert result["risk_level"] in {"bajo", "moderado", "alto"}
    assert "email" not in result


def test_predict_risk_without_token(live_server, mongo):
    fail(call(live_server, "predict_risk", student_id=100011), "authentication_required")
    mongo.find_one.assert_not_called()


def test_predict_risk_free_plan_denied(live_server, user, mongo):
    fail(call(live_server, "predict_risk", user("free"), student_id=100011), "premium_required")
    mongo.find_one.assert_not_called()


@pytest.mark.parametrize("student_id", [0, -1, "100001", True, None, 1.5])
def test_predict_risk_invalid_input(live_server, user, mongo, student_id):
    fail(call(live_server, "predict_risk", user("premium"), student_id=student_id), "validation")
    mongo.find_one.assert_not_called()


def test_predict_risk_no_data(live_server, user, mongo):
    mongo.find_one.return_value = None
    assert data(call(live_server, "predict_risk", user("premium"), student_id=100011))["status"] == "no_data"


def test_predict_risk_only_active(live_server, user, mongo):
    mongo.find_one.return_value = {**fake_students()[0], "academic_status": "Graduado"}
    result = data(call(live_server, "predict_risk", user("premium"), student_id=100001))
    assert result["status"] == "not_applicable" and "risk_score" not in result

# === Datos no disponibles: conexión fallida (además de colecciones vacías) ===
@pytest.mark.parametrize("name,args,method", [
    ("generate_chart", {"indicador": "student_count", "agrupacion": "career", "tipo": "bar"}, "aggregate"),
    ("run_clustering", {"k": 3}, "find"),
    ("predict_risk", {"student_id": 100001}, "find_one"),
])
def test_tools_mongo_unavailable(live_server, user, mongo, name, args, method):
    from pymongo.errors import ConnectionFailure
    getattr(mongo, method).side_effect = ConnectionFailure("detalle secreto de conexión")
    result = call(live_server, name, user("premium"), **args)
    fail(result, "mongo_unavailable")
    assert "detalle secreto" not in result.content[0].text
