import pytest
import json
from unittest.mock import patch, MagicMock


class TestSQSModule:
    """SQS 모듈 테스트"""

    def test_parse_sqs_message_full_message(self):
        """전체 SQS 메시지를 올바르게 파싱해야 한다"""
        from app.sqs import parse_sqs_message

        message = json.dumps({
            "lectureId": "lec-123",
            "userId": "user-456",
            "audioFileKey": "user-456/lec-123/audio.mp4",
            "slideFileKey": "user-456/lec-123/original.pdf",
        })

        result = parse_sqs_message(message)

        assert result == {
            "lecture_id": "lec-123",
            "user_id": "user-456",
            "audio_file_key": "user-456/lec-123/audio.mp4",
            "slide_file_key": "user-456/lec-123/original.pdf",
        }

    def test_parse_sqs_message_invalid_json_raises(self):
        """잘못된 JSON은 예외가 발생해야 한다"""
        from app.sqs import parse_sqs_message

        with pytest.raises(json.JSONDecodeError):
            parse_sqs_message("not-a-json")

