from abc import ABC, abstractmethod
from datetime import datetime

from src.domain.entities import ModerationCheck


class ModerationCheckRepository(ABC):
    @abstractmethod
    async def get(self, ad_id: int, content_hash: str) -> ModerationCheck | None: ...

    @abstractmethod
    async def add(self, check: ModerationCheck) -> bool: ...


class FraudCaseRepository(ABC):
    @abstractmethod
    async def add(self, ad_id: int, user_id: int, detected_at: datetime) -> bool: ...

    @abstractmethod
    async def count_recent(self, user_id: int, since: datetime) -> int: ...
