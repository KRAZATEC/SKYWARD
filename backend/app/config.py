"""Environment-backed application settings."""

from pathlib import Path
from typing import Any

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


_PROJECT_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """Validated configuration shared by backend modules."""

    model_config = SettingsConfigDict(
        env_file=_PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
        populate_by_name=True,
    )

    app_name: str = "SKYWARD"
    environment: str = Field(default="development", alias="SKYWARD_ENV")
    api_v1_prefix: str = "/api/v1"
    log_level: str = Field(default="INFO", alias="SKYWARD_LOG_LEVEL")
    data_dir: Path = Field(default=_PROJECT_ROOT / "data", alias="SKYWARD_DATA_DIR")
    database_url: str | None = None
    cors_origins: list[str] = Field(
        default_factory=lambda: ["http://localhost:5173"],
    )
    groq_api_key: str | None = None
    groq_model: str = "llama-3.3-70b-versatile"
    groq_base_url: str = "https://api.groq.com"
    simulation_seed: int = 42

    @field_validator("cors_origins", mode="before")
    @classmethod
    def parse_cors_origins(cls, value: Any) -> Any:
        """Accept JSON settings or comma-separated origins from the environment."""
        if isinstance(value, str) and not value.lstrip().startswith("["):
            return [origin.strip() for origin in value.split(",") if origin.strip()]
        return value

    @property
    def resolved_database_url(self) -> str:
        """Return the configured database URL or a SQLite URL under the data directory."""
        if self.database_url:
            return self.database_url
        database_path = (self.data_dir / "database" / "skyward.db").resolve()
        return f"sqlite:///{database_path.as_posix()}"


settings = Settings()
