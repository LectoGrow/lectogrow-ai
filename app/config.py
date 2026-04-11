from pydantic_settings import BaseSettings
from pydantic import Field


class Settings(BaseSettings):
    """애플리케이션 설정 — 환경변수에서 로드"""

    # Supabase
    SUPABASE_URL: str = Field(..., description="Supabase 프로젝트 URL")
    SUPABASE_KEY: str = Field(..., description="Supabase service-role 키")

    # OpenAI
    OPENAI_API_KEY: str = Field(..., description="OpenAI API 키")

    # App
    APP_ENV: str = Field(default="development", description="실행 환경")
    LOG_LEVEL: str = Field(default="INFO", description="로그 레벨")

    model_config = {
        "env_file": ".env",
        "env_file_encoding": "utf-8",
        "extra": "ignore",
    }


def get_settings() -> Settings:
    """Settings 싱글턴 반환"""
    return Settings()

