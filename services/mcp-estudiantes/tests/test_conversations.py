from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app import chat, main
from app.charts import ChartSpec
from app.config import settings
from app.db import SessionLocal
from app.models.base import Conversation, Message, UsageCounter

CHART = ChartSpec.model_validate({
    "type": "bar",
    "title": "Matrícula",
    "x": {"label": "Ciclo", "values": ["Enero"]},
    "series": [{"name": "Personas", "values": [3]}],
})


def payload(content, conversation_id=None, previous=()):
    body = {"messages": [*previous, {"role": "user", "content": content}]}
    if conversation_id is not None:
        body["conversation_id"] = str(conversation_id)
    return body


@pytest.fixture
def client():
    return TestClient(main.app)


@pytest.fixture
def auth(make_token):
    def headers(user_id):
        return {"Authorization": f"Bearer {make_token(sub=user_id, email=f'{user_id}@campus.test')}"}

    return headers


@pytest.fixture
def assistant(monkeypatch):
    monkeypatch.setattr(settings, "anthropic_api_key", "local-test")
    response = chat.ChatResult(reply="Respuesta", charts=[CHART], tools_used=["resumen"])
    flow = AsyncMock(return_value=response)
    monkeypatch.setattr(main, "run_chat", flow)
    return flow


def test_create_continue_and_restore_chart(client, auth, assistant, monkeypatch):
    monkeypatch.setattr(main, "run_chat", chat.run_chat)

    @asynccontextmanager
    async def fake_transport(*args, **kwargs):
        yield None, None, None

    @asynccontextmanager
    async def fake_session(*args, **kwargs):
        yield SimpleNamespace(
            initialize=AsyncMock(),
            list_tools=AsyncMock(return_value=SimpleNamespace(tools=[])),
            call_tool=AsyncMock(return_value=SimpleNamespace(
                structuredContent={"chart": CHART.model_dump(mode="json"), "summary": "Datos"},
                content=[],
                isError=False,
            )),
        )

    tool_turn = SimpleNamespace(stop_reason="tool_use", content=[
        SimpleNamespace(type="tool_use", id="resumen_1", name="resumen", input={}),
    ])
    text_turn = SimpleNamespace(stop_reason="end_turn", content=[
        SimpleNamespace(type="text", text="Respuesta"),
    ])
    seen = []

    async def create(**kwargs):
        seen.append(list(kwargs["messages"]))
        return tool_turn if len(seen) == 1 else text_turn

    monkeypatch.setattr(chat, "streamablehttp_client", fake_transport)
    monkeypatch.setattr(chat, "ClientSession", fake_session)
    monkeypatch.setattr(chat, "AsyncAnthropic", lambda **_: SimpleNamespace(messages=SimpleNamespace(create=create)))

    headers = auth("history-owner")
    first = "Explícame el resumen del semestre con una tabla de matrícula por carrera."
    created = client.post("/chat", headers=headers, json=payload(first))
    assert created.status_code == 200
    conversation_id = created.json()["conversation_id"]
    assert UUID(conversation_id).version == 4
    assert created.json()["quota"]["used"] == 1

    second = client.post(
        "/chat",
        headers=headers,
        json=payload("¿Y por carrera?", conversation_id, previous=[{"role": "user", "content": "Duplicado"}]),
    )
    assert second.status_code == 200
    assert second.json()["conversation_id"] == conversation_id
    assert seen[2] == [
        {"role": "user", "content": first},
        {"role": "assistant", "content": "Respuesta"},
        {"role": "user", "content": "¿Y por carrera?"},
    ]

    listed = client.get("/conversations", headers=headers).json()
    assert len(listed) == 1
    assert listed[0]["id"] == conversation_id
    assert listed[0]["title"] == first[:60]
    assert listed[0]["pinned"] is False
    assert datetime.fromisoformat(listed[0]["updated_at"]).tzinfo is not None

    detail = client.get(f"/conversations/{conversation_id}", headers=headers).json()
    assert detail["title"] == first[:60]
    assert [message["role"] for message in detail["messages"]] == ["user", "assistant", "user", "assistant"]
    assert [message["content"] for message in detail["messages"]] == [first, "Respuesta", "¿Y por carrera?", "Respuesta"]
    messages = detail["messages"]
    assert messages[0]["charts"] is None and messages[0]["tools_used"] is None
    assert messages[1]["charts"] == [CHART.model_dump(mode="json")]
    assert messages[1]["tools_used"] == ["resumen"]
    dates = [datetime.fromisoformat(message["created_at"]) for message in messages]
    assert dates == sorted(set(dates))


