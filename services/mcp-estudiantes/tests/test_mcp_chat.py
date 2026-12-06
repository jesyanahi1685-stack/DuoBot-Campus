"""Pruebas con el servidor REAL (uvicorn en un hilo): herramientas MCP y flujo del chat."""
import asyncio
import base64
from io import BytesIO
from types import SimpleNamespace

import pytest
from docx import Document
from openpyxl import load_workbook
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

from app.chat import run_chat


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



@pytest.mark.parametrize("file_format", ["docx", "xlsx"])
def test_chat_generates_office_attachment(make_token, live_server, file_format):
    async def create(**kwargs):
        previous = kwargs["messages"][-1]["content"]
        if isinstance(previous, str):
            assert any(tool["name"] == "generar_documento" for tool in kwargs["tools"])
            payload = {"format": file_format, "title": "Resumen del campus"}
            if file_format == "docx":
                payload["paragraphs"] = ["Primera sección"]
            else:
                payload["rows"] = [["Nombre", "Total"], ["=1+1", 12]]
            block = SimpleNamespace(type="tool_use", id="tu_doc", name="generar_documento", input=payload)
            return SimpleNamespace(stop_reason="tool_use", content=[block])
        assert previous == [
            {"type": "tool_result", "tool_use_id": "tu_doc", "content": "Archivo adjuntado correctamente.",
             "is_error": False}
        ]
        return SimpleNamespace(stop_reason="end_turn", content=[])

    token = make_token(sub="chat-doc", email="chat-doc@campus.test")
    llm = SimpleNamespace(messages=SimpleNamespace(create=create))
    result = asyncio.run(
        run_chat([{"role": "user", "content": f"Genera un {file_format}"}], f"Bearer {token}", llm=llm, url=live_server)
    )
    assert result.reply == "Tu archivo está listo."
    assert result.attachment.filename.endswith(f".{file_format}")
    file = BytesIO(base64.b64decode(result.attachment.content_base64))
    if file_format == "docx":
        assert [paragraph.text for paragraph in Document(file).paragraphs] == ["Resumen del campus", "Primera sección"]
    else:
        workbook = load_workbook(file)
        assert workbook.active["A2"].value == "=1+1"
        assert workbook.active["A2"].data_type == "s"
        assert workbook.active["B2"].value == 12
