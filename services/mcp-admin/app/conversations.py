"""Historial privado y persistencia de los turnos del chat."""
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Annotated, Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, Request, Response
from fastapi.responses import JSONResponse
from pydantic import AwareDatetime, BaseModel, ConfigDict, StrictBool, StringConstraints, field_validator, model_validator
from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session

from app.charts import ChartSpec
from app.chat import ChatResult
from app.chat_documents import ChatAttachment
from app.db import get_db
from app.guards import current_http_profile
from app.models.base import Conversation, Message, Profile

router = APIRouter()
MAX_CONVERSATIONS = 50
CONTEXT_MESSAGES = 20


class ConversationNotFound(Exception):
    """Una conversación no existe o pertenece a otro usuario."""


class ConversationError(BaseModel):
    code: Literal["conversation_not_found"] = "conversation_not_found"
    message: str = "No se encontró la conversación."


NOT_FOUND = {404: {"model": ConversationError}}


async def conversation_not_found(_: Request, __: ConversationNotFound) -> JSONResponse:
    return JSONResponse(status_code=404, content=ConversationError().model_dump())


class RegenerationConflict(Exception):
    """Cambió el último turno mientras se regeneraba su respuesta."""


class RegenerationError(BaseModel):
    code: Literal["chat_turn_changed"] = "chat_turn_changed"
    message: str = "El último turno cambió. Vuelve a cargar la conversación e inténtalo de nuevo."


async def regeneration_conflict(_: Request, __: RegenerationConflict) -> JSONResponse:
    return JSONResponse(status_code=409, content=RegenerationError().model_dump())


def _as_utc(value: datetime) -> datetime:
    # SQLite devuelve las fechas almacenadas sin información de zona horaria.
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)


class ConversationItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    title: str
    pinned: bool
    updated_at: AwareDatetime

    @field_validator("updated_at", mode="before")
    @classmethod
    def updated_at_utc(cls, value: datetime) -> datetime:
        return _as_utc(value)


class ConversationPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=60)] | None = None
    pinned: StrictBool | None = None

    @model_validator(mode="after")
    def require_changes(self) -> "ConversationPatch":
        changes = self.model_dump(exclude_unset=True)
        if not changes or None in changes.values():
            raise ValueError("Envía un título o un estado de fijación válido.")
        return self


