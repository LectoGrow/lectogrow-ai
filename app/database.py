from supabase import create_client, Client
from app.config import get_settings

_supabase_client: Client | None = None


def get_supabase() -> Client:
    """Supabase 클라이언트 싱글턴 반환"""
    global _supabase_client
    if _supabase_client is None:
        settings = get_settings()
        _supabase_client = create_client(settings.SUPABASE_URL, settings.SUPABASE_KEY)
    return _supabase_client


def reset_supabase() -> None:
    """테스트용 — 싱글턴 초기화"""
    global _supabase_client
    _supabase_client = None

