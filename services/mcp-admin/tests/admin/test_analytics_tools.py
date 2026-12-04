"""Contratos MCP de Administrativo con el servidor compartido y datos sintéticos."""

import asyncio
import json
from types import SimpleNamespace
from unittest.mock import Mock

import httpx
import pytest
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client
from pymongo.errors import OperationFailure, ServerSelectionTimeoutError
from sqlalchemy.exc import OperationalError

from app import chat, db, guards, ml_models
from app.charts import ChartSpec
from app.config import settings
from app.models import Profile
from app.tools import admin_analytics as analytics


CHART = {"indicator": "applications", "group_by": "month", "chart_type": "line", "year": 2025}
FORECAST = {"career": "Ingeniería Electrónica", "months": 12}
ANOMALIES = {"year": 2024, "career": "02"}
INPUTS = {"generate_chart": CHART, "forecast_demand": FORECAST, "detect_anomalies": ANOMALIES}
LEGACY = {"ping", "get_user_profile", "get_subscription_status", "query_admin_indicators"}


class Cursor:
    def __init__(self, rows):
        self.rows = rows

    def sort(self, fields):
        for key, direction in reversed(fields):
            self.rows.sort(key=lambda row: row[key], reverse=direction == -1)
        return self

    def limit(self, size):
        self.rows = self.rows[:size]
        return self

    def __iter__(self):
        return iter(self.rows)

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return None


@pytest.fixture
def mongo(monkeypatch):
    rows = [
        {
            "record_id": month * 10 + int(career), "career_id": career,
            "year": 2025, "month": month, "applications": 0,
            "total_enrollment": month + int(career), "budget_mxn": 100.01, "expenses_mxn": 90.02,
        }
        for month in range(1, 13) for career in ml_models.CAREERS
    ]
    for month, applications in ((2, 63), (8, 46)):
        next(row for row in rows if row["career_id"] == "02" and row["month"] == month)["applications"] = applications
    rows.extend([
        {"record_id": 693, "career_id": "03", "year": 2019, "month": 10,
         "budget_mxn": 207700, "expenses_mxn": 301165},
        {"record_id": 1222, "career_id": "02", "year": 2024, "month": 3,
         "budget_mxn": 231300, "expenses_mxn": 335385},
    ])

    def matches(row, key, condition):
        return row[key] in condition["$in"] if isinstance(condition, dict) else row[key] == condition

    def find(query, projection, *, max_time_ms):
        assert max_time_ms == 2000 and projection["_id"] == 0
        return Cursor([
            {field: row[field] for field, included in projection.items() if included and field in row}
            for row in rows if all(matches(row, key, condition) for key, condition in query.items())
        ])

    collection = Mock()
    collection.find.side_effect = find
    connection = Mock(return_value={"admin_indicators": collection})
    monkeypatch.setattr(analytics, "get_mongo_db", connection)
    return SimpleNamespace(rows=rows, connection=connection, collection=collection)


@pytest.fixture(scope="module")
def profiles():
    entries = [
        ("analytics-free", "admin", "free"),
        ("analytics-premium", "admin", "premium"),
        ("analytics-user", "user", "premium"),
        ("analytics-chat", "admin", "premium"),
    ]
    with db.SessionLocal() as session:
        session.add_all([
            Profile(user_id=user, email=f"{user}@campus.test", role=role, plan=plan)
            for user, role, plan in entries
        ])
        session.commit()


@pytest.fixture
def tokens(profiles, make_token):
    return {
        "free": make_token(sub="analytics-free", plan="premium"),
        "premium": make_token(sub="analytics-premium"),
        "user": make_token(sub="analytics-user", role="admin"),
        "chat": make_token(sub="analytics-chat"),
        "missing_profile": make_token(sub="analytics-missing"),
        "expired": make_token(sub="analytics-premium", expires_in=-60),
        "invalid": "invalid-token",
        "missing": None,
    }


async def communicate(url, name=None, params=None, token=None):
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    async with httpx.AsyncClient(headers=headers, trust_env=False) as http:
        async with streamable_http_client(url, http_client=http) as (read, write, _):
            async with ClientSession(read, write) as client:
                await client.initialize()
                if name is None:
                    return {tool.name: tool for tool in (await client.list_tools()).tools}
                return await client.call_tool(name, params)


