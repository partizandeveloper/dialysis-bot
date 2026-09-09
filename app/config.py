from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    bale_bot_token: str
    bale_api_base: str = "https://tapi.bale.ai"

    database_url: str = "sqlite+aiosqlite:///./dialysis.db"

    admin_username: str
    admin_password: str
    secret_key: str

    media_root: Path = Path("./media")


settings = Settings()
