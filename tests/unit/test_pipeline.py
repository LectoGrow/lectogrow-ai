import pytest
from unittest.mock import MagicMock, AsyncMock, patch


class TestAnalysisPipeline:
    """전체 분석 파이프라인 테스트"""

    @pytest.mark.asyncio
    async def test_pipeline_executes_all_steps_in_order(self):
        """파이프라인이 전사→슬라이드→커버리지→전달력→제안 순서로 실행되어야 한다"""
        from app.services.pipeline import AnalysisPipeline

        call_order = []

        mock_transcription_svc = MagicMock()
        mock_transcription_svc.transcribe = AsyncMock(side_effect=lambda **kw: (
            call_order.append("transcribe") or MagicMock(text="전사 결과", segments=[])
        ))

        mock_slide_svc = MagicMock()
        mock_slide_svc.process_with_images = AsyncMock(side_effect=lambda **kw: (
            call_order.append("slide") or ([MagicMock(slide_number=1, content="내용")], [MagicMock()])
        ))

        mock_coverage_svc = MagicMock()
        mock_coverage_svc.analyze = AsyncMock(side_effect=lambda **kw: (
            call_order.append("coverage") or [MagicMock()]
        ))

        mock_delivery_svc = MagicMock()
        mock_delivery_svc.analyze = AsyncMock(side_effect=lambda **kw: (
            call_order.append("delivery") or [MagicMock()]
        ))

        mock_suggestion_svc = MagicMock()
        mock_suggestion_svc.generate = AsyncMock(side_effect=lambda **kw: (
            call_order.append("suggestion") or [MagicMock()]
        ))

        pipeline = AnalysisPipeline(
            transcription_service=mock_transcription_svc,
            slide_processor=mock_slide_svc,
            coverage_analyzer=mock_coverage_svc,
            delivery_analyzer=mock_delivery_svc,
            suggestion_generator=mock_suggestion_svc,
        )

        result = await pipeline.run(
            audio_bytes=b"audio",
            audio_file_name="test.mp3",
            slide_bytes=b"slide",
            slide_file_name="test.pdf",
        )

        assert call_order == ["transcribe", "slide", "coverage", "delivery", "suggestion"]

    @pytest.mark.asyncio
    async def test_pipeline_returns_complete_result(self):
        """파이프라인 결과에 모든 분석 항목이 포함되어야 한다"""
        from app.services.pipeline import AnalysisPipeline

        mock_transcription_svc = MagicMock()
        mock_transcription_svc.transcribe = AsyncMock(
            return_value=MagicMock(text="전사", segments=[])
        )

        mock_slide_svc = MagicMock()
        mock_slide_svc.process_with_images = AsyncMock(
            return_value=([MagicMock(slide_number=1, content="내용")], [MagicMock()])
        )

        mock_coverage_svc = MagicMock()
        mock_coverage_svc.analyze = AsyncMock(return_value=[MagicMock()])

        mock_delivery_svc = MagicMock()
        mock_delivery_svc.analyze = AsyncMock(return_value=[MagicMock()])

        mock_suggestion_svc = MagicMock()
        mock_suggestion_svc.generate = AsyncMock(return_value=[MagicMock()])

        pipeline = AnalysisPipeline(
            transcription_service=mock_transcription_svc,
            slide_processor=mock_slide_svc,
            coverage_analyzer=mock_coverage_svc,
            delivery_analyzer=mock_delivery_svc,
            suggestion_generator=mock_suggestion_svc,
        )

        result = await pipeline.run(
            audio_bytes=b"audio",
            audio_file_name="test.mp3",
            slide_bytes=b"slide",
            slide_file_name="test.pdf",
        )

        assert result.transcription is not None
        assert result.slide_contents is not None
        assert result.coverage_results is not None
        assert result.delivery_results is not None
        assert result.suggestion_results is not None

    @pytest.mark.asyncio
    async def test_pipeline_updates_lecture_status(self, mock_supabase):
        """파이프라인 실행 전후로 강의 상태가 업데이트되어야 한다"""
        from app.services.pipeline import AnalysisPipeline

        mock_transcription_svc = MagicMock()
        mock_transcription_svc.transcribe = AsyncMock(
            return_value=MagicMock(text="전사", segments=[])
        )

        mock_slide_svc = MagicMock()
        mock_slide_svc.process_with_images = AsyncMock(return_value=([], []))

        mock_coverage_svc = MagicMock()
        mock_coverage_svc.analyze = AsyncMock(return_value=[])

        mock_delivery_svc = MagicMock()
        mock_delivery_svc.analyze = AsyncMock(return_value=[])

        mock_suggestion_svc = MagicMock()
        mock_suggestion_svc.generate = AsyncMock(return_value=[])

        pipeline = AnalysisPipeline(
            transcription_service=mock_transcription_svc,
            slide_processor=mock_slide_svc,
            coverage_analyzer=mock_coverage_svc,
            delivery_analyzer=mock_delivery_svc,
            suggestion_generator=mock_suggestion_svc,
            db_client=mock_supabase,
        )

        await pipeline.run(
            audio_bytes=b"audio",
            audio_file_name="test.mp3",
            slide_bytes=b"slide",
            slide_file_name="test.pdf",
            lecture_id="lecture-123",
        )

        # DB에 상태 업데이트 호출이 있어야 한다
        mock_supabase.table.assert_called()

    @pytest.mark.asyncio
    async def test_pipeline_handles_transcription_failure(self):
        """전사 실패 시 파이프라인이 적절히 에러를 전파해야 한다"""
        from app.services.pipeline import AnalysisPipeline

        mock_transcription_svc = MagicMock()
        mock_transcription_svc.transcribe = AsyncMock(side_effect=Exception("전사 실패"))

        pipeline = AnalysisPipeline(
            transcription_service=mock_transcription_svc,
            slide_processor=MagicMock(),
            coverage_analyzer=MagicMock(),
            delivery_analyzer=MagicMock(),
            suggestion_generator=MagicMock(),
        )

        with pytest.raises(Exception, match="전사 실패"):
            await pipeline.run(
                audio_bytes=b"audio",
                audio_file_name="test.mp3",
                slide_bytes=b"slide",
                slide_file_name="test.pdf",
            )
