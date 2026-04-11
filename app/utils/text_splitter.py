"""LangChain TextSplitter 래퍼 — 긴 전사본 청크 분할"""

from langchain_text_splitters import RecursiveCharacterTextSplitter

# 약 5분 분량 기준 (~1500 토큰 ≈ 3000자 한국어)
DEFAULT_CHUNK_SIZE = 3000
DEFAULT_CHUNK_OVERLAP = 300


def split_transcription(text: str, chunk_size: int = DEFAULT_CHUNK_SIZE,
                        chunk_overlap: int = DEFAULT_CHUNK_OVERLAP) -> list[str]:
    """전사본 텍스트를 청크로 분할한다."""
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        separators=["\n\n", "\n", ". ", " ", ""],
    )
    return splitter.split_text(text)