def test_attachment_is_private_and_restored_without_forwarding_its_bytes(client, auth, assistant):
    attachment = {
        "filename": "reporte.xlsx",
        "content_type": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        "content_base64": "UEsDBA==",
    }
    assistant.return_value = chat.ChatResult(reply="Reporte listo", charts=[], tools_used=[], attachment=attachment)
    owner = auth("attachment-owner")
    created = client.post("/chat", headers=owner, json=payload("Genera un Excel"))
    assert created.status_code == 200
    assert created.json()["attachment"] == attachment
    conversation_id = created.json()["conversation_id"]

    route = f"/conversations/{conversation_id}"
    history = client.get(route, headers=owner)
    assert history.status_code == 200
    assert history.json()["messages"][0]["attachment"] is None
    assert history.json()["messages"][1]["attachment"] == attachment
    assert client.get(route, headers=auth("attachment-other")).status_code == 404

    assistant.return_value = chat.ChatResult(reply="De acuerdo", charts=[], tools_used=[])
    continued = client.post("/chat", headers=owner, json=payload("Gracias", conversation_id))
    assert continued.status_code == 200
    assert assistant.await_args.args[0] == [
        {"role": "user", "content": "Genera un Excel"},
        {"role": "assistant", "content": "Reporte listo"},
        {"role": "user", "content": "Gracias"},
    ]


def test_isolation_identical_not_found_and_cascade(client, auth, assistant):
    owner = auth("history-alice")
    other = auth("history-bob")
    created = client.post("/chat", headers=owner, json=payload("Privado")).json()
    owned_id = created["conversation_id"]
    unknown_id = str(uuid4())
    assert client.get("/conversations", headers=other).json() == []
    for conversation_id in (owned_id, unknown_id):
        route = f"/conversations/{conversation_id}"
        responses = [
            client.get(route, headers=other),
            client.patch(route, headers=other, json={"title": "Ajeno", "pinned": True}),
            client.delete(route, headers=other),
            client.post("/chat", headers=other, json=payload("Acceso", conversation_id)),
        ]
        for response in responses:
            assert response.status_code == 404
            assert response.json() == {
                "code": "conversation_not_found",
                "message": "No se encontró la conversación.",
            }
    assert assistant.await_count == 1
    with SessionLocal() as db:
        assert db.scalar(select(func.count()).select_from(Message).where(Message.conversation_id == UUID(owned_id))) == 2
        assert db.scalar(select(UsageCounter.messages).where(UsageCounter.user_id == "history-bob")) == 2
    deleted = client.delete(f"/conversations/{owned_id}", headers=owner)
    assert deleted.status_code == 204 and not deleted.content
    with SessionLocal() as db:
        assert db.scalar(select(func.count()).select_from(Message).where(Message.conversation_id == UUID(owned_id))) == 0


def test_requires_authentication(client, assistant):
    route = f"/conversations/{uuid4()}"
    assert client.get("/conversations").status_code == 401
    assert client.get(route).status_code == 401
    assert client.patch(route, json={"pinned": True}).status_code == 401
    assert client.delete(route).status_code == 401
    assert client.post("/chat", json=payload("Hola")).status_code == 401
    assistant.assert_not_awaited()


def test_allows_patch_preflight_from_student_frontend(client):
    response = client.options(f"/conversations/{uuid4()}", headers={
        "Origin": settings.frontend_url,
        "Access-Control-Request-Method": "PATCH",
        "Access-Control-Request-Headers": "Authorization, Content-Type",
    })
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == settings.frontend_url


def test_rename_pin_and_unpin_preserve_history(client, auth, assistant):
    headers = auth("history-manage")
    first = client.post("/chat", headers=headers, json=payload("Primero")).json()["conversation_id"]
    second = client.post("/chat", headers=headers, json=payload("Segundo")).json()["conversation_id"]
    route = f"/conversations/{first}"
    assert [item["id"] for item in client.get("/conversations", headers=headers).json()] == [second, first]

    pinned = client.patch(route, headers=headers, json={"pinned": True})
    assert pinned.status_code == 200
    assert pinned.json()["pinned"] is True
    assert pinned.json()["title"] == "Primero"

    renamed = client.patch(route, headers=headers, json={"title": "  Mi conversación  "})
    assert renamed.status_code == 200
    assert renamed.json() == {**pinned.json(), "title": "Mi conversación"}
    assert [item["id"] for item in client.get("/conversations", headers=headers).json()] == [first, second]
    detail = client.get(route, headers=headers).json()
    assert detail["title"] == "Mi conversación"
    assert [message["content"] for message in detail["messages"]] == ["Primero", "Respuesta"]

    unpinned = client.patch(route, headers=headers, json={"pinned": False})
    assert unpinned.status_code == 200
    assert unpinned.json() == {**renamed.json(), "pinned": False}
    assert [item["id"] for item in client.get("/conversations", headers=headers).json()] == [second, first]


@pytest.mark.parametrize("changes", [
    {}, {"title": ""}, {"title": "   "}, {"title": "x" * 61}, {"title": None},
    {"pinned": None}, {"pinned": "true"}, {"pinned": True, "user_id": "otro"},
])
def test_rejects_invalid_conversation_changes(client, auth, changes):
    response = client.patch(f"/conversations/{uuid4()}", headers=auth("history-invalid"), json=changes)
    assert response.status_code == 422


