import pytest
from unittest.mock import patch


class TestSettings:
    """설정 로드 테스트"""

    def test_settings_loads_from_env(self):
        """환경변수에서 설정이 로드되어야 한다"""
        with patch.dict("os.environ", {
            "SUPABASE_URL": "https://test.supabase.co",
            "SUPABASE_KEY": "test-key",
            "OPENAI_API_KEY": "sk-test",
        }):
            from app.config import Settings
            settings = Settings()
            assert settings.SUPABASE_URL == "https://test.supabase.co"
            assert settings.OPENAI_API_KEY == "sk-test"

    def test_settings_missing_required_raises(self):
        """필수 환경변수 누락 시 에러가 발생해야 한다"""
        with patch.dict("os.environ", {}, clear=True):
            from app.config import Settings
            with pytest.raises(Exception):
                Settings(_env_file=None)

    def test_optional_fields_default_to_none(self):
        """선택적 환경변수가 없으면 None이어야 한다"""
        with patch.dict("os.environ", {
            "SUPABASE_URL": "https://test.supabase.co",
            "SUPABASE_KEY": "test-key",
            "OPENAI_API_KEY": "sk-test",
        }, clear=True):
            from app.config import Settings
            settings = Settings(_env_file=None)
            assert settings.SQS_QUEUE_URL is None
            assert settings.AWS_REGION is None

    def test_cors_origins_default_is_wildcard(self):
        """CORS_ORIGINS 미설정 시 기본값이 '*'이어야 한다"""
        with patch.dict("os.environ", {
            "SUPABASE_URL": "https://test.supabase.co",
            "SUPABASE_KEY": "test-key",
            "OPENAI_API_KEY": "sk-test",
        }, clear=True):
            from app.config import Settings
            settings = Settings(_env_file=None)
            assert settings.CORS_ORIGINS == "*"

