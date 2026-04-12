import pytest
from fastapi.testclient import TestClient
from unittest.mock import MagicMock, AsyncMock

from main import app


@pytest.fixture
def client():
    """FastAPI 테스트 클라이언트"""
    return TestClient(app)


@pytest.fixture
def mock_supabase():
    """Supabase 클라이언트 목 객체"""
    mock = MagicMock()
    mock.table.return_value.insert.return_value.execute.return_value = MagicMock(data=[{"id": "test-id"}])
    mock.table.return_value.select.return_value.eq.return_value.execute.return_value = MagicMock(data=[])
    mock.table.return_value.update.return_value.eq.return_value.execute.return_value = MagicMock(data=[{"id": "test-id"}])
    mock.storage.from_.return_value.download.return_value = b"fake-file-bytes"
    mock.storage.from_.return_value.upload.return_value = MagicMock()
    return mock


@pytest.fixture
def mock_openai():
    """OpenAI 클라이언트 목 객체"""
    return MagicMock()


@pytest.fixture
def sample_transcription():
    """테스트용 전사 결과"""
    return {
        "text": "안녕하세요. 오늘은 파이썬 기초에 대해 알아보겠습니다...",
        "segments": [
            {"start": 0.0, "end": 5.2, "text": "안녕하세요. 오늘은 파이썬 기초에 대해 알아보겠습니다."},
            {"start": 5.5, "end": 12.0, "text": "먼저 변수에 대해 알아보겠습니다. 변수는 값을 저장하는 공간입니다."},
        ]
    }


@pytest.fixture
def sample_slide_contents():
    """테스트용 슬라이드 인식 결과"""
    return [
        {"slide_number": 1, "content": "파이썬 기초\n- 변수와 타입\n- 조건문\n- 반복문"},
        {"slide_number": 2, "content": "변수란?\n변수는 데이터를 저장하는 이름이 붙은 공간입니다.\nx = 10\nname = 'Python'"},
        {"slide_number": 3, "content": "조건문\nif x > 0:\n    print('양수')\nelse:\n    print('음수 또는 0')"},
    ]

