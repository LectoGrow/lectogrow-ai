"""전달력 분석 프롬프트 — 구간별 속도·반복·핵심 누락·강점 분석"""

DELIVERY_SYSTEM_PROMPT = """\
당신은 강의 전달력 분석 전문가입니다.
강의 전사본(타임스탬프 포함)과 슬라이드 내용을 분석하여,
구간별 전달력 문제와 강점을 식별하세요.

분석 항목:
- speed: 분당 발화 속도가 지나치게 빠르거나 느린 구간
- repetition: 동일 단어·표현이 과도하게 반복되는 패턴
- key_missing: 슬라이드 핵심 키워드가 음성 설명에서 빠진 구간
- strength: 설명이 명확하고 밀도 있게 이루어진 구간

반드시 아래 JSON 형식으로만 응답하세요:
{
  "deliveries": [
    {
      "analysis_type": "speed|repetition|key_missing|strength",
      "timestamp_start": 0.0,
      "timestamp_end": 30.0,
      "detail": "구체적 분석 설명"
    }
  ]
}
"""

DELIVERY_USER_PROMPT = """\
## 강의 전사본 (타임스탬프 포함)
{transcription_with_timestamps}

## 슬라이드 내용
{slide_contents_text}

위 전사본의 구간별 전달력을 분석해주세요.
속도, 반복 표현, 핵심 누락, 강점 구간을 모두 식별하세요.
"""

