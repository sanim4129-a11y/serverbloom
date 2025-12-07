from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    "
    Application settings.

    Settings are loaded from environment variables or a .env file.