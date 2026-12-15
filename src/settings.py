from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    database_url: str | None = None
    postgres_connection_string: str | None = None
    postgres_host: str = "localhost"
    postgres_port: int = 5438
    postgres_database_name: str = "antifraud_db"
    postgres_username: str = "postgres"
    postgres_password: str = "postgres"
    kafka_bootstrap_servers: str = Field(
        default="localhost:9092",
        validation_alias=AliasChoices("KAFKA_BOOTSTRAP_SERVERS", "KAFKA_BROKERS"),
    )
    kafka_topic_ads: str = Field(
        default="ads",
        validation_alias=AliasChoices("KAFKA_TOPIC_ADS", "KAFKA_TOPIC_MARKETPLACE_ADS"),
    )
    kafka_consumer_group: str = "marketplace-antifraud-service"
    ad_service_url: str = "http://localhost:8002"
    auth_service_url: str = "http://localhost:8000"
    lms_llm_api_key: str = ""
    lms_llm_api_url: str = "https://llm.python-labs.ru/v1/answers"

    @property
    def async_database_url(self) -> str:
        url = self.database_url or self.postgres_connection_string
        if url:
            if url.startswith("postgres://"):
                return url.replace("postgres://", "postgresql+asyncpg://", 1)
            if url.startswith("postgresql://"):
                return url.replace("postgresql://", "postgresql+asyncpg://", 1)
            return url
        return (
            "postgresql+asyncpg://"
            f"{self.postgres_username}:{self.postgres_password}@"
            f"{self.postgres_host}:{self.postgres_port}/{self.postgres_database_name}"
        )
