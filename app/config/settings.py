"""
Application configuration settings (   )
"""
import os
from functools import lru_cache
from typing import List

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings."""
    
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
    )
    
    # Application Configuration
    APP_NAME: str = "heapoverlord"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = True
    ENVIRONMENT: str = "development"
    
    # Server Configuration
    HOST: str = "0.0.0.0"
    PORT: int = 8000
    
    # Database Configuration
    DATABASE_URL: str = "sqlite+aiosqlite:///./dataline.db"
    
    # Security
    SECRET_KEY: str = Field(
        default="ecret key",
        description="Secret key for JWT tokens"
        ###hopefully dont get int auth because i hate it 
    )
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    ALGORITHM: str = "HS256"
    
    # CORS Configuration
    CORS_ORIGINS: List[str] = [
        "http://localhost:3000",
        "http://localhost:3001", 
        "http://127.0.0.1:3000"
    ]
    CORS_ALLOW_CREDENTIALS: bool = True
    CORS_ALLOW_METHODS: List[str] = ["*"]
    CORS_ALLOW_HEADERS: List[str] = ["*"]
    
    # AI/LLM Configuration
    OPENAI_API_KEY: str = Field(default="", description="OpenAI API key")
    OPENAI_MODEL: str = "gpt-3.5-turbo"
    OPENAI_MAX_TOKENS: int = 1000
    OPENAI_TEMPERATURE: float = 0.1
    
    # Langsmith Configuration 
    LANGCHAIN_TRACING_V2: bool = False
    LANGCHAIN_API_KEY: str = ""
    LANGCHAIN_PROJECT: str = ""
    
    # File Upload Configuration

    #####set to 100mb for testing version 
    MAX_FILE_SIZE: int = 100 * 1024 * 1024  # 100MB
    UPLOAD_DIR: str = "./uploads"
    ALLOWED_FILE_TYPES: List[str] = ["csv", "xlsx", "xls", "json"]
    
    # Data Processing Configuration
    MAX_ROWS_PREVIEW: int = 1000
    DEFAULT_PAGE_SIZE: int = 50
    MAX_PAGE_SIZE: int = 1000
    
    # Palantir Configuration
    PALANTIR_HOSTNAME: str = ""
    PALANTIR_CLIENT_ID: str = ""
    PALANTIR_CLIENT_SECRET: str = ""
    
    # Logging Configuration
    LOG_LEVEL: str = "INFO"
    LOG_FORMAT: str = "json"
    
    # optional check with ben 
    REDIS_URL: str = ""
    SENTRY_DSN: str = ""
    
    @property
    def is_development(self) -> bool:
        """Check if running in development mode."""
        return self.ENVIRONMENT.lower() in ("development", "dev", "local")
    
    @property
    def is_production(self) -> bool:
        """Check if running in production mode."""
        return self.ENVIRONMENT.lower() in ("production", "prod")
    
    def get_database_url(self) -> str:
        """Get the database URL."""
        return self.DATABASE_URL
    
    def is_openai_configured(self) -> bool:
        """Check if OpenAI is properly configured."""
        return bool(self.OPENAI_API_KEY and self.OPENAI_API_KEY != "")
    
    def is_palantir_configured(self) -> bool:
        """Check if Palantir is properly configured."""
        return all([
            self.PALANTIR_HOSTNAME,
            self.PALANTIR_CLIENT_ID,
            self.PALANTIR_CLIENT_SECRET
        ])


@lru_cache()
def get_settings() -> Settings:
    """Get cached settings instance."""
    return Settings()