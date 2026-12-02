from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables or .env file."""

    bot_token: str
    db_path: str = "bot.db"

    ton_wallet_address: str = ""
    tonapi_key: str = ""
    usdt_jetton_master: str = "EQCxE6mUtQJKFnGfaROTKOt1lZbDiiX1kCixRv7Nw2Id_sDs"
    webapp_url: str = "https://vqujexjgvjuzcqh4uurl2eej.151.145.84.93.sslip.io"
    webapp_port: int = 8080

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


def load_settings() -> Settings:
    """Load and validate application settings."""
    return Settings()
