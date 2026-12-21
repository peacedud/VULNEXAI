from pathlib import Path
import sys
from typing import Literal
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field, SecretStr
from cryptography.fernet import Fernet

ROOT = Path(__file__).resolve().parents[2]
for service in (ROOT / "services").iterdir():
    if service.is_dir():
        sys.path.insert(0, str(service))


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT / ".env", extra="ignore")
    database_url: str
    redis_url: str
    encryption_key: SecretStr
    app_url: str = "http://localhost:3000"
    additional_origin: str = ""
    api_url: str = "http://127.0.0.1:8100"
    auth_mode: Literal["local", "supabase"] = "local"
    admin_user_id: str = ""
    supabase_url: str = ""
    supabase_anon_key: str = ""
    ai_provider: Literal["off", "openai", "anthropic", "gemini", "ollama"] = "off"
    ai_model: str = ""
    openai_api_key: SecretStr = SecretStr("")
    gemini_api_key: SecretStr = SecretStr("")
    anthropic_api_key: SecretStr = SecretStr("")
    ollama_url: str = "http://127.0.0.1:11434"
    max_upload_size: int = Field(8388608, ge=1024, le=16777216)
    scan_timeout: int = Field(120, ge=20, le=600)
    max_concurrent_scans: int = Field(2, ge=1, le=8)
    data_retention_days: int = Field(30, ge=1, le=365)


settings = Settings()
cipher = Fernet(settings.encryption_key.get_secret_value())
if settings.auth_mode == "supabase" and not (
    settings.supabase_url.startswith("https://") and settings.supabase_anon_key
):
    raise RuntimeError("Supabase authentication requires a project URL and public key")
