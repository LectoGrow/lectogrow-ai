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