def call(url, name, tokens, params=None, actor="premium"):
    return asyncio.run(communicate(url, name, INPUTS[name] if params is None else params, tokens[actor]))


def payload(result):
    assert not result.isError, result.content
    return result.structuredContent or json.loads(result.content[0].text)


def expect_error(result, code):
    assert result.isError
    message = result.content[0].text
    assert f"{code}:" in message
    assert "detalle interno" not in message


def test_discovers_seven_tools_and_versioned_metadata(live_server):
    registry = asyncio.run(communicate(live_server))
    assert set(registry) == {*LEGACY, *INPUTS}
    assert all(not registry[name].meta for name in LEGACY)
    public_parameters = {
        "generate_chart": {"indicator", "group_by", "chart_type", "year", "career", "month"},
        "forecast_demand": {"career", "months"},
        "detect_anomalies": {"year", "career"},
    }
    base_codes = {
        "authentication_required", "permission_denied", "profile_unavailable", "career_not_found",
        "mongo_unavailable", "mongo_query_failed", "data_invalid",
    }
    for name in INPUTS:
        tool = registry[name]
        assert set(tool.inputSchema["properties"]) == public_parameters[name]
        assert tool.inputSchema["additionalProperties"] is False
        metadata = tool.model_dump(by_alias=True)["_meta"]["duobot"]
        assert metadata["version"] == 1
        has_ml = name != "generate_chart"
        assert metadata["access"] == {
            "authentication": "jwt", "profile_required": True, "role": "admin",
            "plans": ["premium"] if has_ml else ["free", "premium"],
        }
        codes = base_codes | ({"premium_required", "model_unavailable"} if has_ml else {"invalid_chart_combination"})
        if name == "forecast_demand":
            codes.add("model_data_mismatch")
        assert {entry["code"] for entry in metadata["errors"]} == codes
        assert all(entry["description"] for entry in metadata["errors"])


@pytest.mark.parametrize("name", INPUTS)
def test_profile_store_unavailable(live_server, tokens, mongo, monkeypatch, name):
    monkeypatch.setattr(guards, "SessionLocal", Mock(side_effect=OperationalError(None, None, Exception("detalle interno"))))
    expect_error(call(live_server, name, tokens), "profile_unavailable")
    mongo.connection.assert_not_called()


@pytest.mark.parametrize("name", INPUTS)
@pytest.mark.parametrize(("actor", "code"), [
    ("missing", "authentication_required"), ("invalid", "authentication_required"),
    ("expired", "authentication_required"), ("missing_profile", "permission_denied"),
    ("user", "permission_denied"), ("free", "premium_required"),
])
def test_auth_precedes_mongo_and_model(live_server, tokens, mongo, monkeypatch, name, actor, code):
    if name == "generate_chart" and actor == "free":
        assert payload(call(live_server, name, tokens, actor=actor))["status"] == "ok"
        return
    forecast, anomalies = Mock(), Mock()
    monkeypatch.setattr(ml_models, "load_forecast", forecast)
    monkeypatch.setattr(ml_models, "load_anomalies", anomalies)
    expect_error(call(live_server, name, tokens, actor=actor), code)
    mongo.connection.assert_not_called()
    forecast.assert_not_called()
    anomalies.assert_not_called()
    with db.SessionLocal() as session:
        assert session.get(Profile, "analytics-missing") is None


@pytest.mark.parametrize(("name", "params"), [
    ("generate_chart", {"year": "2025"}), ("generate_chart", {"month": 13}),
    ("generate_chart", {"indicator": "record_id"}), ("generate_chart", {"group_by": "semester"}),
    ("generate_chart", {"chart_type": "radar"}), ("generate_chart", {"pipeline": []}),
    ("forecast_demand", {"months": 0}), ("forecast_demand", {"months": 13}),
    ("forecast_demand", {"months": "12"}), ("forecast_demand", {"months": True}),
    ("forecast_demand", {"career": 2}), ("forecast_demand", {"limit": 12}),
    ("detect_anomalies", {"year": 2026}), ("detect_anomalies", {"year": True}),
    ("detect_anomalies", {"career": {"$ne": None}}), ("detect_anomalies", {"role": "admin"}),
])
def test_invalid_arguments(live_server, tokens, mongo, name, params):
    result = call(live_server, name, tokens, {**INPUTS[name], **params})
    assert result.isError and "validation error" in result.content[0].text.lower()
    mongo.connection.assert_not_called()


