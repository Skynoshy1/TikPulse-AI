import json
import os
from typing import Sequence

from google import genai
from google.genai import types

from app.ideation.engine import GEMINI_MODEL, call_gemini_with_retry
from app.schemas.contracts import (
    ChannelDiagnosisOut,
    ChannelDNA,
    DiagnosisSolutionOut,
    ReferenceVideoOut,
    TrendFitResult,
)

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


def generate_channel_diagnosis(
    dna: ChannelDNA,
    sample_captions: Sequence[str] | None,
    total_views: int,
    total_likes: int,
    avg_engagement_pct: float | None,
    reference_videos: Sequence[ReferenceVideoOut] | None = None,
) -> ChannelDiagnosisOut | None:
    """Generate channel-specific Overview, Problems, and Evidence-backed Solutions via Gemini."""
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        return None
    try:
        client = genai.Client(api_key=api_key)
        refs_payload = []
        peer_engs = []
        peer_views = []
        for r in (reference_videos or [])[:6]:
            v_cnt = r.views or 0
            l_cnt = r.likes or 0
            c_cnt = r.comments or 0
            s_cnt = r.shares or 0
            eng_pct = round(((l_cnt + c_cnt + s_cnt) / v_cnt) * 100, 2) if v_cnt > 0 else None
            if eng_pct is not None:
                peer_engs.append(eng_pct)
            if v_cnt > 0:
                peer_views.append(v_cnt)
            refs_payload.append({
                "channel": r.channel_username,
                "caption": r.caption,
                "views": r.views,
                "likes": r.likes,
                "engagement_pct": eng_pct,
            })
        peer_avg_eng = round(sum(peer_engs) / len(peer_engs), 2) if peer_engs else None
        peer_avg_views = int(sum(peer_views) / len(peer_views)) if peer_views else None
        payload = {
            "channel": dna.channel_username,
            "total_views": total_views,
            "total_likes": total_likes,
            "avg_engagement_pct": avg_engagement_pct,
            "market_peer_avg_engagement_pct": peer_avg_eng,
            "market_peer_avg_views": peer_avg_views,
            "sample_videos": list(sample_captions or [])[:8],
            "reference_videos": refs_payload,
        }
        prompt = (
            "Bạn là chuyên gia phân tích kênh TikTok. Dựa trên `sample_videos` thật của kênh, số liệu tương tác và `reference_videos`, "
            "hãy phân tích độc lập cho kênh này (TUYỆT ĐỐI KHÔNG dùng cụm từ cứng như 'Daily Vlog', 'Taxonomy', 'MVP'):\n"
            "1. main_topic: 1 cụm từ ngắn gọn mô tả đúng chủ đề chính kênh đang làm (ví dụ: 'giới thiệu dịch vụ kho tự quản').\n"
            "2. target_audience: tệp người xem chủ yếu của kênh.\n"
            "3. performance_assessment: so sánh TRỰC TIẾP `avg_engagement_pct` và lượt xem của kênh với mặt bằng thực tế của các kênh cùng mảng/tham khảo "
            "(`market_peer_avg_engagement_pct` và `market_peer_avg_views`). Nếu thấp hơn mặt bằng này thì nói thẳng là đang thấp hơn và nêu rõ chênh lệch, tuyệt đối không tự bịa mốc cứng.\n"
            "4. problems: mảng 2 vấn đề cụ thể kênh đang gặp phải (hoặc 2 điểm cần cải thiện nếu tương tác đã ổn).\n"
            "5. solutions: mảng 2 object giải pháp tương ứng 1-1 với `problems`, mỗi object gồm: "
            "problem_title, suggestion (gợi ý cụ thể nên tham khảo tuýp nội dung/kênh nào trong `reference_videos`), "
            "why_it_helps (vì sao giúp giải quyết vấn đề), evidence_text (bằng chứng số lượt xem/thích thật từ `reference_videos`).\n"
            "Trả về JSON object với đúng các key: main_topic, target_audience, performance_assessment, problems, solutions.\n"
            f"Dữ liệu:\n{json.dumps(payload, ensure_ascii=False)}"
        )
        resp = call_gemini_with_retry(
            client=client,
            model=GEMINI_MODEL,
            contents=prompt,
            config=types.GenerateContentConfig(response_mime_type="application/json", temperature=0.3),
        )
        data = json.loads(resp.text or "{}")
        sols = [
            DiagnosisSolutionOut(
                problem_title=str(s.get("problem_title") or ""),
                suggestion=str(s.get("suggestion") or ""),
                why_it_helps=str(s.get("why_it_helps") or ""),
                evidence_text=str(s.get("evidence_text") or ""),
            )
            for s in (data.get("solutions") or [])
            if isinstance(s, dict)
        ]
        return ChannelDiagnosisOut(
            main_topic=str(data.get("main_topic") or ""),
            target_audience=str(data.get("target_audience") or ""),
            performance_assessment=str(data.get("performance_assessment") or ""),
            problems=[str(p) for p in (data.get("problems") or []) if str(p).strip()],
            solutions=sols,
        )
    except Exception:
        return None


