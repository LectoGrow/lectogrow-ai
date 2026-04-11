from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.routers import lectures, reports

app = FastAPI(
    title="LectoGrow AI Server",
    description="AI 기반 강사 성장 플랫폼 — 강의 분석 파이프라인 API",
    version="0.1.0",
)

# TODO: [INFRA] CORS — Next.js 프론트 도메인만 허용으로 변경
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 라우터 등록
app.include_router(lectures.router)
app.include_router(reports.router)


@app.get("/")
async def root():
    return {"message": "LectoGrow AI Server", "version": "0.1.0"}


@app.get("/health")
async def health():
    return {"status": "ok"}
