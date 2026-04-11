import pytest
from unittest.mock import patch, MagicMock


class TestReportAPI:
    """분석 리포트 조회 API 통합 테스트"""

    def test_get_report_returns_all_analysis_sections(self, client):
        """리포트 조회 시 커버리지·전달력·제안 모든 섹션을 반환해야 한다"""
        with patch("app.routers.reports.get_supabase") as mock_db:
            mock_instance = mock_db.return_value

            # 각 테이블 조회를 순서대로 반환
            mock_instance.table.return_value.select.return_value.eq.return_value.execute.side_effect = [
                MagicMock(data=[{"id": "lec-001", "status": "completed"}]),   # lectures
                MagicMock(data=[{"slide_number": 1, "level": "sufficient"}]), # coverage
                MagicMock(data=[{"analysis_type": "speed"}]),                  # delivery
                MagicMock(data=[{"slide_number": 1, "suggestion_type": "content"}]),  # suggestions
            ]

            response = client.get("/api/v1/lectures/lec-001/report")

            assert response.status_code == 200
            body = response.json()
            assert "coverage_results" in body
            assert "delivery_results" in body
            assert "suggestion_results" in body

    def test_get_report_before_completion_returns_400(self, client):
        """분석 완료 전 리포트 조회 시 400을 반환해야 한다"""
        with patch("app.routers.reports.get_supabase") as mock_db:
            mock_db.return_value.table.return_value.select.return_value.eq.return_value.execute.return_value = (
                MagicMock(data=[{"id": "lec-001", "status": "processing"}])
            )

            response = client.get("/api/v1/lectures/lec-001/report")
            assert response.status_code == 400

    def test_get_report_nonexistent_lecture_returns_404(self, client):
        """존재하지 않는 강의 리포트 조회 시 404를 반환해야 한다"""
        with patch("app.routers.reports.get_supabase") as mock_db:
            mock_db.return_value.table.return_value.select.return_value.eq.return_value.execute.return_value = (
                MagicMock(data=[])
            )

            response = client.get("/api/v1/lectures/nonexistent/report")
            assert response.status_code == 404

