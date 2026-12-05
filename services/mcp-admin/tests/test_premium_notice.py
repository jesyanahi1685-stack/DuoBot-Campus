from types import SimpleNamespace
from app.chat import _premium_tool_error


def result(text, error=True):
    return SimpleNamespace(isError=error, content=[SimpleNamespace(type="text", text=text)])


def test_only_mcp_premium_denial_triggers_upgrade():
    assert _premium_tool_error(result("premium_required: Se requiere el plan premium."))
    assert _premium_tool_error(result("Error executing tool run_clustering: premium_required: Se requiere el plan premium."))
    assert not _premium_tool_error(result("premium_required: ejemplo", False))
    assert not _premium_tool_error(result("permission_denied: Requiere admin."))
    assert not _premium_tool_error(result("Texto menciona premium_required: ejemplo"))


def test_chat_propagates_denial_not_llm_prose(monkeypatch):
    import asyncio
    from contextlib import asynccontextmanager
    from unittest.mock import AsyncMock
    from app import chat

    @asynccontextmanager
    async def transport(*args, **kwargs):
        yield None, None, None

    @asynccontextmanager
    async def session(*args):
        yield SimpleNamespace(initialize=AsyncMock(), list_tools=AsyncMock(return_value=SimpleNamespace(tools=[])),
                              call_tool=AsyncMock(return_value=SimpleNamespace(isError=True, structuredContent=None,
                                  content=[SimpleNamespace(type="text", text="premium_required: Se requiere el plan premium.")])))

    tool = SimpleNamespace(stop_reason="tool_use", content=[SimpleNamespace(type="tool_use", id="1", name="premium_tool", input={})])
    answer = SimpleNamespace(stop_reason="end_turn", content=[SimpleNamespace(type="text", text="No disponible.")])
    llm = SimpleNamespace(messages=SimpleNamespace(create=AsyncMock(side_effect=[tool, answer])))
    monkeypatch.setattr(chat, "streamablehttp_client", transport)
    monkeypatch.setattr(chat, "ClientSession", session)
    response = asyncio.run(chat.run_chat([{"role": "user", "content": "consulta"}], "Bearer fake", llm=llm, url="http://test/mcp"))
    assert response.premium_required is True
    assert response.reply == "No disponible."
