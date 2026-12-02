"""Cuota de mensajes de chat por usuario y día."""
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from pydantic import BaseModel
from sqlalchemy import Date, bindparam, text
from sqlalchemy.orm import Session

from app.config import settings
from app.models import Profile

# El día de la cuota empieza a medianoche en Monterrey.
QUOTA_TIME_ZONE = ZoneInfo("America/Monterrey")


class ChatQuota(BaseModel):
    limit: int
    used: int
    remaining: int


class QuotaExceeded(BaseModel):
    code: str = "quota_exceeded"
    message: str = "Alcanzaste tu límite diario de mensajes."
    limit: int
    remaining: int = 0


def quota_clock() -> datetime:
    return datetime.now(timezone.utc)


def consume_chat_quota(
    profile: Profile,
    db: Session,
    now: datetime,
) -> ChatQuota | QuotaExceeded:
    limit = settings.premium_daily_messages if profile.plan == "premium" else settings.free_daily_messages
    used = db.execute(
        text("""
            INSERT INTO usage_counters (user_id, day, messages)
            VALUES (:user_id, :day, 1)
            ON CONFLICT (user_id, day) DO UPDATE
            SET messages = usage_counters.messages + 1
            WHERE usage_counters.messages < :limit
            RETURNING messages
        """).bindparams(bindparam("day", type_=Date)),
        {"user_id": profile.user_id, "day": now.astimezone(QUOTA_TIME_ZONE).date(), "limit": limit},
    ).scalar_one_or_none()
    db.commit()
    if used is None:
        return QuotaExceeded(limit=limit)
    return ChatQuota(limit=limit, used=used, remaining=limit - used)
