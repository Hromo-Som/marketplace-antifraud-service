from datetime import datetime

import httpx

from src.application.ports.gateways import AccountGateway, AdModerationGateway
from src.domain.entities import AdSnapshot


class AdHttpGateway(AdModerationGateway):
    def __init__(self, base_url: str, client: httpx.AsyncClient | None = None) -> None:
        self._client = client or httpx.AsyncClient(
            base_url=base_url.rstrip("/"), timeout=10.0
        )

    async def get(self, ad_id: int) -> AdSnapshot | None:
        response = await self._client.get(f"/internal/ads/{ad_id}")
        if response.status_code == 404:
            return None
        response.raise_for_status()
        body = response.json()
        return AdSnapshot(
            id=int(body.get("id", body.get("ad_id"))),
            user_id=int(body.get("user_id")),
            title=str(body.get("title", "")),
            description=str(body.get("description", "")),
            price=int(body.get("price")),
            category=str(body.get("category", "")),
            city=str(body.get("city", "")),
            status=str(body.get("status", "")),
            updated_at=datetime.fromisoformat(
                str(body.get("updated_at")).replace("Z", "+00:00")
            ),
        )

    async def block(self, ad: AdSnapshot, reason: str) -> bool:
        response = await self._client.post(
            f"/internal/ads/{ad.id}/block",
            json={"reason": reason, "expected_updated_at": ad.updated_at.isoformat()},
        )
        response.raise_for_status()
        return bool(response.json().get("applied", False))

    async def archive_user_ads(self, user_id: int) -> None:
        response = await self._client.post(f"/internal/users/{user_id}/ads/archive")
        response.raise_for_status()


class AuthHttpGateway(AccountGateway):
    def __init__(self, base_url: str, client: httpx.AsyncClient | None = None) -> None:
        self._client = client or httpx.AsyncClient(
            base_url=base_url.rstrip("/"), timeout=10.0
        )

    async def soft_delete(self, user_id: int) -> None:
        response = await self._client.delete(f"/internal/users/{user_id}")
        if response.status_code != 404:
            response.raise_for_status()
