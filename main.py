from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings

app = FastAPI(
    title="LectoGrow AI Server",
    description="AI 기반 강사 성장 플랫폼 — SQS 워커 기반 강의 분석 파이프라인",
    version="0.2.0",
)

# CORS — CORS_ORIGINS 환경변수에서 허용 도메인 로드
# 프로덕션에서는 SQS 전용이므로 CORS 실질적 의미 없음, 개발 중 health check용
settings = get_settings()
_cors_origins = [o.strip() for o in settings.CORS_ORIGINS.split(",")]

app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# HTTP 엔드포인트는 health check만 유지
# 모든 분석 요청은 SQS 워커(sqs_worker.py)를 통해 처리


@app.get("/")
async def root():
    return {"message": "LectoGrow AI Server", "version": "0.2.0"}


@app.get("/health")
async def health():
    return {"status": "ok"}
