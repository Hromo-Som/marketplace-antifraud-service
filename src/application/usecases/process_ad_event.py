import hashlib
import json
from datetime import UTC, datetime, timedelta

from src.application.ports.gateways import (
    AccountGateway,
    AdModerationGateway,
    JevGateway,
)
from src.application.ports.uow import UnitOfWork
from src.domain.entities import (
    AdSnapshot,
    ModerationCheck,
    ModerationDecision,
    ModerationStatus,
)
from src.domain.exceptions import JevUnavailableError


class ProcessAdEvent:
    def __init__(
        self,
        uow: UnitOfWork,
        ad_gateway: AdModerationGateway,
        account_gateway: AccountGateway,
        jev_gateway: JevGateway,
    ) -> None:
        self._uow = uow
        self._ad_gateway = ad_gateway
        self._account_gateway = account_gateway
        self._jev_gateway = jev_gateway

    async def execute(self, ad_id: int) -> None:
        ad = await self._ad_gateway.get(ad_id)
        if ad is None or ad.status == "archived":
            return
        if ad.status == "blocked":
            async with self._uow as uow:
                fraud_count = await uow.fraud_cases.count_recent(
                    ad.user_id,
                    datetime.now(UTC) - timedelta(days=7),
                )
            if fraud_count >= 3:
                await self._account_gateway.soft_delete(ad.user_id)
                await self._ad_gateway.archive_user_ads(ad.user_id)
            return

        content_hash = _content_hash(ad)
        async with self._uow:
            check = await self._uow.checks.get(ad.id, content_hash)

        if check is None:
            decision = await self._evaluate(ad)
            check = ModerationCheck(
                ad_id=ad.id,
                user_id=ad.user_id,
                content_hash=content_hash,
                ad_updated_at=ad.updated_at,
                status=decision.status,
                reason_category=decision.reason_category,
                reason=decision.reason,
                probabilities=decision.probabilities,
                answers=decision.answers,
                model=decision.model,
                usage=decision.usage,
                error_code=decision.error_code,
                checked_at=datetime.now(UTC),
            )
            async with self._uow as uow:
                inserted = await uow.checks.add(check)
                if not inserted:
                    persisted = await uow.checks.get(ad.id, content_hash)
                    if persisted is not None:
                        check = persisted
                if check.reason_category == "fraud":
                    await uow.fraud_cases.add(ad.id, ad.user_id, check.checked_at)
                fraud_count = await uow.fraud_cases.count_recent(
                    ad.user_id,
                    check.checked_at - timedelta(days=7),
                )
                await uow.commit()
        else:
            async with self._uow as uow:
                if check.reason_category == "fraud":
                    await uow.fraud_cases.add(ad.id, ad.user_id, check.checked_at)
                fraud_count = await uow.fraud_cases.count_recent(
                    ad.user_id,
                    datetime.now(UTC) - timedelta(days=7),
                )
                await uow.commit()

        if check.status == ModerationStatus.BLOCKED and check.reason:
            await self._ad_gateway.block(ad, check.reason)

        if check.reason_category == "fraud" and fraud_count >= 3:
            await self._account_gateway.soft_delete(ad.user_id)
            await self._ad_gateway.archive_user_ads(ad.user_id)

    async def _evaluate(self, ad: AdSnapshot) -> ModerationDecision:
        try:
            return await self._jev_gateway.evaluate(ad)
        except JevUnavailableError:
            return ModerationDecision(
                status=ModerationStatus.ERROR,
                reason_category=None,
                reason=None,
                probabilities={},
                answers={},
                model=None,
                usage=None,
                error_code="jev_unavailable",
            )


def _content_hash(ad: AdSnapshot) -> str:
    content = {
        "title": ad.title,
        "description": ad.description,
        "price": ad.price,
        "category": ad.category,
        "city": ad.city,
        "updated_at": ad.updated_at.isoformat(),
    }
    serialized = json.dumps(
        content, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    )
    return hashlib.sha256(serialized.encode("utf-8")).hexdigest()
