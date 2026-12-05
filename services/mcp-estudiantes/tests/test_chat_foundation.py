import asyncio
import json
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import UUID

import httpx
import pytest
from mcp.server.fastmcp.exceptions import ToolError
from mcp.types import CallToolResult, TextContent
from pydantic import ValidationError

from app import chat, main
from app.charts import ChartSpec
from app.config import settings
from app.db import SessionLocal
from app.guards import authenticate, require_premium, require_role
from app.models import Profile
from app.quota import quota_clock

CHART = {
    "type": "bar",
    "title": "Matrícula por semestre",
    "x": {"label": "Semestre", "values": ["Agosto", "Enero"]},
    "series": [{"name": "Estudiantes", "values": [12, 15]}],
}
CHAT_REQUEST = {"messages": [{"role": "user", "content": "Dame un resumen"}]}


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture
def post_chat(make_token, monkeypatch):
    monkeypatch.setattr(settings, "anthropic_api_key", "local-test")
    monkeypatch.setattr(settings, "free_daily_messages", 15)
    monkeypatch.setattr(settings, "premium_daily_messages", 200)

    async def post(user):
        token = make_token(sub=user, email=f"{user}@campus.test")
        transport = httpx.ASGITransport(app=main.app)
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
            return await client.post("/chat", headers={"Authorization": f"Bearer {token}"}, json=CHAT_REQUEST)

    return post


@pytest.mark.anyio
@pytest.mark.parametrize("case", ["none", "valid", "invalid", "text_only"])
async def test_chat_charts(post_chat, monkeypatch, caplog, case):
    chart_value = {**CHART, "type": "scatter"} if case == "invalid" else CHART
    payload = {"summary": "Inscripciones", "data": {"total": 27}}
    if case != "none":
        payload["chart"] = chart_value

    # FastMCP repite el objeto en structuredContent y en el bloque de texto.
    chart_result = CallToolResult(
        structuredContent=None if case == "text_only" else payload,
        content=[TextContent(type="text", text=json.dumps(payload))],
    )
    plain_result = CallToolResult(content=[TextContent(type="text", text="pong")])
    call_tool = AsyncMock(side_effect=[chart_result, plain_result, plain_result])

    @asynccontextmanager
    async def fake_transport(*args, **kwargs):
        yield None, None, None

    session = SimpleNamespace(
        initialize=AsyncMock(),
        list_tools=AsyncMock(return_value=SimpleNamespace(tools=[])),
        call_tool=call_tool,
    )

    @asynccontextmanager
    async def fake_session(*args):
        yield session

    tool_names = ["estadisticas", "ping", "ping"]
    valid = case in ("valid", "text_only")

    async def create(**kwargs):
        messages = kwargs["messages"]
        if len(messages) == 1:
            blocks = [
                SimpleNamespace(type="tool_use", id=f"tool_{index}", name=name, input={})
                for index, name in enumerate(tool_names)
            ]
            return SimpleNamespace(stop_reason="tool_use", content=blocks)
        tool_text = messages[-1]["content"][0]["content"]
        body, separator, marker = tool_text.partition("\n")
        assert json.loads(body) == {"summary": "Inscripciones", "data": {"total": 27}}
        assert separator == ("\n" if valid else "")
        assert marker == ("gráfica mostrada al usuario" if valid else "")
        return SimpleNamespace(stop_reason="end_turn", content=[SimpleNamespace(type="text", text="Respuesta")])

    monkeypatch.setattr(chat, "streamablehttp_client", fake_transport)
    monkeypatch.setattr(chat, "ClientSession", fake_session)
    monkeypatch.setattr(chat, "AsyncAnthropic", lambda **_: SimpleNamespace(messages=SimpleNamespace(create=create)))

    response = await post_chat(f"chart-{case}")
    assert response.status_code == 200
    body = response.json()
    assert UUID(body.pop("conversation_id")).version == 4
    assert body == {
        "reply": "Respuesta",
        "charts": [CHART] if valid else [],
        "tools_used": ["estadisticas", "ping"],
        "premium_required": False,
        "quota": {"limit": 15, "used": 1, "remaining": 14},
    }
    assert [call.args[0] for call in call_tool.await_args_list] == tool_names
    assert ("gráfica inválida descartada" in caplog.text) == (case == "invalid")


