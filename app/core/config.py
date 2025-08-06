from pydantic_settings import BaseSettings
from pydantic import ConfigDict
from typing import Optional
import os


class Settings(BaseSettings):
    """Application settings."""
    
    # Database
    database_url: str = "sqlite+aiosqlite:///./scadrial.db"
    database_echo: bool = True
    
    # Authentication
    jwt_secret_key: str = "your-super-secret-jwt-key-change-in-production"
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = 30
    jwt_refresh_token_expire_days: int = 7
    
    # OAuth
    google_client_id: Optional[str] = None
    google_client_secret: Optional[str] = None
    
    # Redis
    redis_url: str = "redis://localhost:6379/0"
    
    # Email
    sendgrid_api_key: Optional[str] = None
    from_email: str = "noreply@scadrial.com"
    
    # Application
    debug: bool = True
    environment: str = "development"
    api_v1_prefix: str = "/api/v1"
    project_name: str = "Scadrial"
    
    # Security
    cors_origins: list[str] = ["http://localhost:3000", "http://localhost:8080"]
    cookie_secure: bool = False  # Set to True in production with HTTPS
    cookie_samesite: str = "lax"
    
    # Rate limiting
    rate_limit_per_minute: int = 60
    auth_rate_limit_per_15min: int = 5
    
    model_config = ConfigDict(env_file=".env", case_sensitive=False)


# Global settings instance
settings = Settings()