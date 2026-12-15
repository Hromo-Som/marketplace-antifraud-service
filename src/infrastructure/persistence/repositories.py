from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from src.application.ports.repositories import (
    FraudCaseRepository,
    ModerationCheckRepository,
)
from src.domain.entities import ModerationCheck, ModerationStatus
from src.infrastructure.persistence.models import FraudCaseModel, ModerationCheckModel


class SqlModerationCheckRepository(ModerationCheckRepository):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get(self, ad_id: int, content_hash: str) -> ModerationCheck | None:
        model = await self._session.scalar(
            select(ModerationCheckModel).where(
                ModerationCheckModel.ad_id == ad_id,
                ModerationCheckModel.content_hash == content_hash,
            )
        )
        if model is None:
            return None
        return ModerationCheck(
            ad_id=model.ad_id,
            user_id=model.user_id,
            content_hash=model.content_hash,
            ad_updated_at=model.ad_updated_at,
            status=ModerationStatus(model.status),
            reason_category=model.reason_category,
            reason=model.reason,
            probabilities=model.probabilities,
            answers=model.answers,
            model=model.model,
            usage=model.usage,
            error_code=model.error_code,
            checked_at=model.checked_at,
        )

    async def add(self, check: ModerationCheck) -> bool:
        stmt = (
            insert(ModerationCheckModel)
            .values(
                ad_id=check.ad_id,
                user_id=check.user_id,
                content_hash=check.content_hash,
                ad_updated_at=check.ad_updated_at,
                status=check.status.value,
                reason_category=check.reason_category,
                reason=check.reason,
                probabilities=check.probabilities,
                answers=check.answers,
                model=check.model,
                usage=check.usage,
                error_code=check.error_code,
                checked_at=check.checked_at,
            )
            .on_conflict_do_nothing(constraint="uq_check_ad_content")
            .returning(ModerationCheckModel.id)
        )
        return await self._session.scalar(stmt) is not None


class SqlFraudCaseRepository(FraudCaseRepository):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, ad_id: int, user_id: int, detected_at: datetime) -> bool:
        stmt = (
            insert(FraudCaseModel)
            .values(ad_id=ad_id, user_id=user_id, detected_at=detected_at)
            .on_conflict_do_nothing(constraint="uq_fraud_case_ad")
            .returning(FraudCaseModel.id)
        )
        return await self._session.scalar(stmt) is not None

    async def count_recent(self, user_id: int, since: datetime) -> int:
        result = await self._session.scalar(
            select(func.count(FraudCaseModel.id)).where(
                FraudCaseModel.user_id == user_id,
                FraudCaseModel.detected_at >= since,
            )
        )
        return int(result or 0)
