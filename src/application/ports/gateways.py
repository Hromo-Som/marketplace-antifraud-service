from abc import ABC, abstractmethod

from src.domain.entities import AdSnapshot, ModerationDecision


class AdModerationGateway(ABC):
    @abstractmethod
    async def get(self, ad_id: int) -> AdSnapshot | None: ...

    @abstractmethod
    async def block(self, ad: AdSnapshot, reason: str) -> bool: ...

    @abstractmethod
    async def archive_user_ads(self, user_id: int) -> None: ...


class AccountGateway(ABC):
    @abstractmethod
    async def soft_delete(self, user_id: int) -> None: ...


class JevGateway(ABC):
    @abstractmethod
    async def evaluate(self, ad: AdSnapshot) -> ModerationDecision: ...
