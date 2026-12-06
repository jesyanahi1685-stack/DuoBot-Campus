"""Servidor MCP + API de Administrativo.

- GET  /health      verificacion de despliegue
- GET  /me          perfil del usuario autenticado (rol y plan)
- GET  /admin/ping  ejemplo de ruta restringida al rol admin
- POST /chat        chatbot (Claude + herramientas MCP)
- /mcp              endpoint MCP (HTTP streamable)
Agregar herramientas en app/tools/ y registrarlas aqui.
"""
import logging
from contextlib import asynccontextmanager
from datetime import datetime

from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from mcp.server.fastmcp import FastMCP
from mcp.server.transport_security import TransportSecuritySettings
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from app.auth import AuthError, authentication_required, current_profile, require_role
from app.billing import router as billing_router
from app.chat import ChatRequest, ChatResponse, run_chat
from app.config import settings
from app.conversations import (
    NOT_FOUND,
    ConversationNotFound,
    RegenerationConflict,
    RegenerationError,
    conversation_not_found,
    load_context,
    load_regeneration,
    regeneration_conflict,
    replace_reply,
    save_turn,
)
from app.conversations import router as conversations_router
from app.db import get_db
from app.guards import current_http_profile
from app.log_redaction import install_secret_filter
from app.models import Profile
from app.quota import QuotaExceeded, consume_chat_quota, quota_clock
from app.tool_meta import tool_meta
from app.tools import account, admin_analytics, admin_indicators

log = logging.getLogger("duobot.admin")

mcp = FastMCP(
    "duobot-admin",
    stateless_http=True,
    transport_security=TransportSecuritySettings(
        enable_dns_rebinding_protection=True,
        allowed_hosts=[h.strip() for h in settings.mcp_allowed_hosts.split(",") if h.strip()],
        allowed_origins=[settings.frontend_url],
    ),
)


@mcp.tool(meta=tool_meta(
    access={
        "authentication": "none",
        "profile_required": False,
        "role": None,
        "plans": None,
    },
    errors={},
))
def ping() -> str:
    """Herramienta de prueba: confirma que el servidor MCP responde."""
    return "pong desde DuoBot Campus - Administrativo"


account.register(mcp)
admin_indicators.register(mcp)
admin_analytics.register(mcp)


@asynccontextmanager
async def lifespan(_: FastAPI):
    install_secret_filter()
    async with mcp.session_manager.run():
        yield


app = FastAPI(title=settings.project_name, lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_url],
    allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "Mcp-Session-Id"],
)


app.include_router(billing_router)
app.include_router(conversations_router)
app.add_exception_handler(ConversationNotFound, conversation_not_found)
app.add_exception_handler(RegenerationConflict, regeneration_conflict)
app.add_exception_handler(AuthError, authentication_required)


@app.get("/health")
def health():
    return {"status": "ok", "service": "mcp-admin"}


@app.get("/me")
def me(profile: Profile = Depends(current_profile)):
    return {"user_id": profile.user_id, "email": profile.email, "role": profile.role, "plan": profile.plan}


@app.get("/admin/ping")
def admin_ping(_: Profile = Depends(require_role("admin"))):
    return {"ok": True}


@app.post(
    "/chat",
    response_model=ChatResponse,
    response_model_exclude_unset=True,
    responses={**NOT_FOUND, 409: {"model": RegenerationError}, 429: {"model": QuotaExceeded}},
)
async def chat(
    req: ChatRequest,
    authorization: str | None = Header(default=None),
    profile: Profile = Depends(current_http_profile),
    db: Session = Depends(get_db),
    now: datetime = Depends(quota_clock),
):
    if not settings.anthropic_api_key:
        raise HTTPException(status_code=503, detail="El asistente aun no esta configurado")
    quota = await run_in_threadpool(consume_chat_quota, profile, db, now)
    if isinstance(quota, QuotaExceeded):
        return JSONResponse(status_code=429, content=quota.model_dump())

    user_id = profile.user_id
    user_message = req.messages[-1]
    regeneration = None
    if req.conversation_id is None:
        messages = [message.model_dump() for message in req.messages]
    elif req.regenerate:
        regeneration = await run_in_threadpool(
            load_regeneration, db, user_id, req.conversation_id, user_message.content
        )
        messages = regeneration.messages
    else:
        messages = await run_in_threadpool(load_context, db, user_id, req.conversation_id)
        messages.append(user_message.model_dump())

    try:
        result = await run_chat(messages, authorization or "")
    except Exception as exc:
        log.error("Fallo el flujo del chat: %s", type(exc).__name__)
        raise HTTPException(status_code=502, detail="No se pudo obtener respuesta del asistente") from None
    if regeneration is None:
        conversation_id = await run_in_threadpool(
            save_turn, db, user_id, req.conversation_id, req.messages[0].content, user_message.content, result
        )
    else:
        conversation_id = await run_in_threadpool(replace_reply, db, user_id, regeneration, result)
    response = result.model_dump(exclude={"attachment"} if result.attachment is None else None)
    return ChatResponse(**response, quota=quota, conversation_id=conversation_id)


# El endpoint MCP queda en /mcp (se monta al final para no tapar las rutas anteriores)
app.mount("/", mcp.streamable_http_app())
