from functools import lru_cache
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # App
    APP_NAME: str = "RepairConnect AI 2.0"
    APP_ENV: str = "development"
    DEBUG: bool = False
    API_V1_PREFIX: str = "/api/v1"
    LOG_LEVEL: str = "INFO"

    # AI / LLM
    LLM_PROVIDER: str = "offline"  # offline | openai | groq
    LLM_MODEL: str = "gpt-4o-mini"
    OPENAI_API_KEY: str = ""
    GROQ_API_KEY: str = ""

    # LangSmith
    LANGCHAIN_TRACING_V2: bool = False
    LANGCHAIN_PROJECT: str = "repairconnect-ai-2"
    LANGSMITH_API_KEY: str = ""
    LANGSMITH_ENDPOINT: str = "https://api.smith.langchain.com"

    # PostgreSQL
    DATABASE_URL: str = (
        "postgresql+psycopg://repairconnect:repairconnect_dev_pw@localhost:5432/repairconnect"
    )

    # MongoDB
    MONGODB_URL: str = (
        "mongodb://repairconnect:repairconnect_dev_pw@localhost:27017/?authSource=admin"
    )
    MONGODB_DB: str = "repairconnect_ai"

    # Security
    JWT_SECRET_KEY: str = "dev-only-jwt-secret-change-before-production-64-characters-long-key"
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRE_MINUTES: int = 480
    WEBHOOK_HMAC_SECRET: str = "dev-only-webhook-secret-change-before-production"
    RATE_LIMIT_REQUESTS_PER_MINUTE: int = 180

    # Demo Seed Accounts
    DEMO_ADMIN_EMAIL: str = "admin@repairconnect.local"
    DEMO_ADMIN_PASSWORD: str = "ChangeMeAdmin!2026"
    DEMO_OPERATOR_EMAIL: str = "ops@repairconnect.local"
    DEMO_OPERATOR_PASSWORD: str = "ChangeMeOps!2026"

    # CORS
    CORS_ORIGINS: str = "http://localhost:5173,http://localhost:3000,http://127.0.0.1:5173,http://127.0.0.1:3000"

    @property
    def cors_origins_list(self) -> List[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    @property
    def is_llm_live(self) -> bool:
        if self.LLM_PROVIDER == "openai" and self.OPENAI_API_KEY:
            return True
        if self.LLM_PROVIDER == "groq" and self.GROQ_API_KEY:
            return True
        return False

    @property
    def effective_llm_mode(self) -> str:
        return self.LLM_PROVIDER if self.is_llm_live else "offline"

    @property
    def is_langsmith_live(self) -> bool:
        return bool(self.LANGCHAIN_TRACING_V2 and self.LANGSMITH_API_KEY)


@lru_cache
def get_settings() -> Settings:
    return Settings()
