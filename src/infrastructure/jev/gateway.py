import json
from pathlib import Path
from typing import Any

import httpx

from src.domain.entities import AdSnapshot, ModerationDecision, ModerationStatus
from src.domain.exceptions import JevUnavailableError
from src.settings import Settings

REASONS = {
    "fraud": "Объявление заблокировано: обнаружены признаки мошенничества.",
    "spam": "Объявление заблокировано: текст похож на спам.",
    "unwanted_advertising": (
        "Объявление заблокировано: текст содержит нежелательную рекламу "
        "вместо предложения товара."
    ),
    "threat": "Объявление заблокировано: в тексте есть угроза причинить вред.",
    "violence": "Объявление заблокировано: текст содержит призыв к насилию.",
}
PROMPT_PATH = Path(__file__).with_name("jev_noul_v3.json")


class LmsJevGateway:
    def __init__(
        self, settings: Settings, client: httpx.AsyncClient | None = None
    ) -> None:
        self._settings = settings
        self._client = client or httpx.AsyncClient(timeout=30.0)
        self._prompt = json.loads(PROMPT_PATH.read_text(encoding="utf-8"))

    async def evaluate(self, ad: AdSnapshot) -> ModerationDecision:
        if not self._settings.lms_llm_api_key:
            raise JevUnavailableError("LMS_LLM_API_KEY is not configured")
        labels = {
            "title": "Заголовок",
            "description": "Описание",
            "price": "Цена",
            "category": "Категория",
            "city": "Город",
        }
        state = "\n".join(
            f"{labels[field]}: {getattr(ad, field)}"
            for field in self._prompt["state_fields"]
        )
        payload = {
            "state": state,
            "questions": self._prompt["questions"],
        }
        try:
            response = await self._client.post(
                self._settings.lms_llm_api_url,
                headers={"X-API-Key": self._settings.lms_llm_api_key},
                json=payload,
            )
            response.raise_for_status()
            body = response.json()
            answers = body.get("answers")
            model = body.get("model")
            if not isinstance(answers, dict) or not isinstance(model, str):
                raise ValueError("Invalid Jev answers")
            probabilities = {
                key: _probability(answers[key]) for key in REASONS if key in answers
            }
            if len(probabilities) != len(REASONS):
                raise ValueError("Jev response is missing category answers")
            usage = body.get("usage")
            category = max(probabilities, key=probabilities.get)
            blocked = probabilities[category] >= float(
                self._prompt["policy"]["threshold"]
            )
            return ModerationDecision(
                status=ModerationStatus.BLOCKED
                if blocked
                else ModerationStatus.ALLOWED,
                reason_category=category if blocked else None,
                reason=REASONS[category] if blocked else None,
                probabilities=probabilities,
                answers=answers,
                model=model,
                usage=usage if isinstance(usage, dict) else None,
            )
        except (httpx.HTTPError, ValueError, TypeError, KeyError) as exc:
            raise JevUnavailableError("Jev response unavailable or invalid") from exc


def _probability(answer: Any) -> float:
    if isinstance(answer, bool):
        return 1.0 if answer else 0.0
    if isinstance(answer, (int, float)) and 0 <= answer <= 1:
        return float(answer)
    if isinstance(answer, dict):
        for key in ("noul", "yes", "probability", "confidence"):
            value = answer.get(key)
            if (
                isinstance(value, (int, float))
                and not isinstance(value, bool)
                and 0 <= value <= 1
            ):
                return float(value)
    raise ValueError("Invalid Noul answer")
