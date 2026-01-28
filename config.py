"""
Configuration settings for DeepBriefParser using Pydantic Settings.
Loads environment variables from .env file.
"""

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""
    
    # FinanceMarker Credentials
    financemarker_login: str = Field(
        ...,
        description="Login/email for FinanceMarker authentication"
    )
    financemarker_password: str = Field(
        ...,
        description="Password for FinanceMarker authentication"
    )
    financemarker_url: str = Field(
        default="https://financemarker.ru",
        description="Base URL for FinanceMarker website"
    )
    
    # Scheduler Settings
    parser_schedule_start: int = Field(
        default=12,
        ge=0,
        le=23,
        description="Start hour for daily parsing (0-23)"
    )
    parser_schedule_end: int = Field(
        default=14,
        ge=0,
        le=23,
        description="End hour for daily parsing (0-23)"
    )
    
    # FastAPI Settings
    api_host: str = Field(
        default="0.0.0.0",
        description="Host to bind FastAPI server"
    )
    api_port: int = Field(
        default=8000,
        ge=1,
        le=65535,
        description="Port to bind FastAPI server"
    )
    
    # Logging Settings
    log_level: str = Field(
        default="INFO",
        description="Logging level (DEBUG, INFO, WARNING, ERROR, CRITICAL)"
    )
    
    # Database Settings
    db_file_path: str = Field(
        default="db.json",
        description="Path to JSON database file for storing tokens"
    )
    
    # Playwright Settings
    playwright_headless: bool = Field(
        default=True,
        description="Run Playwright browser in headless mode"
    )
    playwright_timeout: int = Field(
        default=30000,
        ge=1000,
        description="Default timeout for Playwright operations in milliseconds"
    )
    
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore"
    )


# Global settings instance
settings = Settings()