@pytest.mark.parametrize("name", INPUTS)
def test_unknown_career(live_server, tokens, mongo, name):
    expect_error(call(live_server, name, tokens, {**INPUTS[name], "career": "Ingeniería Ambiental"}), "career_not_found")
    mongo.connection.assert_not_called()


@pytest.mark.parametrize("name", INPUTS)
@pytest.mark.parametrize(("exception", "code"), [
    (ServerSelectionTimeoutError, "mongo_unavailable"), (OperationFailure, "mongo_query_failed"),
])
def test_mongo_errors(live_server, tokens, mongo, name, exception, code):
    mongo.collection.find.side_effect = exception("detalle interno")
    expect_error(call(live_server, name, tokens), code)


@pytest.mark.parametrize("patch", [
    {"month": 2}, {"chart_type": "pie"}, {"group_by": "career", "chart_type": "scatter"},
    {"group_by": "career", "chart_type": "bar", "career": "02"},
])
def test_incompatible_charts_do_not_query(live_server, tokens, mongo, patch):
    expect_error(call(live_server, "generate_chart", tokens, {**CHART, **patch}), "invalid_chart_combination")
    mongo.connection.assert_not_called()


@pytest.mark.parametrize("chart_type", ["line", "bar", "scatter"])
def test_monthly_chart_is_compatible(live_server, tokens, mongo, chart_type):
    data = payload(call(live_server, "generate_chart", tokens, {
        **CHART, "chart_type": chart_type, "career": "  INGENIERIA ELECTRONICA  ",
    }))
    chart = ChartSpec.model_validate(data["chart"])
    assert data["status"] == "ok" and data["career_id"] == "02"
    assert chart.type == chart_type and chart.x.values == list(range(1, 13))
    assert sum(chart.series[0].values) == 109 and chart.series[0].values[1] == 63


@pytest.mark.parametrize(("indicator", "month", "first", "second"), [
    ("applications", None, 0, 109), ("expenses_mxn", None, 1080.24, 1080.24),
    ("total_enrollment", None, 13, 14), ("total_enrollment", 3, 4, 5),
])
def test_career_chart_flows_and_snapshots(live_server, tokens, mongo, indicator, month, first, second):
    data = payload(call(live_server, "generate_chart", tokens, {
        **CHART, "indicator": indicator, "group_by": "career", "chart_type": "bar", "month": month,
    }))
    chart = ChartSpec.model_validate(data["chart"])
    assert chart.x.values == list(ml_models.CAREERS)
    assert chart.series[0].values[:2] == [first, second]
    if indicator == "total_enrollment" and month is None:
        assert mongo.collection.find.call_args.args[0]["month"] == {"$in": [12]}


def test_chart_partial_omits_incomplete_groups(live_server, tokens, mongo):
    mongo.rows[:] = [row for row in mongo.rows if row["year"] != 2025 or row["career_id"] != "02" or row["month"] != 2]
    result = payload(call(live_server, "generate_chart", tokens))
    assert result["status"] == "partial" and result["missing"] == [{"career_id": "02", "month": 2}]
    assert 2 not in ChartSpec.model_validate(result["chart"]).x.values


def test_chart_all_groups_incomplete(live_server, tokens, mongo):
    mongo.rows[:] = [row for row in mongo.rows if row["career_id"] == "02"]
    result = payload(call(live_server, "generate_chart", tokens))
    assert result["status"] == "partial" and result["data"] == [] and "chart" not in result


def test_pie_uses_month_and_omits_zero_totals(live_server, tokens, mongo):
    params = {**CHART, "group_by": "career", "chart_type": "pie"}
    result = payload(call(live_server, "generate_chart", tokens, {**params, "month": 2}))
    assert ChartSpec.model_validate(result["chart"]).series[0].values[1] == 63
    empty = payload(call(live_server, "generate_chart", tokens, {**params, "month": 1}))
    assert empty["status"] == "no_data" and empty["reason"] == "zero_total" and "chart" not in empty


