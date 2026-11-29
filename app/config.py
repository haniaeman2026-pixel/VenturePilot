from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    app_name: str = "VenturePilot AI"
    environment: str = "development"
    groq_api_key: str = ""
    groq_model: str = "openai/gpt-oss-20b"
    database_path: str = "data/venturepilot.db"
    knowledge_dir: str = "knowledge_base"
    max_tokens: int = 2200
    temperature: float = 0.25

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

settings = Settings()