def build_trends_from_references(
    dna: ChannelDNA,
    reference_videos: Sequence[ReferenceVideoOut],
    sample_captions: Sequence[str] | None = None,
) -> list[TrendFitResult]:
    """Synthesize channel-specific trend/format proposals directly from live reference_videos."""
    same_topic = [r for r in reference_videos if r.reference_group != "off_topic_craft"]
    if not same_topic:
        return []
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        return []
    try:
        from uuid import uuid4

        client = genai.Client(api_key=api_key)
        payload = {
            "channel": dna.channel_username,
            "sample_channel_videos": list(sample_captions or [])[:6],
            "reference_videos": [
                {
                    "url": r.url,
                    "channel": r.channel_username,
                    "caption": r.caption,
                    "views": r.views,
                    "likes": r.likes,
                }
                for r in same_topic[:4]
            ],
        }
        prompt = (
            "Dựa trên `sample_channel_videos` của kênh và các `reference_videos` thật vừa tìm được bên dưới, "
            "hãy tổng hợp 3 dạng nội dung / xu hướng THỰC SỰ PHÙ HỢP với tệp khán giả và mục tiêu của kênh này "
            "(TUYỆT ĐỐI KHÔNG lấy các trend cũ không liên quan như 'Cake or fake', 'Chạy Về Ánh Dương', không dùng từ kỹ thuật).\n"
            "Trả về JSON object có key 'trends' là mảng gồm: "
            "short_title (tiêu đề tiếng Việt <= 10 từ), what_it_is, why_it_fits, how_to_film, highlight_tip, caution_note, source_url (chọn đúng 1 url từ reference_videos).\n"
            f"Dữ liệu:\n{json.dumps(payload, ensure_ascii=False)}"
        )
        resp = call_gemini_with_retry(
            client=client,
            model=GEMINI_MODEL,
            contents=prompt,
            config=types.GenerateContentConfig(response_mime_type="application/json", temperature=0.3),
        )
        items = json.loads(resp.text or "{}").get("trends") or []
        out: list[TrendFitResult] = []
        valid_urls = {r.url for r in same_topic}
        for it in items:
            if not isinstance(it, dict) or not it.get("short_title"):
                continue
            src = it.get("source_url") if it.get("source_url") in valid_urls else same_topic[0].url
            out.append(
                TrendFitResult(
                    trend_id=uuid4(),
                    trend_name=str(it["short_title"]),
                    trend_type="topic",
                    trend_score=0.8,
                    trend_fit_score=0.8,
                    opportunity_score=0.8,
                    lifecycle_label="Dạng nội dung đáng thử",
                    fit_label="Phù hợp kênh",
                    short_title=str(it["short_title"]),
                    what_it_is=str(it.get("what_it_is") or ""),
                    why_it_fits=str(it.get("why_it_fits") or ""),
                    how_to_film=str(it.get("how_to_film") or ""),
                    highlight_tip=str(it.get("highlight_tip") or ""),
                    caution_note=str(it.get("caution_note") or ""),
                    source_url=src,
                    explanation="Tổng hợp từ video tham khảo cùng chủ đề.",
                )
            )
        return out
    except Exception:
        return []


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