@pytest.mark.parametrize("name", INPUTS)
def test_no_data(live_server, tokens, mongo, name):
    mongo.rows.clear()
    result = payload(call(live_server, name, tokens))
    assert result["status"] == "no_data" and "chart" not in result


@pytest.mark.parametrize(("name", "field", "value"), [
    ("generate_chart", "applications", None), ("forecast_demand", "applications", True),
    ("detect_anomalies", "budget_mxn", -1), ("detect_anomalies", "expenses_mxn", float("nan")),
    ("detect_anomalies", "expenses_mxn", "335385"), ("detect_anomalies", "record_id", 0),
])
def test_malformed_data(live_server, tokens, mongo, name, field, value):
    row = next(row for row in mongo.rows if row["career_id"] == "02" and row["year"] == INPUTS[name].get("year", 2025))
    row[field] = value
    expect_error(call(live_server, name, tokens), "data_invalid")


def test_forecast_horizons_and_approved_cutoff(live_server, tokens, mongo):
    monthly = payload(call(live_server, "forecast_demand", tokens, {"career": "02", "months": 1}))
    annual = payload(call(live_server, "forecast_demand", tokens))
    assert annual["as_of"] == "2025-12" and annual["target"] == "applications"
    assert annual["model_version"] == "ridge-v1-1412d1b04e0b"
    assert monthly["predictions"] == annual["predictions"][:1] == [{"period": "2026-01", "applications": 0}]
    assert [row["period"] for row in annual["predictions"]] == [f"2026-{month:02d}" for month in range(1, 13)]
    assert all(type(row["applications"]) is int and row["applications"] >= 0 for row in annual["predictions"])


@pytest.mark.parametrize("change", ["earlier", "later", "changed_lag", "missing_lag"])
def test_forecast_validates_the_complete_observed_window(live_server, tokens, mongo, change):
    december = next(row for row in mongo.rows if (row["year"], row["career_id"], row["month"]) == (2025, "02", 12))
    february = next(row for row in mongo.rows if (row["year"], row["career_id"], row["month"]) == (2025, "02", 2))
    if change == "earlier":
        mongo.rows.remove(december)
    elif change == "later":
        mongo.rows.append({**december, "year": 2026, "month": 1})
    elif change == "changed_lag":
        february["applications"] += 1
    else:
        mongo.rows.remove(february)
    result = call(live_server, "forecast_demand", tokens, {"career": "02", "months": 1})
    if change == "missing_lag":
        assert payload(result)["status"] == "no_data" and payload(result)["missing"] == ["2025-02"]
    else:
        expect_error(result, "model_data_mismatch")


@pytest.mark.parametrize(("year", "career", "record_id"), [(2019, "03", 693), (2024, "02", 1222)])
def test_seeded_anomalies(live_server, tokens, mongo, year, career, record_id):
    result = payload(call(live_server, "detect_anomalies", tokens, {"year": year, "career": career}))
    assert result["status"] == "partial" and result["coverage"] == {"expected": 12, "observed": 1, "scored": 1}
    alert, = result["alerts"]
    assert alert["record_id"] == record_id and alert["career_id"] == career
    assert alert["ratio"] == 1.45 and alert["score"] == pytest.approx(0.7235182447398661, abs=1e-12)
    assert alert["threshold"] == result["threshold"] == pytest.approx(0.6768874549685782, abs=1e-12)
    assert "Requieren revisión" in result["summary"]


def test_anomaly_zero_budget_and_complete_empty_alerts(live_server, tokens, mongo):
    params = {"year": 2025, "career": "02"}
    selected = [row for row in mongo.rows if row["year"] == 2025 and row["career_id"] == "02"]
    complete = payload(call(live_server, "detect_anomalies", tokens, params))
    assert complete["status"] == "ok" and complete["alerts"] == []
    selected[0]["budget_mxn"] = 0
    partial = payload(call(live_server, "detect_anomalies", tokens, params))
    assert partial["status"] == "partial" and partial["coverage"]["scored"] == 11
    assert partial["unscored"][0]["reason"] == "zero_budget" and partial["missing"] == []
    for row in selected:
        row["budget_mxn"] = 0
    no_data = payload(call(live_server, "detect_anomalies", tokens, params))
    assert no_data["status"] == "no_data" and no_data["reason"] == "no_scorable_rows"


