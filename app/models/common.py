from pydantic import BaseModel, Field
from typing import Any


class APIResponse(BaseModel):
    """공통 API 응답 래퍼"""
    success: bool = True
    message: str = "OK"
    data: Any = None


class ErrorResponse(BaseModel):
    """에러 응답"""
    success: bool = False
    message: str
    detail: str | None = None

