from datetime import UTC, datetime

import httpx
import pytest

from src.domain.entities import AdSnapshot, ModerationStatus
from src.infrastructure.jev.gateway import LmsJevGateway
from src.settings import Settings


def ad() -> AdSnapshot:
    return AdSnapshot(
        id=1,
        user_id=7,
        title="Велосипед",
        description="Продам велосипед, осмотр при встрече",
        price=12000,
        category="Спорт",
        city="Тестовск",
        status="active",
        updated_at=datetime.now(UTC),
    )


@pytest.mark.asyncio
async def test_jev_gateway_sends_frozen_prompt_and_blocks_at_threshold() -> None:
    captured: dict = {}

    async def handler(request: httpx.Request) -> httpx.Response:
        import json

        captured.update(json.loads(request.content))
        return httpx.Response(
            200,
            json={
                "model": "jev-1.14.0",
                "answers": {
                    key: {"type": "noul", "noul": 0.81 if key == "fraud" else 0.01}
                    for key in (
                        "fraud",
                        "spam",
                        "unwanted_advertising",
                        "threat",
                        "violence",
                    )
                },
                "usage": {"requests_charged": 5},
            },
        )

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    gateway = LmsJevGateway(Settings(lms_llm_api_key="test-key"), client)
    decision = await gateway.evaluate(ad())
    await client.aclose()

    assert decision.status == ModerationStatus.BLOCKED
    assert decision.reason_category == "fraud"
    assert decision.reason
    assert decision.model == "jev-1.14.0"
    assert captured["state"].startswith("Заголовок: Велосипед\nОписание:")
    assert captured["questions"]["fraud"]["instructions"]


@pytest.mark.asyncio
async def test_jev_gateway_fails_open_signal_on_invalid_response() -> None:
    from src.domain.exceptions import JevUnavailableError

    async def handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"answers": {}})

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    gateway = LmsJevGateway(Settings(lms_llm_api_key="test-key"), client)
    with pytest.raises(JevUnavailableError):
        await gateway.evaluate(ad())
    await client.aclose()
