"""Pruebas con el servidor REAL (uvicorn en un hilo): herramientas MCP y flujo del chat."""
import asyncio
import socket
import threading
import time
from types import SimpleNamespace

import pytest
import uvicorn
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

from app.chat import run_chat
from app.main import app

@pytest.fixture(scope="module")
def live_server():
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


async def _call(url, tool, token=None):
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    async with streamablehttp_client(url, headers=headers) as (r, w, _):
        async with ClientSession(r, w) as s:
            await s.initialize()
            return await s.call_tool(tool, {})


def test_descubre_herramientas(live_server):
    async def go():
        async with streamablehttp_client(live_server) as (r, w, _):
            async with ClientSession(r, w) as s:
                await s.initialize()
                return {t.name for t in (await s.list_tools()).tools}

    assert {"ping", "get_user_profile", "get_subscription_status"} <= asyncio.run(go())


def test_herramienta_con_token_valido(make_token, live_server):
    res = asyncio.run(_call(live_server, "get_user_profile", make_token(sub="mcp-1", email="mcp1@campus.test")))
    assert not res.isError
    assert "mcp1@campus.test" in res.content[0].text


def test_herramienta_sin_token_falla(live_server):
    res = asyncio.run(_call(live_server, "get_user_profile"))
    assert res.isError


def test_estado_de_suscripcion_por_defecto(make_token, live_server):
    res = asyncio.run(_call(live_server, "get_subscription_status", make_token(sub="mcp-2", email="mcp2@campus.test")))
    assert not res.isError
    assert "inactive" in res.content[0].text


class FakeLLM:
    """Simula a Claude: primero pide una herramienta, luego responde con su resultado."""

    def __init__(self):
        self.calls = 0
        self.messages = SimpleNamespace(create=self.create)

    async def create(self, **kwargs):
        self.calls += 1
        if self.calls == 1:
            assert any(t["name"] == "get_user_profile" for t in kwargs["tools"])
            block = SimpleNamespace(type="tool_use", id="tu_1", name="get_user_profile", input={})
            return SimpleNamespace(stop_reason="tool_use", content=[block])
        resultado = kwargs["messages"][-1]["content"][0]["content"]
        return SimpleNamespace(stop_reason="end_turn", content=[SimpleNamespace(type="text", text=f"Tus datos: {resultado}")])


def test_flujo_del_chat_con_mcp(make_token, live_server):
    token = make_token(sub="chat-1", email="chat1@campus.test")
    llm = FakeLLM()
    result = asyncio.run(
        run_chat([{"role": "user", "content": "¿Quién soy?"}], f"Bearer {token}", llm=llm, url=live_server)
    )
    assert "chat1@campus.test" in result.reply
    assert result.charts == []
    assert result.tools_used == ["get_user_profile"]
    assert llm.calls == 2