def test_anomaly_alerts_are_ordered_by_score(live_server, tokens, mongo):
    mongo.rows.extend([
        {"record_id": 9999, "career_id": "01", "year": 2024, "month": 8, "budget_mxn": 100, "expenses_mxn": 110},
        {"record_id": 9998, "career_id": "03", "year": 2024, "month": 4, "budget_mxn": 100, "expenses_mxn": 98.7},
    ])
    result = payload(call(live_server, "detect_anomalies", tokens, {"year": 2024}))
    scores = [alert["score"] for alert in result["alerts"]]
    assert len(scores) >= 2
    assert scores == sorted(scores, reverse=True)


@pytest.mark.parametrize(("broken", "name", "other"), [
    ("forecast", "forecast_demand", "detect_anomalies"),
    ("anomalies", "detect_anomalies", "forecast_demand"),
])
def test_missing_model_only_disables_its_tool(live_server, tokens, mongo, tmp_path, monkeypatch, broken, name, other):
    for path in ml_models.MODEL_DIR.glob("*.json"):
        if path.name != f"{broken}.json":
            (tmp_path / path.name).write_bytes(path.read_bytes())
    with monkeypatch.context() as patch:
        patch.setattr(ml_models, "MODEL_DIR", tmp_path)
        ml_models.load_forecast.cache_clear()
        ml_models.load_anomalies.cache_clear()
        try:
            expect_error(call(live_server, name, tokens), "model_unavailable")
            mongo.connection.assert_not_called()
            assert payload(call(live_server, other, tokens))["status"] in {"ok", "partial"}
            assert payload(call(live_server, "generate_chart", tokens))["status"] == "ok"
            health = httpx.get(live_server.removesuffix("/mcp") + "/health", trust_env=False)
            assert health.status_code == 200
        finally:
            ml_models.load_forecast.cache_clear()
            ml_models.load_anomalies.cache_clear()


def test_chat_calls_three_tools_persists_chart_and_charges_once(live_server, tokens, mongo, monkeypatch):
    captured = []

    async def create(**kwargs):
        if not captured:
            names = {tool["name"] for tool in kwargs["tools"]}
            assert set(INPUTS) <= names
            captured.append("tool_use")
            blocks = [
                SimpleNamespace(type="tool_use", id=f"call_{index}", name=name, input=arguments)
                for index, (name, arguments) in enumerate(INPUTS.items())
            ]
            return SimpleNamespace(stop_reason="tool_use", content=blocks)
        results = kwargs["messages"][-1]["content"]
        assert [result["is_error"] for result in results] == [False, False, False]
        assert "gráfica mostrada al usuario" in results[0]["content"]
        assert json.loads(results[1]["content"])["as_of"] == "2025-12"
        assert json.loads(results[2]["content"])["alerts"][0]["record_id"] == 1222
        captured.append("end_turn")
        return SimpleNamespace(stop_reason="end_turn", content=[SimpleNamespace(type="text", text="Resultados sintéticos.")])

    monkeypatch.setattr(chat, "AsyncAnthropic", lambda **_: SimpleNamespace(messages=SimpleNamespace(create=create)))
    monkeypatch.setattr(settings, "anthropic_api_key", "local-test")
    monkeypatch.setattr(settings, "mcp_internal_url", live_server)
    headers = {"Authorization": f"Bearer {tokens['chat']}"}
    with httpx.Client(base_url=live_server.removesuffix("/mcp"), headers=headers, trust_env=False) as http:
        response = http.post("/chat", json={"messages": [{"role": "user", "content": "Grafica, pronostica y revisa."}]})
        assert response.status_code == 200, response.text
        body = response.json()
        assert body["tools_used"] == list(INPUTS) and captured == ["tool_use", "end_turn"]
        assert body["quota"] == {"limit": 200, "used": 1, "remaining": 199}
        chart, = body["charts"]
        ChartSpec.model_validate(chart)
        history = http.get(f"/conversations/{body['conversation_id']}")
        assert history.status_code == 200
        assert history.json()["messages"][1]["charts"] == [chart]
