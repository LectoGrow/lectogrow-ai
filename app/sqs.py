"""AWS SQS 메시지 처리 모듈

Next.js에서 전송한 SQS 메시지를 수신하여 분석 파이프라인을 실행한다.

메시지 형태 (Next.js camelCase — Private Storage이므로 URL이 아닌 Key 사용):
{
    "lectureId": "uuid-string",
    "userId": "clerk-user-id",
    "audioFileKey": "user-id/lecture-id/audio.mp4",
    "slideFileKey": "user-id/lecture-id/original.pdf"
}
"""
import json
import logging
import boto3
from app.config import get_settings

logger = logging.getLogger(__name__)

_sqs_client = None


def get_sqs_client():
    """boto3 SQS 클라이언트 싱글턴"""
    global _sqs_client
    if _sqs_client is None:
        settings = get_settings()
        _sqs_client = boto3.client(
            "sqs",
            region_name=settings.AWS_REGION,
            aws_access_key_id=settings.AWS_ACCESS_KEY_ID,
            aws_secret_access_key=settings.AWS_SECRET_ACCESS_KEY,
        )
    return _sqs_client


def reset_sqs_client() -> None:
    """테스트용 — 싱글턴 초기화"""
    global _sqs_client
    _sqs_client = None


def parse_sqs_message(message_body: str) -> dict:
    """
    SQS 메시지 본문을 파싱한다.

    Next.js에서 보내는 camelCase 키를 Python snake_case로 변환한다.
    Private Storage이므로 URL이 아닌 Storage Key(버킷 내 경로)를 사용한다.

    Returns:
        {
            "lecture_id": str,
            "user_id": str,
            "audio_file_key": str,   # lecture-audio 버킷 내 경로
            "slide_file_key": str,   # lecture-slides 버킷 내 경로
        }
    """
    body = json.loads(message_body)
    return {
        "lecture_id": body["lectureId"],
        "user_id": body["userId"],
        "audio_file_key": body["audioFileKey"],
        "slide_file_key": body["slideFileKey"],
    }

