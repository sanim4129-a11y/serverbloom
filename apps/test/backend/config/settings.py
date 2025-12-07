from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    APP_NAME: str = "Calculator API"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = False
    # Add any other settings here, e.g., database connection strings if needed

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

settings = Settings()
