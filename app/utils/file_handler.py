"""파일 다운로드·변환 유틸리티"""

import os

SUPPORTED_AUDIO_EXTENSIONS = {".mp3", ".mp4"}
SUPPORTED_SLIDE_EXTENSIONS = {".pdf", ".ppt", ".pptx"}


def validate_audio_filename(filename: str) -> None:
    """오디오 파일 확장자 검증"""
    ext = os.path.splitext(filename)[1].lower()
    if ext not in SUPPORTED_AUDIO_EXTENSIONS:
        raise ValueError(f"지원하지 않는 오디오 형식: {ext}")


def validate_slide_filename(filename: str) -> None:
    """슬라이드 파일 확장자 검증"""
    ext = os.path.splitext(filename)[1].lower()
    if ext not in SUPPORTED_SLIDE_EXTENSIONS:
        raise ValueError(f"지원하지 않는 슬라이드 형식: {ext}")

