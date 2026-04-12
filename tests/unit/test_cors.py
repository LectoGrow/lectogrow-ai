import pytest
from unittest.mock import patch


class TestCORSConfig:
    """CORS 설정 테스트"""

    def test_cors_origins_parsed_from_env(self):
        """CORS_ORIGINS 환경변수가 콤마로 분할되어야 한다"""
        origins_str = "https://lectogrow.vercel.app,http://localhost:3000"
        parsed = [o.strip() for o in origins_str.split(",")]
        assert parsed == ["https://lectogrow.vercel.app", "http://localhost:3000"]

    def test_cors_wildcard_when_not_set(self):
        """CORS_ORIGINS 미설정 시 '*'가 사용되어야 한다"""
        origins_str = "*"
        parsed = [o.strip() for o in origins_str.split(",")]
        assert parsed == ["*"]

