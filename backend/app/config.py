from functools import lru_cache
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


ROOT_DIR = Path(__file__).resolve().parent.parent.parent
CACHE_DIR = ROOT_DIR / "backend" / ".cache"
CACHE_DIR.mkdir(parents=True, exist_ok=True)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(ROOT_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    kite_api_key: str = ""
    kite_api_secret: str = ""
    kite_access_token: str = ""
    kite_redirect_url: str = "http://127.0.0.1:8000/api/kite/callback"

    default_horizon_months: int = 9

    quote_cache_ttl_seconds: int = 300
    fundamentals_cache_ttl_seconds: int = 3600
    macro_cache_ttl_seconds: int = 600
    news_cache_ttl_seconds: int = 900

    enable_claude_cli: bool = True
    enable_codex_cli: bool = True
    claude_cli_bin: str = "claude"
    codex_cli_bin: str = "codex"
    cli_timeout_seconds: int = 45


@lru_cache
def get_settings() -> Settings:
    return Settings()
