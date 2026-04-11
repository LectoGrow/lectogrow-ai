import pytest
from unittest.mock import patch, MagicMock


class TestLectureUploadAPI:
    """강의 업로드 API 통합 테스트"""

    def test_upload_returns_lecture_id(self, client):
        """업로드 성공 시 lecture_id를 반환해야 한다"""
        with patch("app.routers.lectures.get_supabase") as mock_db:
            mock_db.return_value.storage.from_.return_value.upload.return_value = MagicMock()
            mock_db.return_value.table.return_value.insert.return_value.execute.return_value = (
                MagicMock(data=[{"id": "lec-001"}])
            )

            response = client.post(
                "/api/v1/lectures/upload",
                data={"title": "테스트 강의", "user_id": "user-1"},
                files={
                    "audio_file": ("test.mp3", b"fake-audio", "audio/mpeg"),
                    "slide_file": ("test.pdf", b"fake-pdf", "application/pdf"),
                },
            )

            assert response.status_code == 201
            assert "lecture_id" in response.json()

    def test_upload_without_audio_fails(self, client):
        """오디오 파일 없이 업로드하면 422 에러를 반환해야 한다"""
        response = client.post(
            "/api/v1/lectures/upload",
            data={"title": "테스트 강의", "user_id": "user-1"},
            files={
                "slide_file": ("test.pdf", b"fake-pdf", "application/pdf"),
            },
        )
        assert response.status_code == 422

    def test_upload_without_slide_fails(self, client):
        """슬라이드 파일 없이 업로드하면 422 에러를 반환해야 한다"""
        response = client.post(
            "/api/v1/lectures/upload",
            data={"title": "테스트 강의", "user_id": "user-1"},
            files={
                "audio_file": ("test.mp3", b"fake-audio", "audio/mpeg"),
            },
        )
        assert response.status_code == 422


class TestLectureAnalyzeAPI:
    """강의 분석 트리거 API 통합 테스트"""

    def test_analyze_returns_processing_status(self, client):
        """분석 트리거 시 processing 상태를 즉시 반환해야 한다"""
        with patch("app.routers.lectures.get_supabase") as mock_db:
            mock_instance = mock_db.return_value

            # select → 강의 조회
            mock_instance.table.return_value.select.return_value.eq.return_value.execute.return_value = (
                MagicMock(data=[{
                    "id": "lec-001",
                    "status": "uploaded",
                    "audio_file_url": "lectures/lec-001/audio/test.mp3",
                    "slide_file_url": "lectures/lec-001/slides/test.pdf",
                }])
            )
            # update → 상태 변경
            mock_instance.table.return_value.update.return_value.eq.return_value.execute.return_value = (
                MagicMock(data=[{"id": "lec-001", "status": "processing"}])
            )
            # storage download
            mock_instance.storage.from_.return_value.download.return_value = b"fake-bytes"

            with patch("app.routers.lectures.run_pipeline_background"):
                response = client.post("/api/v1/lectures/lec-001/analyze")

                assert response.status_code == 202
                assert response.json()["status"] == "processing"

    def test_analyze_already_processing_returns_conflict(self, client):
        """이미 분석 중인 강의에 대해 409 Conflict를 반환해야 한다"""
        with patch("app.routers.lectures.get_supabase") as mock_db:
            mock_db.return_value.table.return_value.select.return_value.eq.return_value.execute.return_value = (
                MagicMock(data=[{"id": "lec-001", "status": "processing"}])
            )

            response = client.post("/api/v1/lectures/lec-001/analyze")
            assert response.status_code == 409


class TestLectureStatusAPI:
    """강의 상태 조회 API 통합 테스트"""

    def test_get_lecture_status(self, client):
        """강의 상태를 정상적으로 조회할 수 있어야 한다"""
        with patch("app.routers.lectures.get_supabase") as mock_db:
            mock_db.return_value.table.return_value.select.return_value.eq.return_value.execute.return_value = (
                MagicMock(data=[{"id": "lec-001", "status": "completed", "title": "테스트"}])
            )

            response = client.get("/api/v1/lectures/lec-001")
            assert response.status_code == 200
            assert response.json()["status"] == "completed"

    def test_get_nonexistent_lecture_returns_404(self, client):
        """존재하지 않는 강의 조회 시 404를 반환해야 한다"""
        with patch("app.routers.lectures.get_supabase") as mock_db:
            mock_db.return_value.table.return_value.select.return_value.eq.return_value.execute.return_value = (
                MagicMock(data=[])
            )

            response = client.get("/api/v1/lectures/nonexistent")
            assert response.status_code == 404

