import asyncio
import json
import logging
import signal

from aiokafka import AIOKafkaConsumer

from src.application.usecases.process_ad_event import ProcessAdEvent
from src.infrastructure.http.clients import AdHttpGateway, AuthHttpGateway
from src.infrastructure.jev.gateway import LmsJevGateway
from src.infrastructure.persistence.database import SqlUnitOfWork
from src.settings import Settings

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("antifraud.consumer")


async def run() -> None:
    settings = Settings()
    consumer = AIOKafkaConsumer(
        settings.kafka_topic_ads,
        bootstrap_servers=settings.kafka_bootstrap_servers,
        group_id=settings.kafka_consumer_group,
        enable_auto_commit=False,
        auto_offset_reset="earliest",
    )
    ad = AdHttpGateway(settings.ad_service_url)
    auth = AuthHttpGateway(settings.auth_service_url)
    jev = LmsJevGateway(settings)
    stopping = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, stopping.set)
        except NotImplementedError:
            pass
    await consumer.start()
    try:
        while not stopping.is_set():
            batches = await consumer.getmany(timeout_ms=1000, max_records=20)
            for partition, messages in batches.items():
                for message in messages:
                    try:
                        payload = json.loads(message.value)
                        event_type = payload.get("event")
                        event_payload = payload.get("payload") or {}
                        if event_type in {"ad.created", "ad.updated"}:
                            ad_id = event_payload.get("ad_id")
                            if ad_id is None:
                                raise ValueError("Ad event has no ad id")
                            usecase = ProcessAdEvent(SqlUnitOfWork(), ad, auth, jev)
                            await usecase.execute(int(ad_id))
                        await consumer.commit({partition: message.offset + 1})
                    except Exception:
                        logger.exception(
                            "Anti-fraud event failed; retrying from current offset"
                        )
                        consumer.seek(partition, message.offset)
                        await asyncio.sleep(2)
                        break
    finally:
        await consumer.stop()
        await ad._client.aclose()
        await auth._client.aclose()
        await jev._client.aclose()


if __name__ == "__main__":
    asyncio.run(run())
