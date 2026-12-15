from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from typing import Any


class ModerationStatus(StrEnum):
    ALLOWED = "allowed"
    BLOCKED = "blocked"
    ERROR = "error"


@dataclass(frozen=True)
class AdSnapshot:
    id: int
    user_id: int
    title: str
    description: str
    price: int
    category: str
    city: str
    status: str
    updated_at: datetime


@dataclass(frozen=True)
class ModerationDecision:
    status: ModerationStatus
    reason_category: str | None
    reason: str | None
    probabilities: dict[str, float]
    answers: dict[str, Any]
    model: str | None
    usage: dict[str, Any] | None
    error_code: str | None = None


@dataclass(frozen=True)
class ModerationCheck:
    ad_id: int
    user_id: int
    content_hash: str
    ad_updated_at: datetime
    status: ModerationStatus
    reason_category: str | None
    reason: str | None
    probabilities: dict[str, float]
    answers: dict[str, Any]
    model: str | None
    usage: dict[str, Any] | None
    error_code: str | None
    checked_at: datetime
