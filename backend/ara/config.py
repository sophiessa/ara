from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="ARA_", extra="ignore")

    database_url: str = "postgresql+psycopg://ara:ara@localhost:5432/ara"
    jwt_secret: str = "dev-only-change-me"
    jwt_algorithm: str = "HS256"
    access_ttl_minutes: int = 15
    refresh_ttl_days: int = 30
    otp_code: str = "424242"
    otp_ttl_seconds: int = 600
    media_dir: Path = Path(__file__).resolve().parents[1] / "var" / "media"


@lru_cache
def get_settings() -> Settings:
    return Settings()
