"""Flujo del chatbot: Claude + herramientas MCP.

El endpoint /chat actua como CLIENTE MCP: se conecta al /mcp de este mismo
servicio reenviando el JWT del usuario, descubre las herramientas (list_tools),
se las ofrece a Claude y ejecuta las que Claude pida (call_tool).
"""
import json
import logging
import os
import re
from typing import Literal, Self
from uuid import UUID

from anthropic import AsyncAnthropic
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client
from openpyxl.utils.exceptions import IllegalCharacterError
from pydantic import BaseModel, Field, ValidationError, model_validator
from starlette.concurrency import run_in_threadpool

from app.chat_documents import ChatAttachment, DOCUMENT_TOOL, DOCUMENT_TOOL_NAME, build_attachment
from app.charts import ChartSpec
from app.config import settings
from app.quota import ChatQuota

SYSTEM_PROMPT = (
    "Eres DuoBot Administrativo, un asistente del campus. Responde siempre en espanol, de forma breve y clara. "
    "Para datos de la cuenta, planes o analisis usa las herramientas disponibles; no inventes datos. "
    "Si una herramienta falla o el usuario no tiene permiso, explicalo con sencillez. "
    "Si el usuario pide un archivo, interpreta Word, doc y docx como DOCX, y Excel, xls, xlsx y hoja de cálculo como XLSX. "
    "Una petición breve del formato puede referirse al contenido anterior de la conversación. "
    "Usa generar_documento con el formato pedido después de obtener los datos necesarios. "
    "Si solo pregunta sobre el formato, responde a la consulta sin generar un archivo. "
    "Si un Word necesita gráficas, solicita primero las herramientas de datos que las devuelven. "
    "El archivo incorpora las gráficas válidas obtenidas en el turno. "
    "Solo confirma la entrega si la herramienta tuvo éxito. No pegues el contenido completo del archivo en la respuesta."
)
MAX_TURNS = 5
log = logging.getLogger(__name__)


class ChatResult(BaseModel):
    reply: str
    charts: list[ChartSpec]
    tools_used: list[str]
    premium_required: bool = False
    attachment: ChatAttachment | None = None


class ChatResponse(ChatResult):
    quota: ChatQuota
    conversation_id: UUID


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=4000)


class ChatRequest(BaseModel):
    messages: list[ChatMessage] = Field(min_length=1, max_length=20)
    conversation_id: UUID | None = None
    regenerate: bool = False

    @model_validator(mode="after")
    def require_user_message(self) -> Self:
        if self.messages[-1].role != "user":
            raise ValueError("El último mensaje debe ser del usuario.")
        if self.regenerate and self.conversation_id is None:
            raise ValueError("Para regenerar la respuesta se requiere una conversación.")
        return self


def _tool_result_content(result, tool_name: str, charts: list[ChartSpec]) -> str:
    text = "".join(block.text for block in result.content if block.type == "text")
    payload = result.structuredContent
    if not isinstance(payload, dict) or "chart" not in payload:
        # El servidor puede publicar el objeto solo como un bloque de texto JSON.
        try:
            payload = json.loads(text)
        except json.JSONDecodeError:
            if not text and isinstance(payload, dict):
                return json.dumps(payload, ensure_ascii=False)
            return text
    if not isinstance(payload, dict) or "chart" not in payload:
        return text

    remaining = dict(payload)
    raw_chart = remaining.pop("chart")
    text = json.dumps(remaining, ensure_ascii=False)
    if result.isError:
        return text
    try:
        charts.append(ChartSpec.model_validate(raw_chart))
    except ValidationError as exc:
        log.warning("gráfica inválida descartada de %s (%d errores)", tool_name, exc.error_count())
        return text
    return text + "\ngráfica mostrada al usuario"



def default_mcp_url() -> str:
    return settings.mcp_internal_url or f"http://127.0.0.1:{os.getenv('PORT', '8000')}/mcp"


def _assistant_blocks(content) -> list[dict]:
    blocks = []
    for b in content:
        if b.type == "text":
            blocks.append({"type": "text", "text": b.text})
        elif b.type == "tool_use":
            blocks.append({"type": "tool_use", "id": b.id, "name": b.name, "input": b.input})
    return blocks


def _premium_tool_error(result) -> bool:
    """Only an actual MCP denial can trigger the upgrade prompt, never model text."""
    if not result.isError:
        return False
    return any(
        block.type == "text" and re.match(r"^(?:Error executing tool [^:\n]+: )?premium_required:", block.text.strip())
        for block in result.content
    )


async def run_chat(messages: list[dict], authorization: str, llm=None, url: str | None = None) -> ChatResult:
    charts: list[ChartSpec] = []
    attachment = None
    tools_used: dict[str, None] = {}
    premium_required = False
    llm = llm or AsyncAnthropic(api_key=settings.anthropic_api_key)
    async with streamablehttp_client(url or default_mcp_url(), headers={"Authorization": authorization}) as (
        read,
        write,
        _,
    ):
        async with ClientSession(read, write) as session:
            await session.initialize()
            tools = [
                {"name": t.name, "description": t.description or "", "input_schema": t.inputSchema}
                for t in (await session.list_tools()).tools
            ]
            tools.append(DOCUMENT_TOOL)
            convo = list(messages)
            for _ in range(MAX_TURNS):
                resp = await llm.messages.create(
                    model=settings.anthropic_model,
                    max_tokens=4096,
                    system=SYSTEM_PROMPT,
                    tools=tools,
                    messages=convo,
                )
                if resp.stop_reason != "tool_use":
                    return ChatResult(
                        reply="".join(b.text for b in resp.content if b.type == "text")
                        or ("Tu archivo está listo." if attachment else ""),
                        attachment=attachment,
                        charts=charts,
                        tools_used=list(tools_used),
                        premium_required=premium_required,
                    )
                convo.append({"role": "assistant", "content": _assistant_blocks(resp.content)})
                tool_calls = [b for b in resp.content if b.type == "tool_use"]
                results = {}
                # Las gráficas del mismo lote deben estar disponibles antes de producir el documento.
                for b in sorted(tool_calls, key=lambda block: block.name == DOCUMENT_TOOL_NAME):
                    if b.name == DOCUMENT_TOOL_NAME:
                        try:
                            if attachment is not None:
                                raise ValueError("Ya existe un adjunto para esta respuesta.")
                            attachment = await run_in_threadpool(build_attachment, b.input, charts)
                            text = "Archivo adjuntado correctamente."
                            is_error = False
                        except (ValueError, IllegalCharacterError):
                            text = "No se pudo adjuntar el archivo. Solo se admite un adjunto válido por respuesta."
                            is_error = True
                        results[b.id] = {
                            "type": "tool_result", "tool_use_id": b.id, "content": text, "is_error": is_error,
                        }
                        continue
                    r = await session.call_tool(b.name, b.input)
                    tools_used.setdefault(b.name, None)
                    premium_required = premium_required or _premium_tool_error(r)
                    text = _tool_result_content(r, b.name, charts)
                    results[b.id] = {
                        "type": "tool_result", "tool_use_id": b.id, "content": text, "is_error": bool(r.isError),
                    }
                convo.append({"role": "user", "content": [results[b.id] for b in tool_calls]})
    return ChatResult(
        reply="Tu archivo está listo." if attachment else "No pude completar la consulta. Intenta reformular tu pregunta.",
        attachment=attachment,
        charts=charts,
        tools_used=list(tools_used),
        premium_required=premium_required,
    )
