from dataclasses import dataclass
from pathlib import Path
import os
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")

@dataclass(frozen=True)
class Settings:
    database_url: str = "sqlite:///runtime/repairconnect.db"
    mongo_uri: str = ""
    mongo_database: str = "repairconnect"
    llm_mode: str = "offline"
    model: str = "gpt-4o-mini"

    @classmethod
    def from_env(cls):
        return cls(
            os.getenv("DATABASE_URL", "sqlite:///runtime/repairconnect.db"),
            os.getenv("MONGODB_URI", ""),
            os.getenv("MONGO_DATABASE", "repairconnect"),
            os.getenv("LLM_MODE", "offline").lower(),
            os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
        )
