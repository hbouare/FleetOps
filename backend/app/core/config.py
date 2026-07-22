from functools import lru_cache
from typing import Literal, Self

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

LOCAL_SECRET_KEY = "local-development-secret-change-me-32"


class Settings(BaseSettings):
    app_name: str = "FleetOps API"
    app_env: Literal["local", "test", "production"] = "local"
    database_url: str = "sqlite:///./fleetops.db"
    secret_key: str = LOCAL_SECRET_KEY
    access_token_minutes: int = 30
    refresh_token_days: int = 7
    cors_origins: str = "http://localhost:5173"
    cookie_secure: bool = False
    cookie_samesite: Literal["lax", "strict", "none"] = "lax"
    upload_root: str = "uploads"
    upload_max_bytes: int = 10 * 1024 * 1024
    model_config = SettingsConfigDict(env_file="../.env", extra="ignore")

    @property
    def cors_list(self) -> list[str]:
        return [item.strip() for item in self.cors_origins.split(",")]

    @model_validator(mode="after")
    def validate_production_security(self) -> Self:
        if self.app_env != "production":
            return self
        if self.secret_key == LOCAL_SECRET_KEY or len(self.secret_key) < 32:
            raise ValueError("SECRET_KEY must be replaced by a random value of at least 32 characters in production")
        if not self.cookie_secure:
            raise ValueError("COOKIE_SECURE must be enabled in production")
        if self.cookie_samesite == "none" and not self.cookie_secure:
            raise ValueError("SameSite=None cookies require COOKIE_SECURE=true")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