def test_legacy_transcript_is_forwarded_on_creation(client, auth, assistant):
    headers = auth("history-legacy")
    previous = [
        {"role": "user", "content": "Primera pregunta"},
        {"role": "assistant", "content": "Primera respuesta"},
    ]
    body = payload("Última pregunta", previous=previous)
    created = client.post("/chat", json=body, headers=headers)
    assert created.status_code == 200
    assert assistant.await_args.args[0] == body["messages"]
    conversation_id = created.json()["conversation_id"]
    detail = client.get(f"/conversations/{conversation_id}", headers=headers).json()
    assert detail["title"] == "Primera pregunta"
    assert [message["content"] for message in detail["messages"]] == ["Última pregunta", "Respuesta"]


def test_quota_rejection_precedes_conversation_lookup(client, auth, assistant, monkeypatch):
    monkeypatch.setattr(settings, "free_daily_messages", 1)
    headers = auth("history-quota")
    assert client.post("/chat", headers=headers, json=payload("Primero")).status_code == 200
    rejected = client.post("/chat", headers=headers, json=payload("Segundo", uuid4()))
    assert rejected.status_code == 429
    assert rejected.json()["code"] == "quota_exceeded"
    assistant.assert_awaited_once()


def test_long_input_does_not_consume_quota(client, auth, assistant):
    user_id = "history-long"
    headers = auth(user_id)
    assert client.post("/chat", headers=headers, json=payload("x" * 4001)).status_code == 422
    assistant.assert_not_awaited()
    with SessionLocal() as db:
        assert db.scalar(select(UsageCounter).where(UsageCounter.user_id == user_id)) is None
        assert db.scalar(select(Conversation).where(Conversation.user_id == user_id)) is None
    accepted = client.post("/chat", headers=headers, json=payload("x" * 4000))
    assert accepted.status_code == 200 and accepted.json()["quota"]["used"] == 1


def test_claude_failure_does_not_store_turn(client, auth, assistant):
    headers = auth("history-failed")
    assistant.side_effect = RuntimeError("Claude unavailable")
    assert client.post("/chat", headers=headers, json=payload("Falla nueva")).status_code == 502
    assert client.get("/conversations", headers=headers).json() == []

    assistant.side_effect = None
    created = client.post("/chat", headers=headers, json=payload("Guardado")).json()
    conversation_id = created["conversation_id"]
    assert created["quota"]["used"] == 2

    assistant.side_effect = RuntimeError("Claude unavailable")
    assert client.post("/chat", headers=headers, json=payload("Falla continuada", conversation_id)).status_code == 502
    detail = client.get(f"/conversations/{conversation_id}", headers=headers).json()
    assert [message["content"] for message in detail["messages"]] == ["Guardado", "Respuesta"]


def test_uses_latest_twenty_and_lists_latest_fifty(client, auth, assistant):
    user_id = "history-limits"
    headers = auth(user_id)
    client.get("/conversations", headers=headers)
    now = datetime.now(timezone.utc) - timedelta(days=1)
    ids = [uuid4() for _ in range(51)]
    with SessionLocal() as db:
        db.add_all([
            Conversation(id=item_id, user_id=user_id, title=str(index), updated_at=now + timedelta(seconds=index))
            for index, item_id in enumerate(ids)
        ])
        db.flush()
        db.add_all([
            Message(
                conversation_id=ids[-1],
                role="assistant" if index % 2 else "user",
                content=str(index),
                created_at=now + timedelta(seconds=index),
            )
            for index in range(24)
        ])
        db.commit()

    listed = client.get("/conversations", headers=headers).json()
    assert [item["id"] for item in listed] == [str(item_id) for item_id in reversed(ids[1:])]
    response = client.post("/chat", headers=headers, json=payload("Actual", ids[-1]))
    assert response.status_code == 200
    assert [msg["content"] for msg in assistant.await_args.args[0]] == [*[str(i) for i in range(4, 24)], "Actual"]


def test_deleted_while_claude_runs_is_not_recreated(client, auth, assistant):
    headers = auth("history-delete-inflight")
    created = client.post("/chat", headers=headers, json=payload("Inicial")).json()
    conversation_id = created["conversation_id"]

    async def respond(*args, **kwargs):
        assert client.delete(f"/conversations/{conversation_id}", headers=headers).status_code == 204
        return assistant.return_value

    assistant.side_effect = respond
    response = client.post("/chat", headers=headers, json=payload("En curso", conversation_id))
    assert response.status_code == 404
    assert client.get("/conversations", headers=headers).json() == []
    with SessionLocal() as db:
        assert db.scalar(select(Message).where(Message.conversation_id == UUID(conversation_id))) is None
