"""
SQS 워커 통합 테스트 — 기존 HTTP API 테스트를 대체

기존 HTTP API 엔드포인트(upload, analyze, get, list)가 제거되었으므로,
SQS 메시지 파싱 + 파이프라인 실행 흐름을 테스트한다.
"""
import pytest
from unittest.mock import patch, MagicMock


class TestSQSMessageParsing:
    """SQS 메시지 파싱 테스트"""

    def test_parse_sqs_message_converts_camel_to_snake(self):
        """SQS 메시지의 camelCase 키가 snake_case로 변환되어야 한다"""
        import json
        from app.sqs import parse_sqs_message

        message = json.dumps({
            "lectureId": "lec-001",
            "userId": "user-001",
            "audioFileKey": "user-001/lec-001/audio.mp4",
            "slideFileKey": "user-001/lec-001/original.pdf",
        })

        parsed = parse_sqs_message(message)

        assert parsed["lecture_id"] == "lec-001"
        assert parsed["user_id"] == "user-001"
        assert parsed["audio_file_key"] == "user-001/lec-001/audio.mp4"
        assert parsed["slide_file_key"] == "user-001/lec-001/original.pdf"

    def test_parse_sqs_message_raises_on_missing_fields(self):
        """필수 필드가 없으면 KeyError가 발생해야 한다"""
        import json
        from app.sqs import parse_sqs_message

        with pytest.raises(KeyError):
            parse_sqs_message(json.dumps({"lectureId": "lec-001"}))


class TestHealthEndpoint:
    """Health check 엔드포인트 테스트"""

    def test_health_returns_ok(self, client):
        """health 엔드포인트가 ok를 반환해야 한다"""
        response = client.get("/health")
        assert response.status_code == 200
        assert response.json()["status"] == "ok"

    def test_root_returns_server_info(self, client):
        """루트 엔드포인트가 서버 정보를 반환해야 한다"""
        response = client.get("/")
        assert response.status_code == 200
        assert "LectoGrow" in response.json()["message"]
