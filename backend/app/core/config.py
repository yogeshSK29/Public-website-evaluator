import json
from typing import List, Union
from pathlib import Path
from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent.parent
ENV_PATH = BACKEND_DIR / ".env"
DEFAULT_DB_PATH = BACKEND_DIR / "accessibility_evaluator.db"


class Settings(BaseSettings):
    PROJECT_NAME: str = "Digital Accessibility Evaluator"
    PROJECT_DESCRIPTION: str = (
        "AI-Powered Digital Accessibility Evaluation and Improvement System for Public Websites"
    )
    VERSION: str = "1.0.0"
    ENVIRONMENT: str = "development"
    PORT: int = 8000
    HOST: str = "0.0.0.0"

    # CORS Configuration — accepts either a JSON list or comma-separated string via CORS_ORIGINS env var
    CORS_ORIGINS: Union[List[str], str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:3000",
    ]
    CORS_ORIGIN_REGEX: str = ""

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def parse_cors_origins(cls, v):
        if isinstance(v, list):
            return [str(item).strip().rstrip("/") for item in v if str(item).strip()]
        if isinstance(v, str):
            raw = v.strip()
            if not raw:
                return []
            if raw.startswith("["):
                try:
                    parsed = json.loads(raw)
                    if isinstance(parsed, list):
                        return [str(item).strip().rstrip("/") for item in parsed if str(item).strip()]
                except json.JSONDecodeError:
                    pass
            return [origin.strip().rstrip("/") for origin in raw.split(",") if origin.strip()]
        return v

    # Database Configuration (SQLite locally; Neon PostgreSQL in production via DATABASE_URL)
    DATABASE_URL: str = f"sqlite:///{DEFAULT_DB_PATH.as_posix()}"
    DB_ECHO: bool = False

    @field_validator("DATABASE_URL", mode="after")
    @classmethod
    def normalize_database_url(cls, v: str) -> str:
        val = (v or "").strip()
        if val.startswith("postgres://"):
            return "postgresql+psycopg://" + val[len("postgres://"):]
        if val.startswith("postgresql://"):
            return "postgresql+psycopg://" + val[len("postgresql://"):]
        if val.startswith("sqlite:///./") or val.startswith("sqlite:////.") or val == "sqlite:///accessibility_evaluator.db":
            clean_name = val.split("sqlite:///")[-1].lstrip("./")
            target_path = BACKEND_DIR / clean_name
            return f"sqlite:///{target_path.as_posix()}"
        return val

    # AI Integration (kept strictly in backend environment variables)
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-3.5-flash"
    AI_RECOMMENDATION_TIMEOUT_SECONDS: float = 5.0
    AI_COOLDOWN_SECONDS: int = 60

    # Serverless Node.js Chromium Runner (used automatically on Vercel; unused in local dev)
    SCAN_RUNNER_URL: str = ""
    SCAN_RUNNER_SECRET: str = ""

    # Scanner Safety & Configurable Timeouts
    MAX_SCAN_TIMEOUT_SECONDS: int = 45
    NAVIGATION_TIMEOUT_SECONDS: int = 20
    HYDRATION_WAIT_MS: int = 600
    AXE_TIMEOUT_SECONDS: int = 15
    MAX_PAGE_REDIRECTS: int = 5
    BLOCK_PRIVATE_IPS: bool = True

    model_config = SettingsConfigDict(
        env_file=(str(ENV_PATH), ".env"),
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )


settings = Settings()
