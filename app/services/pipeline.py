import io
import logging
from typing import Any, Optional

from app.models.analysis import PipelineResult

logger = logging.getLogger(__name__)


class AnalysisPipeline:
    """
    전체 분석 파이프라인 오케스트레이터.
    전사 → 슬라이드 인식 → 커버리지 → 전달력 → 보강 제안 순서로 실행한다.
    """

    def __init__(
        self,
        transcription_service,
        slide_processor,
        coverage_analyzer,
        delivery_analyzer,
        suggestion_generator,
        db_client=None,
    ):
        self._transcription = transcription_service
        self._slide = slide_processor
        self._coverage = coverage_analyzer
        self._delivery = delivery_analyzer
        self._suggestion = suggestion_generator
        self._db = db_client

    async def run(
        self,
        audio_bytes: bytes,
        audio_file_name: str,
        slide_bytes: bytes,
        slide_file_name: str,
        lecture_id: str | None = None,
        user_id: str | None = None,
    ) -> PipelineResult:
        """
        전체 분석 파이프라인을 실행한다.

        Args:
            audio_bytes: 오디오 파일 바이트
            audio_file_name: 오디오 파일명
            slide_bytes: 슬라이드 파일 바이트
            slide_file_name: 슬라이드 파일명
            lecture_id: (선택) 강의 ID — DB 상태 업데이트 시 사용
            user_id: (선택) 사용자 ID — slide-images Storage 경로에 사용

        Returns:
            PipelineResult: 전체 분석 결과
        """
        try:
            # DB 상태 업데이트: processing
            if lecture_id and self._db:
                self._update_status(lecture_id, "processing")

            # Step 1: 음성 전사
            logger.info("파이프라인 시작: 음성 전사")
            transcription = await self._transcription.transcribe(
                audio_bytes=audio_bytes,
                file_name=audio_file_name,
            )

            # Step 2: 슬라이드 처리 (이미지도 함께 보관)
            logger.info("슬라이드 처리 시작")
            slide_contents, slide_images = await self._slide.process_with_images(
                file_bytes=slide_bytes,
                file_name=slide_file_name,
            )

            # 슬라이드 내용을 dict 리스트로 변환
            slide_dicts = [
                {"slide_number": s.slide_number, "content": s.content}
                for s in slide_contents
            ]

            # 전사 결과를 dict로 변환
            transcription_dict = {
                "text": transcription.text,
                "segments": [
                    {"start": seg.start, "end": seg.end, "text": seg.text}
                    for seg in transcription.segments
                ],
            }

            # Step 3: 교차 분석 (커버리지)
            logger.info("교차 분석 시작")
            coverage_results = await self._coverage.analyze(
                transcription=transcription_dict,
                slide_contents=slide_dicts,
            )

            # Step 4: 전달력 분석
            logger.info("전달력 분석 시작")
            delivery_results = await self._delivery.analyze(
                transcription=transcription_dict,
                slide_contents=slide_dicts,
            )

            # Step 5: 보강 제안
            logger.info("보강 제안 생성 시작")
            suggestion_results = await self._suggestion.generate(
                coverage_results=coverage_results,
                delivery_results=delivery_results,
                slide_contents=slide_dicts,
            )

            # 결과 조립
            result = PipelineResult(
                transcription=transcription,
                slide_contents=slide_contents,
                slide_images=slide_images,
                coverage_results=coverage_results,
                delivery_results=delivery_results,
                suggestion_results=suggestion_results,
            )

            # DB에 결과 저장 + 상태 업데이트: completed
            if lecture_id and self._db:
                self._save_results(lecture_id, result, user_id=user_id)
                self._update_status(lecture_id, "completed")

            logger.info("파이프라인 완료")
            return result

        except Exception as e:
            # 에러 시 상태 업데이트: failed
            if lecture_id and self._db:
                self._update_status(lecture_id, "failed")
            logger.error(f"파이프라인 실패: {e}")
            raise

    def _update_status(self, lecture_id: str, status: str) -> None:
        """강의 상태를 DB에 업데이트한다."""
        self._db.table("lectures").update(
            {"status": status}
        ).eq("id", lecture_id).execute()

    def _save_results(self, lecture_id: str, result: PipelineResult, user_id: str | None = None) -> None:
        """분석 결과를 DB에 저장한다. (스키마: .agent/db/plan.md 기준)"""
        # 전사 결과 저장
        if result.transcription:
            self._db.table("transcriptions").insert({
                "lecture_id": lecture_id,
                "content": result.transcription.text,
                "timestamps": [
                    {"start": s.start, "end": s.end, "text": s.text}
                    for s in result.transcription.segments
                ] if hasattr(result.transcription, 'segments') else [],
            }).execute()

        # 슬라이드 인식 결과 저장 + 이미지 업로드 (slide_analyses 테이블)
        for idx, sc in enumerate(result.slide_contents or []):
            slide_number = sc.slide_number if hasattr(sc, 'slide_number') else 0
            content = sc.content if hasattr(sc, 'content') else ""

            # Storage key: {user_id}/{lecture_id}/slide_001.png
            image_key = f"{user_id}/{lecture_id}/slide_{slide_number:03d}.png"

            # slide-images 버킷에 실제 PNG 업로드
            if result.slide_images and idx < len(result.slide_images):
                buf = io.BytesIO()
                result.slide_images[idx].save(buf, format="PNG")
                try:
                    self._db.storage.from_("slide-images").upload(image_key, buf.getvalue())
                except Exception as e:
                    logger.warning(f"슬라이드 이미지 업로드 실패: {e}")

            self._db.table("slide_analyses").insert({
                "lecture_id": lecture_id,
                "slide_number": slide_number,
                "image_url": image_key,
                "recognized_content": content,
            }).execute()

        # 커버리지 결과 저장 (detail: JSONB)
        for cr in (result.coverage_results or []):
            detail_text = cr.detail if hasattr(cr, 'detail') else ""
            self._db.table("coverage_results").insert({
                "lecture_id": lecture_id,
                "slide_number": cr.slide_number,
                "coverage_level": cr.level.value if hasattr(cr, 'level') else str(cr.level),
                "detail": {"text": detail_text},
            }).execute()

        # 전달력 결과 저장 (detail: JSONB, timestamp: INTEGER)
        for dr in (result.delivery_results or []):
            detail_text = dr.detail if hasattr(dr, 'detail') else ""
            self._db.table("delivery_results").insert({
                "lecture_id": lecture_id,
                "analysis_type": dr.analysis_type.value if hasattr(dr, 'analysis_type') else str(dr.analysis_type),
                "timestamp_start": int(dr.timestamp_start) if hasattr(dr, 'timestamp_start') else 0,
                "timestamp_end": int(dr.timestamp_end) if hasattr(dr, 'timestamp_end') else 0,
                "detail": {"text": detail_text},
            }).execute()

        # 보강 제안 저장
        for sr in (result.suggestion_results or []):
            self._db.table("improvement_suggestions").insert({
                "lecture_id": lecture_id,
                "slide_number": sr.slide_number if hasattr(sr, 'slide_number') else 0,
                "suggestion_type": sr.suggestion_type.value if hasattr(sr, 'suggestion_type') else str(sr.suggestion_type),
                "content": sr.content if hasattr(sr, 'content') else "",
            }).execute()
