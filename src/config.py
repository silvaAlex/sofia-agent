import os
import re
from pathlib import Path
from typing import Literal, get_args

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
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")
    api_key: str = ""
    model_name: str = "gpt-4o-mini"
    app_env: str = "dev"
    log_level: str = "INFO"


settings = Settings()
