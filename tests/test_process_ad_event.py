from contextlib import AbstractAsyncContextManager
from dataclasses import replace
from datetime import UTC, datetime, timedelta

import pytest

from src.application.usecases.process_ad_event import ProcessAdEvent
from src.domain.entities import (
    AdSnapshot,
    ModerationCheck,
    ModerationDecision,
    ModerationStatus,
)
from src.domain.exceptions import JevUnavailableError


class Checks:
    def __init__(self) -> None:
        self.items: dict[tuple[int, str], ModerationCheck] = {}

    async def get(self, ad_id: int, content_hash: str) -> ModerationCheck | None:
        return self.items.get((ad_id, content_hash))

    async def add(self, check: ModerationCheck) -> bool:
        key = (check.ad_id, check.content_hash)
        if key in self.items:
            return False
        self.items[key] = check
        return True


class FraudCases:
    def __init__(self) -> None:
        self.items: dict[int, tuple[int, datetime]] = {}

    async def add(self, ad_id: int, user_id: int, detected_at: datetime) -> bool:
        if ad_id in self.items:
            return False
        self.items[ad_id] = (user_id, detected_at)
        return True

    async def count_recent(self, user_id: int, since: datetime) -> int:
        return sum(
            1
            for case_user_id, detected_at in self.items.values()
            if case_user_id == user_id and detected_at >= since
        )


class Uow(AbstractAsyncContextManager):
    def __init__(self) -> None:
        self.checks = Checks()
        self.fraud_cases = FraudCases()
        self.commits = 0

    async def __aenter__(self):
        return self

    async def __aexit__(self, *_):
        return None

    async def commit(self) -> None:
        self.commits += 1

    async def rollback(self) -> None:
        return None


class AdGateway:
    def __init__(self, snapshot: AdSnapshot) -> None:
        self.snapshot = snapshot
        self.blocked: list[tuple[int, str]] = []
        self.archived_users: list[int] = []

    async def get(self, ad_id: int) -> AdSnapshot | None:
        return self.snapshot if ad_id == self.snapshot.id else None

    async def block(self, ad: AdSnapshot, reason: str) -> bool:
        self.blocked.append((ad.id, reason))
        self.snapshot = replace(
            self.snapshot,
            status="blocked",
            updated_at=datetime.now(UTC),
        )
        return True

    async def archive_user_ads(self, user_id: int) -> None:
        self.archived_users.append(user_id)


class AccountGateway:
    def __init__(self) -> None:
        self.deleted: list[int] = []

    async def soft_delete(self, user_id: int) -> None:
        self.deleted.append(user_id)


class JevGateway:
    def __init__(self, decision: ModerationDecision | Exception) -> None:
        self.decision = decision
        self.calls = 0

    async def evaluate(self, _: AdSnapshot) -> ModerationDecision:
        self.calls += 1
        if isinstance(self.decision, Exception):
            raise self.decision
        return self.decision


def snapshot(ad_id: int = 1) -> AdSnapshot:
    return AdSnapshot(
        id=ad_id,
        user_id=42,
        title=f"Offer {ad_id}",
        description="Available for inspection",
        price=120,
        category="Goods",
        city="Test city",
        status="active",
        updated_at=datetime.now(UTC),
    )


def fraud_decision() -> ModerationDecision:
    return ModerationDecision(
        status=ModerationStatus.BLOCKED,
        reason_category="fraud",
        reason="Объявление заблокировано: обнаружены признаки мошенничества.",
        probabilities={"fraud": 0.96},
        answers={"fraud": {"type": "noul", "noul": 0.96}},
        model="jev-1.14.0",
        usage={"requests_charged": 5},
    )


def allowed_decision() -> ModerationDecision:
    return ModerationDecision(
        status=ModerationStatus.ALLOWED,
        reason_category=None,
        reason=None,
        probabilities={"fraud": 0.02},
        answers={"fraud": {"type": "noul", "noul": 0.02}},
        model="jev-1.14.0",
        usage={"requests_charged": 5},
    )


@pytest.mark.asyncio
async def test_unique_fraud_ads_soft_delete_account_at_three() -> None:
    uow = Uow()
    ad = AdGateway(snapshot())
    account = AccountGateway()
    jev = JevGateway(fraud_decision())
    now = datetime.now(UTC)
    await uow.fraud_cases.add(100, 42, now - timedelta(days=2))
    await uow.fraud_cases.add(101, 42, now - timedelta(days=1))

    process = ProcessAdEvent(uow, ad, account, jev)
    await process.execute(1)
    await process.execute(1)

    assert len(uow.fraud_cases.items) == 3
    assert len([case for case in uow.fraud_cases.items if case == 1]) == 1
    assert ad.blocked == [(1, fraud_decision().reason)]
    assert account.deleted == [42, 42]
    assert ad.archived_users == [42, 42]
    assert jev.calls == 1


@pytest.mark.asyncio
async def test_jev_outage_is_saved_as_error_and_does_not_block() -> None:
    uow = Uow()
    ad = AdGateway(snapshot())
    account = AccountGateway()
    jev = JevGateway(JevUnavailableError("offline"))

    await ProcessAdEvent(uow, ad, account, jev).execute(1)

    check = next(iter(uow.checks.items.values()))
    assert check.status == ModerationStatus.ERROR
    assert check.error_code == "jev_unavailable"
    assert ad.blocked == []
    assert account.deleted == []
    assert ad.archived_users == []
    assert uow.commits == 1


@pytest.mark.asyncio
async def test_each_active_ad_version_is_checked_once() -> None:
    uow = Uow()
    ad = AdGateway(snapshot())
    jev = JevGateway(allowed_decision())
    process = ProcessAdEvent(uow, ad, AccountGateway(), jev)

    await process.execute(1)
    await process.execute(1)
    ad.snapshot = replace(
        ad.snapshot, updated_at=datetime.now(UTC) + timedelta(seconds=1)
    )
    await process.execute(1)

    assert jev.calls == 2
    assert len(uow.checks.items) == 2
