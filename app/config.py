from pydantic_settings import BaseSettings
from pydantic import Field


class Settings(BaseSettings):
    """애플리케이션 설정 — 환경변수에서 로드"""

    # Supabase (필수)
    SUPABASE_URL: str = Field(..., description="Supabase 프로젝트 URL")
    SUPABASE_KEY: str = Field(..., description="Supabase service-role 키")

    # OpenAI (필수)
    OPENAI_API_KEY: str = Field(..., description="OpenAI API 키")

    # CORS (선택 — 미설정 시 "*")
    # 프로덕션에서는 SQS 전용이므로 CORS 자체가 불필요하지만, 개발 중 health check 등을 위해 유지
    CORS_ORIGINS: str = Field(default="*", description="허용 오리진 (콤마 구분)")

    # AWS SQS (프로덕션 필수 — 미설정 시 sqs_worker.py가 시작되지 않음)
    AWS_REGION: str | None = Field(default=None, description="AWS 리전")
    AWS_ACCESS_KEY_ID: str | None = Field(default=None, description="AWS 액세스 키")
    AWS_SECRET_ACCESS_KEY: str | None = Field(default=None, description="AWS 시크릿 키")
    SQS_QUEUE_URL: str | None = Field(default=None, description="SQS 큐 URL")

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