class StoredMessage(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    role: Literal["user", "assistant"]
    content: str
    charts: list[ChartSpec] | None
    tools_used: list[str] | None
    attachment: ChatAttachment | None = None
    created_at: AwareDatetime

    @field_validator("created_at", mode="before")
    @classmethod
    def created_at_utc(cls, value: datetime) -> datetime:
        return _as_utc(value)


class ConversationDetail(BaseModel):
    id: UUID
    title: str
    messages: list[StoredMessage]


def _owned_conversation(db: Session, user_id: str, conversation_id: UUID) -> Conversation:
    conversation = db.scalar(
        select(Conversation).where(Conversation.id == conversation_id, Conversation.user_id == user_id)
    )
    if conversation is None:
        raise ConversationNotFound
    return conversation


@router.get("/conversations", response_model=list[ConversationItem])
def list_conversations(
    profile: Profile = Depends(current_http_profile),
    db: Session = Depends(get_db),
) -> list[ConversationItem]:
    conversations = db.scalars(
        select(Conversation)
        .where(Conversation.user_id == profile.user_id)
        .order_by(Conversation.pinned.desc(), Conversation.updated_at.desc(), Conversation.id.desc())
        .limit(MAX_CONVERSATIONS)
    )
    return [ConversationItem.model_validate(conversation) for conversation in conversations]


@router.get("/conversations/{conversation_id}", response_model=ConversationDetail, responses=NOT_FOUND)
def get_conversation(
    conversation_id: UUID,
    profile: Profile = Depends(current_http_profile),
    db: Session = Depends(get_db),
) -> ConversationDetail:
    conversation = _owned_conversation(db, profile.user_id, conversation_id)
    messages = db.scalars(
        select(Message)
        .where(Message.conversation_id == conversation.id)
        .order_by(Message.created_at, Message.id)
    )
    return ConversationDetail(
        id=conversation.id,
        title=conversation.title,
        messages=[StoredMessage.model_validate(message) for message in messages],
    )


@router.patch("/conversations/{conversation_id}", response_model=ConversationItem, responses=NOT_FOUND)
def patch_conversation(
    conversation_id: UUID,
    changes: ConversationPatch,
    profile: Profile = Depends(current_http_profile),
    db: Session = Depends(get_db),
) -> ConversationItem:
    conversation = db.scalar(
        update(Conversation)
        .where(Conversation.id == conversation_id, Conversation.user_id == profile.user_id)
        .values(**changes.model_dump(exclude_unset=True))
        .returning(Conversation)
    )
    if conversation is None:
        raise ConversationNotFound
    result = ConversationItem.model_validate(conversation)
    db.commit()
    return result


@router.delete("/conversations/{conversation_id}", status_code=204, responses=NOT_FOUND)
def delete_conversation(
    conversation_id: UUID,
    profile: Profile = Depends(current_http_profile),
    db: Session = Depends(get_db),
) -> Response:
    deleted = db.scalar(
        delete(Conversation)
        .where(Conversation.id == conversation_id, Conversation.user_id == profile.user_id)
        .returning(Conversation.id)
    )
    if deleted is None:
        raise ConversationNotFound
    db.commit()
    return Response(status_code=204)


def load_context(db: Session, user_id: str, conversation_id: UUID) -> list[dict[str, str]]:
    _owned_conversation(db, user_id, conversation_id)
    recent = db.execute(
        select(Message.role, Message.content)
        .where(Message.conversation_id == conversation_id)
        .order_by(Message.created_at.desc(), Message.id.desc())
        .limit(CONTEXT_MESSAGES)
    ).all()
    # Termina la transacción de lectura antes de esperar al asistente.
    db.rollback()
    return [{"role": role, "content": content} for role, content in reversed(recent)]


@dataclass(frozen=True)
class Regeneration:
    conversation_id: UUID
    assistant_id: UUID
    assistant_created_at: datetime
    messages: list[dict[str, str]]


def load_regeneration(
    db: Session, user_id: str, conversation_id: UUID, expected_question: str
) -> Regeneration:
    _owned_conversation(db, user_id, conversation_id)
    recent = db.execute(
        select(Message.id, Message.created_at, Message.role, Message.content)
        .where(Message.conversation_id == conversation_id)
        .order_by(Message.created_at.desc(), Message.id.desc())
        .limit(CONTEXT_MESSAGES + 2)
    ).all()
    db.rollback()
    if len(recent) < 2 or recent[0].role != "assistant" or recent[1].role != "user":
        raise RegenerationConflict
    if recent[1].content != expected_question:
        raise RegenerationConflict

    latest = recent[0]
    return Regeneration(
        conversation_id=conversation_id,
        assistant_id=latest.id,
        assistant_created_at=latest.created_at,
        messages=[{"role": row.role, "content": row.content} for row in reversed(recent[1:])],
    )


def _lock_conversation(db: Session, user_id: str, conversation_id: UUID) -> Conversation:
    # Bloquea la escritura de turnos y la eliminación, también en SQLite.
    conversation = db.scalar(
        update(Conversation)
        .where(Conversation.id == conversation_id, Conversation.user_id == user_id)
        .values(updated_at=Conversation.updated_at)
        .returning(Conversation)
    )
    if conversation is None:
        raise ConversationNotFound
    return conversation


def _assistant_fields(result: ChatResult) -> dict:
    return {
        "content": result.reply,
        "charts": [chart.model_dump(mode="json") for chart in result.charts],
        "tools_used": result.tools_used,
        "attachment": result.attachment.model_dump(mode="json") if result.attachment else None,
    }


def replace_reply(db: Session, user_id: str, regeneration: Regeneration, result: ChatResult) -> UUID:
    conversation_id = regeneration.conversation_id
    conversation = _lock_conversation(db, user_id, conversation_id)
    latest = db.execute(
        select(Message.id, Message.created_at)
        .where(Message.conversation_id == conversation_id)
        .order_by(Message.created_at.desc(), Message.id.desc())
        .limit(1)
    ).one_or_none()
    if latest is None or latest.id != regeneration.assistant_id or latest.created_at != regeneration.assistant_created_at:
        db.rollback()
        raise RegenerationConflict

    answered_at = max(datetime.now(timezone.utc), _as_utc(conversation.updated_at) + timedelta(microseconds=1))
    db.execute(
        update(Message)
        .where(Message.id == latest.id)
        .values(created_at=answered_at, **_assistant_fields(result))
    )
    conversation.updated_at = answered_at
    db.commit()
    return conversation_id


def save_turn(
    db: Session,
    user_id: str,
    conversation_id: UUID | None,
    first_message: str,
    user_message: str,
    result: ChatResult,
) -> UUID:
    if conversation_id is None:
        conversation = Conversation(id=uuid4(), user_id=user_id, title=first_message[:60])
        db.add(conversation)
        started_at = datetime.now(timezone.utc)
        conversation.created_at = started_at
    else:
        conversation = _lock_conversation(db, user_id, conversation_id)
        started_at = max(datetime.now(timezone.utc), _as_utc(conversation.updated_at) + timedelta(microseconds=1))

    ended_at = started_at + timedelta(microseconds=1)
    conversation.updated_at = ended_at
    stored_id = conversation.id
    db.flush()
    db.add_all(
        [
            Message(conversation_id=stored_id, role="user", content=user_message, created_at=started_at),
            Message(
                conversation_id=stored_id,
                role="assistant",
                created_at=ended_at,
                **_assistant_fields(result),
            ),
        ]
    )
    db.commit()
    return stored_id
