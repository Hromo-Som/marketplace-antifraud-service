from contextlib import asynccontextmanager

from fastapi import FastAPI

from src.infrastructure.persistence.database import engine


@asynccontextmanager
async def lifespan(_: FastAPI):
    yield
    await engine.dispose()


app = FastAPI(title="Marketplace Anti-Fraud", lifespan=lifespan)


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}
