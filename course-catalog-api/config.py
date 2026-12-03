from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str
    secret_key: str = Field(min_length=32)
    access_token_minutes: int = 15
    env: str = "development"
    frontend_origin: str = "http://localhost:3000"
    graphql_introspection: bool = True
    sql_echo: bool = False

    # AI
    ai_mode: str = "mock"           # "mock" | "live"
    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"
    openai_embedding_model: str = "text-embedding-3-small"
    embedding_dimensions: int = 128
    search_min_score: float = 0.15

    # Video
    video_dir: str = "/data/videos"
    max_video_mb: int = 50

    # Production admin bootstrap
    admin_email: str = ""
    admin_password: str = ""


settings = Settings()
