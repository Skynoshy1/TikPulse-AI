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
    sample_captions: Sequence[str] | None = None,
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
                "sample_channel_videos": list(sample_captions or [])[:6],
                "trends": [
                    {"trend_id": str(t.trend_id), "raw_name": t.trend_name, "type": t.trend_type or "topic"}
                    for t in trends
                ],
            }
            prompt = (
                "Bạn là biên tập viên chiến lược TikTok. Trước tiên hãy đọc kỹ `sample_channel_videos` và `pillars` để xác định đúng "
                "chủ đề cốt lõi thực sự của kênh và tuýp người xem của kênh đó (ví dụ: vlog team GenZ, review công nghệ, chia sẻ mẹo đời sống, v.v.). "
                "KHÔNG được gán ghép máy móc bối cảnh gốc của trend (như tiệm bánh, quán cà phê) nếu kênh không làm về chủ đề đó; "
                "thay vào đó hãy chuyển thể *cách chơi / cấu trúc* của trend sang đúng chủ đề và tuýp khán giả của kênh.\n"
                "Trả về JSON object có key 'briefs' là mảng các object gồm: "
                "trend_id, short_title (tên ngắn gọn <= 10 từ), what_it_is (1 câu), "
                "why_it_fits (giải thích vì sao hợp với chủ đề riêng & tuýp người xem của kênh), "
                "how_to_film (cách quay cụ thể theo đúng chủ đề của kênh: mở đầu, cảnh quay, kết thúc), "
                "highlight_tip (1 chi tiết tạo khác biệt), caution_note (điều cần tránh).\n"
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


def enrich_pillar_descriptions(
    dna: ChannelDNA,
    sample_captions: Sequence[str] | None = None,
) -> None:
    """Replace generic 'Taxonomy-mapped pillar' with channel-specific Vietnamese explanations via Gemini."""
    if not dna.pillars:
        return
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        return
    try:
        client = genai.Client(api_key=api_key)
        payload = {
            "channel": dna.channel_username,
            "pillars": [p.label for p in dna.pillars],
            "sample_videos": list(sample_captions or [])[:6],
        }
        prompt = (
            "Dựa trên `sample_videos` thật của kênh, hãy giải thích ngắn gọn (1 câu tiếng Việt, không dùng từ 'Taxonomy') "
            "vì sao kênh này được xếp vào từng chủ đề trong `pillars` (kênh thực sự đang làm nội dung gì trong mảng đó).\n"
            "Trả về JSON: {\"descriptions\": {\"<pillar_label>\": \"<1 câu giải thích>\"}}.\n"
            f"Dữ liệu:\n{json.dumps(payload, ensure_ascii=False)}"
        )
        resp = call_gemini_with_retry(
            client=client,
            model=GEMINI_MODEL,
            contents=prompt,
            config=types.GenerateContentConfig(response_mime_type="application/json", temperature=0.3),
        )
        descs = json.loads(resp.text or "{}").get("descriptions") or {}
        for p in dna.pillars:
            if p.label in descs and str(descs[p.label]).strip():
                p.description = str(descs[p.label]).strip()
    except Exception:
        pass


def filter_ready_trends(trends: Sequence[TrendFitResult]) -> list[TrendFitResult]:
    """Keep only trends that have real Vietnamese explanations (never show empty/fallback cards)."""
    ready: list[TrendFitResult] = []
    for t in trends:
        if (
            t.what_it_is
            and t.what_it_is != FALLBACK_MSG
            and t.why_it_fits
            and t.why_it_fits != FALLBACK_MSG
            and t.how_to_film
            and t.how_to_film != FALLBACK_MSG
        ):
            ready.append(t)
    return ready
