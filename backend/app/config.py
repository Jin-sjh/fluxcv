"""
Application Configuration Module
Centralized configuration management with environment variables
"""

import os
from pathlib import Path
from typing import Optional, List
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict
from dotenv import load_dotenv

ENV_PATH = Path(os.environ.get("FLUXCV_ENV_FILE") or (Path(__file__).parent.parent / ".env"))

# 强制从 .env 文件加载环境变量，覆盖系统环境变量
env_vars = {}
if ENV_PATH.exists():
    with open(ENV_PATH, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                key, value = line.split("=", 1)
                env_vars[key.strip()] = value.strip()
                # 设置到 os.environ，强制覆盖
                os.environ[key.strip()] = value.strip()

load_dotenv(ENV_PATH, override=True)


class Settings(BaseSettings):
    """Application settings with environment variable support"""
    
    APP_NAME: str = "fluxCV API"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = Field(default=False, alias="DEBUG")
    
    FLUXCV_API_KEY: Optional[str] = Field(default=None, alias="FLUXCV_API_KEY")
    FLUXCV_BASE_URL: str = Field(
        default="https://api.openai.com/v1",
        alias="FLUXCV_BASE_URL"
    )
    DEFAULT_MODEL: str = Field(default="gpt-4o-mini", alias="DEFAULT_MODEL")
    INSTRUCTOR_MODEL: str = Field(default="gpt-4o-mini", alias="INSTRUCTOR_MODEL")
    
    SUPABASE_URL: Optional[str] = Field(default=None, alias="SUPABASE_URL")
    SUPABASE_KEY: Optional[str] = Field(default=None, alias="SUPABASE_KEY")
    
    # Admin token for every /api route except the open list (see app/security.py).
    # Empty or whitespace-only means unset: protected routes then return 503.
    FLUXCV_ADMIN_TOKEN: Optional[str] = Field(default=None, alias="FLUXCV_ADMIN_TOKEN")

    CORS_ORIGINS: str = Field(
        default="http://localhost:3000,http://localhost:3001,http://localhost:3002,http://localhost:3003,http://localhost:3004,http://localhost:3005,http://127.0.0.1:3000",
        alias="CORS_ORIGINS"
    )
    
    BACKEND_URL: str = Field(
        default="http://localhost:8000",
        alias="BACKEND_URL"
    )
    
    DATA_DIR: Path = Field(
        default_factory=lambda: Path(__file__).parent.parent / "data"
    )
    
    LOG_LEVEL: str = Field(default="INFO", alias="LOG_LEVEL")
    
    @property
    def cors_origins_list(self) -> List[str]:
        """Parse CORS origins from comma-separated string"""
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",")]
    
    @property
    def has_api_key(self) -> bool:
        """Check if API key is configured"""
        return bool(self.FLUXCV_API_KEY)
    
    @property
    def has_supabase(self) -> bool:
        """Check if Supabase is configured"""
        return bool(self.SUPABASE_URL and self.SUPABASE_KEY)
    
    model_config = SettingsConfigDict(
        env_file=str(ENV_PATH),
        env_file_encoding="utf-8",
        extra="ignore",
        env_prefix="",
    )


settings = Settings()

def get_settings() -> Settings:
    """Get application settings instance"""
    return settings
