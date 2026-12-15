# Сервис антифрода Маркета

Сервис читает события `ad.created` и `ad.updated` из Kafka-топика объявлений,
загружает актуальное объявление через внутренний API Ad и проверяет его вопросы
Jeva через шлюз LMS LLM. Jev возвращает сигналы; сервис применяет политику
площадки и сохраняет результаты в собственной PostgreSQL.

Если вероятность хотя бы по одной категории достигает `0.80`, объявление
блокируется с понятным продавцу объяснением на русском. Ошибка Jev или неверный
ответ сохраняются как результат `error`; в этом случае объявление остаётся
доступным. Для подсчёта мошеннических объявлений используется уникальный ID
объявления: три разных объявления за скользящие семь суток приводят к мягкому
удалению аккаунта через Auth и архивации активных объявлений через Ad.

Вопросы и политика загружаются из выбранного варианта `jev_noul_v3`. Его
эксперименты и результаты на датасете описаны в мета-репозитории лаборатории:
[`docs/antifraud/experiments/README.md`](../../docs/antifraud/experiments/README.md).

## Локальный запуск

Добавьте `LMS_LLM_API_KEY` в корневой `.env` лаборатории. Не добавляйте этот файл
в Git. Из корня лаборатории запустите:

```bash
docker compose up -d --build antifraud-postgres antifraud-migrate antifraud-service antifraud-consumer
```

Сервис использует существующий Kafka-топик `ads`; отдельный топик антифрода не
нужен. При запуске контейнер сначала применяет миграции Alembic, затем
поднимаются API и Kafka consumer. API предоставляет `/health` на порту `8000`.

## Переменные окружения

| Переменная | Назначение |
| --- | --- |
| `DATABASE_URL` или `POSTGRES_*` | Подключение к собственной базе антифрода |
| `KAFKA_BOOTSTRAP_SERVERS` или `KAFKA_BROKERS` | Адрес брокера |
| `KAFKA_TOPIC_ADS` или `KAFKA_TOPIC_MARKETPLACE_ADS` | Топик событий Ad; по умолчанию `ads` |
| `AD_SERVICE_URL` | Внутренний адрес Ad |
| `AUTH_SERVICE_URL` | Внутренний адрес Auth |
| `LMS_LLM_API_KEY` | Ключ Jev-провайдера `typesafe` для LMS LLM Gateway |
| `LMS_LLM_API_URL` | URL шлюза; по умолчанию `https://llm.python-labs.ru/v1/answers` |

Проверки перед коммитом:

```bash
uv sync --frozen --python 3.13
uv run ruff check src/ bin/
uv run ruff format --check src/ bin/
uv run pytest tests/ -q
```
