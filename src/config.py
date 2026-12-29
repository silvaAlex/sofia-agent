import os
import re
from pathlib import Path
from typing import Literal, get_args

from pydantic import AliasChoices, Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

def _base_dir() -> Path:
    return Path(os.getenv("BASE_DIR") or Path(__file__).resolve().parents[1])


BASE_DIR = _base_dir()
TICKER_PATTERN = re.compile(r"^[A-Z0-9]{4,8}$")

AssetType = Literal[
    "acao",
    "fii",
    "stock",
    "bdr",
    "etf",
    "etf internacional",
    "reit",
    "cryptomoedas",
    "renda fixa",
    "tesouro direto",
    "fundos investimento",
    "outros",
]
ASSET_TYPES = set(get_args(AssetType))


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    llm_api_key: SecretStr | None = Field(
        default=None,
        validation_alias=AliasChoices("LLM_API_KEY", "API_KEY"),
    )
    llm_model: str = Field(
        default="gpt-4o-mini",
        validation_alias=AliasChoices("LLM_MODEL", "MODEL_NAME"),
    )
    llm_provider: Literal["openai"] = "openai"
    app_env: Literal["dev", "test", "prod"] = "dev"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"
    database_url: SecretStr = Field(
        default=SecretStr("sqlite:///./data/sofia.db"),
        validation_alias="DATABASE_URL",
    )

    @field_validator("llm_model")
    @classmethod
    def validate_llm_model(cls, value: str) -> str:
        model = value.strip()
        if not model:
            raise ValueError("LLM_MODEL must not be empty; set a model name such as 'gpt-4o-mini'.")
        return model


settings = Settings()