@pytest.mark.parametrize("chart", [
    {**CHART, "x": {"label": "X", "values": ["Enero"]}},
    {**CHART, "series": [{"name": "Clientes", "values": [1] * 201}]},
    {**CHART, "series": [{"name": "Clientes", "values": [True, 1]}]},
    {**CHART, "series": [{"name": "Clientes", "values": [float("inf"), 1]}]},
])
def test_chart_rejects_invalid_points(chart):
    with pytest.raises(ValidationError):
        ChartSpec.model_validate(chart)


def test_scatter_accepts_numeric_x():
    chart = ChartSpec.model_validate({**CHART, "type": "scatter", "x": {"label": "X", "values": [10, 12.5]}})
    assert chart.x.values == [10, 12.5]


def test_guards_missing_token_and_profile(make_token):
    def context(headers):
        return SimpleNamespace(request_context=SimpleNamespace(request=SimpleNamespace(headers=headers)))

    with pytest.raises(ToolError, match="^authentication_required: "):
        authenticate(context({}))

    token = make_token(sub="guard-no-profile")
    with pytest.raises(ToolError, match="^permission_denied: "):
        authenticate(context({"authorization": f"Bearer {token}"}))


@pytest.mark.parametrize("plan, claimed_plan", [("free", "premium"), ("premium", "free")])
def test_guards_read_authoritative_profile(make_token, plan, claimed_plan):
    user_id = f"guard-{plan}"
    with SessionLocal() as db:
        db.add(Profile(user_id=user_id, email=f"{user_id}@campus.test", role="user", plan=plan))
        db.commit()

    token = make_token(sub=user_id, email=f"{user_id}@campus.test", plan=claimed_plan, role="admin")
    headers = {"authorization": f"Bearer {token}"}
    ctx = SimpleNamespace(request_context=SimpleNamespace(request=SimpleNamespace(headers=headers)))
    profile = authenticate(ctx)
    assert profile.plan == plan
    with pytest.raises(ToolError, match="^permission_denied: "):
        require_role(profile, "admin")
    if plan == "free":
        with pytest.raises(ToolError, match="^premium_required: "):
            require_premium(profile)
    else:
        require_premium(profile)


@pytest.mark.anyio
async def test_daily_quota(post_chat, monkeypatch):
    now = datetime(2026, 12, 1, 5, 59, tzinfo=timezone.utc)
    monkeypatch.setitem(main.app.dependency_overrides, quota_clock, lambda: now)
    flow = AsyncMock(return_value=chat.ChatResult(reply="Hola", charts=[], tools_used=[]))
    monkeypatch.setattr(main, "run_chat", flow)
    with SessionLocal() as db:
        db.add(Profile(user_id="quota-premium", email="quota-premium@campus.test", role="user", plan="premium"))
        db.commit()

    for used in range(1, 16):
        response = await post_chat("quota-free")
        assert response.status_code == 200
        assert response.json()["quota"] == {"limit": 15, "used": used, "remaining": 15 - used}
    rejected = await post_chat("quota-free")
    assert rejected.status_code == 429
    assert rejected.json() == {
        "code": "quota_exceeded",
        "message": "Alcanzaste tu límite diario de mensajes.",
        "limit": 15,
        "remaining": 0,
    }
    assert flow.await_count == 15

    isolated = await post_chat("quota-other")
    assert isolated.json()["quota"] == {"limit": 15, "used": 1, "remaining": 14}

    for used in range(1, 17):
        response = await post_chat("quota-premium")
        assert response.status_code == 200
        assert response.json()["quota"] == {"limit": 200, "used": used, "remaining": 200 - used}

    now = datetime(2026, 12, 1, 6, 0, tzinfo=timezone.utc)
    reset = await post_chat("quota-free")
    assert reset.status_code == 200
    assert reset.json()["quota"] == {"limit": 15, "used": 1, "remaining": 14}


@pytest.mark.anyio
async def test_simultaneous_chat_requests_respect_quota(post_chat, monkeypatch):
    monkeypatch.setattr(settings, "free_daily_messages", 3)
    flow = AsyncMock(return_value=chat.ChatResult(reply="Hola", charts=[], tools_used=[]))
    monkeypatch.setattr(main, "run_chat", flow)

    responses = await asyncio.gather(*(post_chat("quota-concurrent") for _ in range(6)))
    assert sorted(response.status_code for response in responses) == [200, 200, 200, 429, 429, 429]
    accepted = [response.json()["quota"]["used"] for response in responses if response.status_code == 200]
    assert sorted(accepted) == [1, 2, 3]
    assert flow.await_count == 3
