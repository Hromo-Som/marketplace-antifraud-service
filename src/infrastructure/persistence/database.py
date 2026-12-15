from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from src.settings import Settings

settings = Settings()
engine = create_async_engine(settings.async_database_url, pool_pre_ping=True)
session_factory = async_sessionmaker(engine, expire_on_commit=False)


class SqlUnitOfWork:
    def __init__(self) -> None:
        self.session: AsyncSession | None = None

    async def __aenter__(self) -> "SqlUnitOfWork":
        from src.infrastructure.persistence.repositories import (
            SqlFraudCaseRepository,
            SqlModerationCheckRepository,
        )

        self.session = session_factory()
        self.checks = SqlModerationCheckRepository(self.session)
        self.fraud_cases = SqlFraudCaseRepository(self.session)
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb) -> None:
        if self.session is None:
            return
        if exc_type is not None:
            await self.rollback()
        await self.session.close()

    async def commit(self) -> None:
        if self.session is not None:
            await self.session.commit()

    async def rollback(self) -> None:
        if self.session is not None:
            await self.session.rollback()
