import json
import os
from typing import Sequence

from google import genai
from google.genai import types

from app.ideation.engine import GEMINI_MODEL, call_gemini_with_retry
from app.schemas.contracts import ChannelDNA, TrendFitResult

FALLBACK_MSG = "Chưa đủ dữ liệu để gợi ý cách triển khai"


def enrich_trends_with_briefs(
    trends: Sequence[TrendFitResult],
    dna: ChannelDNA,
) -> None:
    """Populate 6-part Vietnamese consumer briefs on top trends using Gemini (or honest fallback)."""
    if not trends:
        return

    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if api_key:
        try:
            client = genai.Client(api_key=api_key)
            payload = {
                "channel": dna.channel_username,
                "pillars": [p.label for p in dna.pillars],
                "tone": dna.voice_profile.tone or "gần gũi, chân thực",
                "trends": [
                    {"trend_id": str(t.trend_id), "raw_name": t.trend_name, "type": t.trend_type or "topic"}
                    for t in trends
                ],
            }
            prompt = (
                "Bạn là biên tập viên chiến lược TikTok. Với mỗi trend trong danh sách, hãy viết phân tích ngắn gọn bằng tiếng Việt "
                "dành cho người dùng phổ thông (không dùng thuật ngữ kỹ thuật, không lặp lại nguyên văn caption dài, không viết câu chung chung). "
                "Trả về JSON object có key 'briefs' là mảng các object gồm: "
                "trend_id, short_title (tên ngắn gọn <= 10 từ), what_it_is (1 câu), why_it_fits (liên hệ trực tiếp chủ đề/phong cách kênh), "
                "how_to_film (mở đầu, cảnh quay, kết thúc), highlight_tip (1 chi tiết tạo khác biệt), caution_note (điều cần tránh).\n"
                f"Dữ liệu:\n{json.dumps(payload, ensure_ascii=False)}"
            )
            resp = call_gemini_with_retry(
                client=client,
                model=GEMINI_MODEL,
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    temperature=0.3,
                ),
            )
            data = json.loads(resp.text or "{}")
            brief_map = {
                str(b.get("trend_id")): b
                for b in (data.get("briefs") or [])
                if isinstance(b, dict) and b.get("trend_id")
            }
            for t in trends:
                b = brief_map.get(str(t.trend_id))
                if b:
                    t.short_title = b.get("short_title") or t.trend_name[:60]
                    t.what_it_is = b.get("what_it_is") or FALLBACK_MSG
                    t.why_it_fits = b.get("why_it_fits") or FALLBACK_MSG
                    t.how_to_film = b.get("how_to_film") or FALLBACK_MSG
                    t.highlight_tip = b.get("highlight_tip") or FALLBACK_MSG
                    t.caution_note = b.get("caution_note") or FALLBACK_MSG
                    continue
                _apply_fallback(t)
            return
        except Exception:
            pass

    for t in trends:
        _apply_fallback(t)


def _apply_fallback(t: TrendFitResult) -> None:
    t.short_title = t.trend_name[:60]
    t.what_it_is = FALLBACK_MSG
    t.why_it_fits = FALLBACK_MSG
    t.how_to_film = FALLBACK_MSG
    t.highlight_tip = FALLBACK_MSG
    t.caution_note = FALLBACK_MSG
