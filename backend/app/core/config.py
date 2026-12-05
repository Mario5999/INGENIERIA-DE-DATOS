from decimal import Decimal
from functools import lru_cache
from pathlib import Path

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file="Implementacion/.env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    postgres_dsn: SecretStr = Field(validation_alias="MIRAI_API_POSTGRES_DSN")
    mongo_uri: SecretStr = Field(validation_alias="MIRAI_API_MONGO_URI")
    mongo_database: str = Field(default="miraiacademy", validation_alias="MIRAI_MONGO_DATABASE")
    upload_root: Path = Field(default=Path("uploads"), validation_alias="MIRAI_UPLOAD_ROOT")
    neo4j_uri: str = Field(default="bolt://127.0.0.1:7688", validation_alias="MIRAI_NEO4J_URI")
    neo4j_username: str = Field(default="neo4j", validation_alias="MIRAI_NEO4J_USERNAME")
    neo4j_password: SecretStr = Field(validation_alias="MIRAI_NEO4J_PASSWORD")
    jwt_secret_key: SecretStr = Field(min_length=32, validation_alias="JWT_SECRET_KEY")
    jwt_expiration_minutes: int = Field(
        default=120,
        gt=0,
        validation_alias="JWT_EXPIRATION_MINUTES",
    )
    nota_minima_aprobatoria: Decimal = Field(
        default=Decimal("7.00"),
        ge=Decimal("0.00"),
        le=Decimal("10.00"),
        validation_alias="NOTA_MINIMA_APROBATORIA",
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()
