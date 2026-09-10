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
    # Set true once the admin panel is served over HTTPS: it adds the `Secure`
    # flag to the login cookie so the browser never sends it over plain HTTP.
    # Must stay false for local development, which runs on http://127.0.0.1.
    admin_cookie_secure: bool = False

    media_root: Path = Path("./media")


settings = Settings()
