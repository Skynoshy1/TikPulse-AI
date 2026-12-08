import json
import os
from datetime import datetime, timezone
from typing import Any, Sequence

from google import genai
from google.genai import types

from app.core.supabase_client import supabase
from app.ideation.engine import GEMINI_MODEL, call_gemini_with_retry
from app.schemas.contracts import ChannelDNA, Niche, ReferenceVideoOut


def _engagement_rate(v: dict[str, Any]) -> float:
    views = v.get("view_count") or 0
    if views <= 0:
        return 0.0
    likes = v.get("like_count") or 0
    comments = v.get("comment_count") or 0
    shares = v.get("share_count") or 0
    return (likes + comments + shares) / views


def _views_per_day(v: dict[str, Any]) -> float:
    views = v.get("view_count") or 0
    pub = v.get("published_at")
    if not pub or views <= 0:
        return float(views)
    try:
        dt = datetime.fromisoformat(str(pub).replace("Z", "+00:00"))
        days = max(1.0, (datetime.now(timezone.utc) - dt).total_seconds() / 86400.0)
        return views / days
    except Exception:
        return float(views)


def _keyword_overlap(text: str, keywords: set[str]) -> int:
    if not text or not keywords:
        return 0
    low = text.lower()
    return sum(1 for kw in keywords if kw in low)


def find_reference_videos(
    dna: ChannelDNA,
    sample_captions: Sequence[str] | None = None,
    limit: int = 5,
) -> tuple[list[ReferenceVideoOut], str]:
    """Find real TikTok reference videos in the same niche, excluding the target channel."""
    target = dna.channel_username.strip().lstrip("@").lower()
    niche_val = dna.niche.value if isinstance(dna.niche, Niche) else str(dna.niche)

    # 1. Build search keywords from Content Pillars
    keywords: set[str] = set()
    for p in dna.pillars:
        for tok in p.label.lower().replace("&", " ").split():
            if len(tok) >= 3:
                keywords.add(tok)

    # 2. Query other channels in the same niche from Supabase (live or demo, never target channel)
    ch_rows = (
        supabase.table("channels")
        .select("id, username, is_demo")
        .eq("niche", niche_val)
        .neq("username", target)
        .limit(15)
        .execute()
    ).data

    if not ch_rows:
        return [], "Chưa tìm được video tham khảo đủ tin cậy trong cùng ngách."

    ch_map = {c["id"]: c for c in ch_rows}
    ch_ids = list(ch_map.keys())

    vids = (
        supabase.table("videos")
        .select(
            "id, channel_id, external_video_id, url, caption, published_at, "
            "view_count, like_count, comment_count, share_count, hashtags, audio_title"
        )
        .in_("channel_id", ch_ids)
        .order("published_at", desc=True)
        .limit(60)
        .execute()
    ).data

    if not vids:
        return [], "Chưa tìm được video tham khảo đủ tin cậy."

    # 3. Deduplicate & rank
    seen_ids: set[str] = set()
    scored: list[tuple[float, dict[str, Any]]] = []
    for v in vids:
        ext_id = v.get("external_video_id")
        url = v.get("url")
        if not ext_id or not url or ext_id in seen_ids:
            continue
        seen_ids.add(ext_id)
        rel = _keyword_overlap(v.get("caption") or "", keywords)
        vpd = _views_per_day(v)
        eng = _engagement_rate(v)
        score = rel * 10.0 + min(vpd / 10000.0, 5.0) + eng * 20.0
        scored.append((score, v))

    scored.sort(key=lambda x: x[0], reverse=True)
    top_vids = [v for _, v in scored[:limit]]
    if not top_vids:
        return [], "Chưa tìm được video tham khảo đủ tin cậy."

    distinct_channels = {ch_map[v["channel_id"]]["username"] for v in top_vids if v.get("channel_id") in ch_map}
    label = "đang trend" if len(distinct_channels) >= 3 else "video tham khảo đang có tương tác tốt"

    refs: list[ReferenceVideoOut] = []
    for v in top_vids:
        ch = ch_map.get(v["channel_id"], {})
        is_live = not bool(ch.get("is_demo", False))
        refs.append(
            ReferenceVideoOut(
                external_video_id=v["external_video_id"],
                url=v["url"],
                channel_username=ch.get("username", "unknown"),
                caption=(v.get("caption") or "")[:140] or None,
                thumbnail_url=None,
                published_at=v.get("published_at"),
                views=v.get("view_count"),
                likes=v.get("like_count"),
                comments=v.get("comment_count"),
                shares=v.get("share_count"),
                hashtags=v.get("hashtags") or [],
                audio_title=v.get("audio_title"),
                source_query=f"niche:{niche_val}",
                data_label=label,
                is_live=is_live,
            )
        )

    # 4. Use Gemini strictly to explain & adapt the real found videos
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if api_key and refs:
        try:
            client = genai.Client(api_key=api_key)
            payload = {
                "target_channel": dna.channel_username,
                "pillars": [p.label for p in dna.pillars],
                "sample_channel_videos": list(sample_captions or [])[:5],
                "reference_videos": [
                    {
                        "external_video_id": r.external_video_id,
                        "channel": r.channel_username,
                        "caption": r.caption,
                        "views": r.views,
                        "likes": r.likes,
                    }
                    for r in refs
                ],
            }
            prompt = (
                "Bạn là biên tập viên chiến lược TikTok. Dưới đây là các video tham khảo THẬT đã tìm được. "
                "Tuyệt đối KHÔNG bịa thêm video, link hoặc số liệu. Với mỗi video trong `reference_videos`, hãy viết bằng tiếng Việt dễ hiểu:\n"
                "- why_selected: vì sao video này được chọn cho kênh\n"
                "- what_to_learn: điểm kênh người dùng nên học\n"
                "- how_to_adapt: cách làm lại theo phong cách riêng, không sao chép nguyên xi\n"
                "- opening_and_shots: kịch bản mở đầu và các cảnh quay cụ thể\n"
                "Trả về JSON object có key 'items' là mảng các object gồm: external_video_id, why_selected, what_to_learn, how_to_adapt, opening_and_shots.\n"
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
            item_map = {
                str(it.get("external_video_id")): it
                for it in (data.get("items") or [])
                if isinstance(it, dict) and it.get("external_video_id")
            }
            for r in refs:
                it = item_map.get(r.external_video_id)
                if it:
                    r.why_selected = it.get("why_selected") or ""
                    r.what_to_learn = it.get("what_to_learn") or ""
                    r.how_to_adapt = it.get("how_to_adapt") or ""
                    r.opening_and_shots = it.get("opening_and_shots") or ""
        except Exception:
            pass

    note = f"Tìm thấy {len(refs)} video tham khảo từ {len(distinct_channels)} kênh cùng ngách (loại trừ @{target})."
    return refs, note
