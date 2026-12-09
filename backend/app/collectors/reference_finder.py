import asyncio
import json
import os
from datetime import datetime, timedelta, timezone
from typing import Any, Sequence

import re
import httpx
import numpy as np
from google import genai
from google.genai import types

from app.collectors.ytdlp_collector import YtdlpAdapter
from app.core.supabase_client import supabase
from app.dna.embedder import get_embedding_model
from app.ideation.engine import GEMINI_MODEL, call_gemini_with_retry
from app.media.thumbnails import get_video_thumbnail
from app.schemas.contracts import ChannelDNA, Niche, ReferenceVideoOut

SAME_TOPIC_THRESHOLD = 0.48
CRAFT_ONLY_THRESHOLD = 0.34
MAX_VIDEO_AGE_DAYS = 180
MAX_PER_SOURCE_CHANNEL = 2
MIN_REF_LIKES = 1000
MIN_REF_VIEWS = 10000

REFERENCE_CHANNELS_BY_NICHE: dict[str, list[str]] = {
    "tech_ai": ["mrwhosetheboss", "linustech", "openai"],
    "lifestyle_review": ["vtv24news", "ckg.sangtraan", "khoailangthang"],
    "education_skills": ["ielts.fighter", "duolingo", "bbcnews"],
}


def _fetch_thumbnail_oembed(url: str) -> str | None:
    try:
        r = httpx.get(f"https://www.tiktok.com/oembed?url={url}", timeout=3.0)
        if r.status_code == 200:
            thumb = r.json().get("thumbnail_url")
            return thumb if thumb else None
    except Exception:
        pass
    return None


def _generate_search_queries(dna: ChannelDNA, sample_captions: Sequence[str] | None) -> list[str]:
    """Generate 2-3 targeted TikTok search queries from the channel's actual content."""
    fallback = [p.label for p in dna.pillars[:2] if p.label] or [dna.niche.value]
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        return fallback
    try:
        client = genai.Client(api_key=api_key)
        prompt = (
            "Từ các chủ đề và caption thật của kênh TikTok dưới đây, hãy tạo 3 cụm từ khóa ngắn (3-5 từ, tiếng Việt hoặc tiếng Anh) "
            "để tìm các video TikTok tương tự từ những kênh khác. Trả về JSON: {\"queries\": [\"...\"]}.\n"
            f"Pillars: {[p.label for p in dna.pillars]}\nCaptions: {list(sample_captions or [])[:4]}"
        )
        resp = call_gemini_with_retry(
            client=client,
            model=GEMINI_MODEL,
            contents=prompt,
            config=types.GenerateContentConfig(response_mime_type="application/json", temperature=0.3),
        )
        qs = json.loads(resp.text or "{}").get("queries") or []
        clean = [str(q).strip() for q in qs if str(q).strip()][:3]
        return clean or fallback
    except Exception:
        return fallback


def _discover_tiktok_urls_via_search(queries: list[str], target_username: str, max_urls: int = 8) -> list[str]:
    """Discover real TikTok video URLs across any channel via public search (no login, no DB dependency)."""
    found: list[str] = []
    seen: set[str] = set()
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
    for q in queries[:3]:
        try:
            r = httpx.post(
                "https://html.duckduckgo.com/html/",
                data={"q": f"site:tiktok.com video {q}"},
                headers=headers,
                timeout=8.0,
                follow_redirects=True,
            )
            if r.status_code != 200:
                continue
            for url in re.findall(r"https://www\.tiktok\.com/@([A-Za-z0-9_.]+)/video/(\d+)", r.text):
                author, vid_id = url[0], url[1]
                if author.lower() == target_username:
                    continue
                full_url = f"https://www.tiktok.com/@{author}/video/{vid_id}"
                if full_url not in seen:
                    seen.add(full_url)
                    found.append(full_url)
                    if len(found) >= max_urls:
                        return found
        except Exception:
            continue
    return found


def _fetch_and_store_discovered_videos(urls: list[str], target_niche: str) -> dict[str, Any]:
    """Fetch metadata-only (no download, no ASR) for discovered TikTok URLs and store in Supabase."""
    import yt_dlp
    now_iso = datetime.now(timezone.utc).isoformat()
    stats = {"discovered_ok": 0, "discovered_fail": 0}
    if not urls:
        return stats

    ydl_opts = {"quiet": True, "no_warnings": True, "skip_download": True, "socket_timeout": 8}
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        for url in urls:
            try:
                info = ydl.extract_info(url, download=False) or {}
                author = (info.get("uploader") or info.get("channel") or "").strip().lstrip("@")
                ext_id = str(info.get("id") or "")
                if not author or not ext_id:
                    continue
                ch_res = supabase.table("channels").select("id").eq("username", author).limit(1).execute().data
                if ch_res:
                    ch_id = ch_res[0]["id"]
                else:
                    ins = supabase.table("channels").insert({
                        "username": author,
                        "display_name": info.get("creator") or author,
                        "niche": target_niche,
                        "source": "tiktok_search_discovery",
                        "is_demo": False,
                        "last_collected_at": now_iso,
                    }).execute().data
                    ch_id = ins[0]["id"]

                ts = info.get("timestamp")
                pub_iso = datetime.fromtimestamp(ts, tz=timezone.utc).isoformat() if isinstance(ts, (int, float)) else now_iso
                row = {
                    "channel_id": ch_id,
                    "external_video_id": ext_id,
                    "url": url,
                    "caption": (info.get("description") or info.get("title") or "")[:500],
                    "hashtags": [],
                    "published_at": pub_iso,
                    "view_count": info.get("view_count"),
                    "like_count": info.get("like_count"),
                    "comment_count": info.get("comment_count"),
                    "share_count": info.get("repost_count"),
                    "source": "tiktok_search_discovery",
                    "collected_at": now_iso,
                }
                existing = supabase.table("videos").select("id").eq("channel_id", ch_id).eq("external_video_id", ext_id).execute().data
                if existing:
                    supabase.table("videos").update({"view_count": row["view_count"], "like_count": row["like_count"], "collected_at": now_iso}).eq("id", existing[0]["id"]).execute()
                else:
                    supabase.table("videos").insert(row).execute()
                stats["discovered_ok"] += 1
            except Exception:
                stats["discovered_fail"] += 1
    return stats


def _refresh_reference_channels(target: str, target_niche: str) -> dict[str, Any]:
    """Fetch latest metadata-only videos (no download, no ASR) from public reference channels."""
    candidates = list(REFERENCE_CHANNELS_BY_NICHE.get(target_niche, []))
    if target_niche == "lifestyle_review":
        candidates.extend(REFERENCE_CHANNELS_BY_NICHE["tech_ai"][:2])
    candidates = [u for u in dict.fromkeys(candidates) if u.lower() != target][:3]

    stats: dict[str, Any] = {
        "refreshed_channels": 0,
        "fetched_videos": 0,
        "failed_channels": [],
    }
    if not candidates:
        return stats

    adapter = YtdlpAdapter(niche=Niche(target_niche) if target_niche in ("tech_ai", "lifestyle_review", "education_skills") else Niche.LIFESTYLE_REVIEW)
    now_iso = datetime.now(timezone.utc).isoformat()

    async def _fetch_all():
        results = []
        for u in candidates:
            try:
                vids = await adapter.list_videos(u, limit=5)
                results.append((u, vids, None))
            except Exception as exc:
                results.append((u, [], f"{type(exc).__name__}: {str(exc)[:100]}"))
        return results

    try:
        loop = asyncio.get_event_loop()
        if loop.is_running():
            import concurrent.futures
            with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
                res_list = pool.submit(lambda: asyncio.run(_fetch_all())).result(timeout=45)
        else:
            res_list = loop.run_until_complete(_fetch_all())
    except Exception:
        res_list = asyncio.run(_fetch_all())

    for u, vids, err in res_list:
        if err:
            stats["failed_channels"].append({"username": u, "error": err})
            continue
        if not vids:
            stats["failed_channels"].append({"username": u, "error": "empty_video_list"})
            continue
        stats["refreshed_channels"] += 1
        stats["fetched_videos"] += len(vids)

        ch_res = supabase.table("channels").select("id").eq("username", u).limit(1).execute().data
        if ch_res:
            ch_id = ch_res[0]["id"]
            supabase.table("channels").update({"last_collected_at": now_iso}).eq("id", ch_id).execute()
        else:
            ins = supabase.table("channels").insert({
                "username": u,
                "display_name": u,
                "niche": target_niche,
                "source": "yt_dlp_reference_pool",
                "is_demo": False,
                "last_collected_at": now_iso,
            }).execute().data
            ch_id = ins[0]["id"]

        rows = []
        for v in vids:
            rows.append({
                "channel_id": ch_id,
                "external_video_id": v.external_video_id,
                "url": v.url,
                "caption": v.caption,
                "hashtags": v.hashtags,
                "published_at": v.published_at.isoformat() if v.published_at else now_iso,
                "view_count": v.view_count,
                "like_count": v.like_count,
                "comment_count": v.comment_count,
                "share_count": v.share_count,
                "source": "yt_dlp_reference_pool",
                "collected_at": now_iso,
            })
        if rows:
            ext_ids = [r["external_video_id"] for r in rows]
            existing = (
                supabase.table("videos")
                .select("id, external_video_id")
                .eq("channel_id", ch_id)
                .in_("external_video_id", ext_ids)
                .execute()
            ).data
            existing_map = {e["external_video_id"]: e["id"] for e in existing}
            new_rows = [r for r in rows if r["external_video_id"] not in existing_map]
            if new_rows:
                supabase.table("videos").insert(new_rows).execute()
            for r in rows:
                if r["external_video_id"] in existing_map:
                    supabase.table("videos").update({
                        "view_count": r["view_count"],
                        "like_count": r["like_count"],
                        "collected_at": r["collected_at"],
                    }).eq("id", existing_map[r["external_video_id"]]).execute()

    return stats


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


def _topic_keywords(dna: ChannelDNA, sample_captions: Sequence[str] | None) -> set[str]:
    kws: set[str] = set()
    for p in dna.pillars:
        for tok in p.label.lower().replace("&", " ").split():
            if len(tok) >= 3:
                kws.add(tok)
    for cap in (sample_captions or [])[:6]:
        for tok in cap.lower().replace("#", " ").split():
            if len(tok) >= 4:
                kws.add(tok)
    if any(w in " ".join(kws) for w in ("tech", "công nghệ", "review", "điện thoại", "laptop", "ai", "schannel")):
        kws.update({"tech", "phone", "iphone", "samsung", "laptop", "camera", "review", "unbox", "gadget", "ai", "công nghệ", "điện thoại"})
    return kws


def _relevance_score(v: dict[str, Any], keywords: set[str], target_niche: str, ch_niche: str) -> float:
    text = f"{v.get('caption') or ''} {' '.join(v.get('hashtags') or [])}".lower()
    hits = sum(1 for kw in keywords if kw in text)
    kw_score = min(1.0, hits / 3.0)
    niche_bonus = 0.15 if ch_niche == target_niche else 0.0
    return round(min(1.0, kw_score * 0.85 + niche_bonus), 4)


def find_reference_videos(
    dna: ChannelDNA,
    sample_captions: Sequence[str] | None = None,
    limit: int = 6,
) -> tuple[list[ReferenceVideoOut], str]:
    """Refresh reference pool (metadata-only) if stale, then rank by topic relevance first."""
    target = dna.channel_username.strip().lstrip("@").lower()
    target_niche = dna.niche.value if hasattr(dna.niche, "value") else str(dna.niche)
    keywords = _topic_keywords(dna, sample_captions)

    # 1. Independent live discovery across TikTok (works even if DB is empty)
    queries = _generate_search_queries(dna, sample_captions)
    discovered_urls = _discover_tiktok_urls_via_search(queries, target, max_urls=6)
    disc_stats = _fetch_and_store_discovered_videos(discovered_urls, target_niche)

    # 2. Also refresh known niche channels if needed
    refresh_stats = _refresh_reference_channels(target, target_niche)

    ch_rows = (
        supabase.table("channels")
        .select("id, username, niche, is_demo")
        .neq("username", target)
        .limit(30)
        .execute()
    ).data
    if not ch_rows:
        return [], "Chưa tìm được video tham khảo đủ tin cậy."

    ch_map = {c["id"]: c for c in ch_rows}
    vids = (
        supabase.table("videos")
        .select(
            "id, channel_id, external_video_id, url, caption, published_at, collected_at, "
            "view_count, like_count, comment_count, share_count, hashtags"
        )
        .in_("channel_id", list(ch_map.keys()))
        .order("collected_at", desc=True)
        .limit(100)
        .execute()
    ).data
    if not vids:
        return [], "Chưa tìm được video tham khảo đủ tin cậy."

    seen_ids: set[str] = set()
    candidates_vids: list[dict[str, Any]] = []
    rejected_count = 0
    now_utc = datetime.now(timezone.utc)

    for v in vids:
        ext_id = v.get("external_video_id")
        url = v.get("url")
        if not ext_id or not url or ext_id in seen_ids:
            continue
        seen_ids.add(ext_id)

        pub = v.get("published_at")
        if pub:
            try:
                dt = datetime.fromisoformat(str(pub).replace("Z", "+00:00"))
                if (now_utc - dt) > timedelta(days=MAX_VIDEO_AGE_DAYS):
                    rejected_count += 1
                    continue
            except Exception:
                pass
        if not (v.get("caption") or "").strip():
            rejected_count += 1
            continue
        if (v.get("like_count") or 0) < MIN_REF_LIKES and (v.get("view_count") or 0) < MIN_REF_VIEWS:
            rejected_count += 1
            continue
        candidates_vids.append(v)

    # Compute BGE-M3 semantic similarity between this specific channel's content and each candidate video
    channel_texts = [p.label for p in dna.pillars] + list(sample_captions or [])[:6]
    if not channel_texts:
        channel_texts = [target_niche]

    same_topic: list[tuple[float, dict[str, Any]]] = []
    off_topic_craft: list[tuple[float, dict[str, Any]]] = []

    if candidates_vids:
        emb_model = get_embedding_model()
        ch_embs = np.array(emb_model.encode(channel_texts, normalize_embeddings=True), dtype=np.float32)
        ch_centroid = ch_embs.mean(axis=0)
        ch_norm = np.linalg.norm(ch_centroid)
        if ch_norm > 0:
            ch_centroid = ch_centroid / ch_norm

        cand_texts = [
            f"{v.get('caption') or ''} {' '.join(v.get('hashtags') or [])}".strip()
            for v in candidates_vids
        ]
        cand_embs = np.array(emb_model.encode(cand_texts, normalize_embeddings=True), dtype=np.float32)

        for v, emb in zip(candidates_vids, cand_embs):
            e_norm = np.linalg.norm(emb)
            sim = float(np.dot(emb / e_norm, ch_centroid)) if e_norm > 0 else 0.0
            if sim < CRAFT_ONLY_THRESHOLD:
                rejected_count += 1
                continue

            import math
            log_views = min(math.log10(max(1, v.get("view_count") or 1)) / 6.0, 1.0)
            log_likes = min(math.log10(max(1, v.get("like_count") or 1)) / 5.0, 1.0)
            perf = log_views * 0.4 + log_likes * 0.35 + min(_engagement_rate(v) * 5.0, 1.0) * 0.25
            final_score = sim * 65.0 + perf * 35.0

            if sim >= SAME_TOPIC_THRESHOLD:
                same_topic.append((final_score, v))
            else:
                off_topic_craft.append((final_score, v))

    same_topic.sort(key=lambda x: x[0], reverse=True)
    off_topic_craft.sort(key=lambda x: x[0], reverse=True)

    # Audience & Production-Feasibility Gate via Gemini (rejects unrealistic VFX/mascot/off-audience channels)
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if api_key and (same_topic or off_topic_craft):
        try:
            pool_cands = [v for _, v in (same_topic[:8] + off_topic_craft[:4])]
            client = genai.Client(api_key=api_key)
            gate_payload = {
                "target_channel": dna.channel_username,
                "target_samples": list(sample_captions or [])[:5],
                "candidates": [
                    {
                        "external_video_id": v["external_video_id"],
                        "channel": ch_map.get(v.get("channel_id"), {}).get("username", ""),
                        "caption": (v.get("caption") or "")[:120],
                        "views": v.get("view_count"),
                    }
                    for v in pool_cands
                ],
            }
            gate_prompt = (
                "Bạn là chuyên gia đánh giá độ phù hợp kênh TikTok cho mọi lĩnh vực. Hãy loại bỏ các video ứng viên KHÔNG phù hợp về "
                "(1) tệp khán giả mục tiêu, (2) tuyến nội dung chính, hoặc (3) đòi hỏi kỹ năng sản xuất/kỹ xảo/định dạng quá đặc thù "
                "mà kênh đang phân tích không thể học hỏi hoặc áp dụng thực tế. Chỉ giữ lại những video cùng tệp người xem, "
                "cùng hệ sinh thái nội dung và có kỹ thuật quay/dựng/kể chuyện khả thi để học theo.\n"
                "Trả về JSON: {\"keep_ids\": [\"<external_video_id>\"]}.\n"
                f"Dữ liệu:\n{json.dumps(gate_payload, ensure_ascii=False)}"
            )
            g_resp = call_gemini_with_retry(
                client=client,
                model=GEMINI_MODEL,
                contents=gate_prompt,
                config=types.GenerateContentConfig(response_mime_type="application/json", temperature=0.2),
            )
            keep_ids = set(str(x) for x in (json.loads(g_resp.text or "{}").get("keep_ids") or []))
            if keep_ids:
                same_topic = [(s, v) for s, v in same_topic if v["external_video_id"] in keep_ids]
                off_topic_craft = [(s, v) for s, v in off_topic_craft if v["external_video_id"] in keep_ids]
        except Exception:
            pass

    selected: list[tuple[str, dict[str, Any]]] = []
    per_ch_count: dict[str, int] = {}
    for _, v in same_topic:
        ch_u = ch_map.get(v.get("channel_id"), {}).get("username", "")
        if per_ch_count.get(ch_u, 0) >= MAX_PER_SOURCE_CHANNEL:
            continue
        selected.append(("same_topic", v))
        per_ch_count[ch_u] = per_ch_count.get(ch_u, 0) + 1
        if len(selected) >= max(4, limit - 2):
            break

    for _, v in off_topic_craft:
        ch_u = ch_map.get(v.get("channel_id"), {}).get("username", "")
        if per_ch_count.get(ch_u, 0) >= MAX_PER_SOURCE_CHANNEL:
            continue
        selected.append(("off_topic_craft", v))
        per_ch_count[ch_u] = per_ch_count.get(ch_u, 0) + 1
        if len(selected) >= limit:
            break

    if not selected:
        return [], f"Chưa tìm được video tham khảo đủ tin cậy (đã loại {rejected_count} video lệch chủ đề/quá cũ)."

    distinct_channels = {ch_map[v["channel_id"]]["username"] for _, v in selected if v.get("channel_id") in ch_map}
    label = "đang trend" if len(distinct_channels) >= 3 else "video tham khảo đang có tương tác tốt"

    refs: list[ReferenceVideoOut] = []
    for group, v in selected:
        ch = ch_map.get(v["channel_id"], {})
        refs.append(
            ReferenceVideoOut(
                external_video_id=v["external_video_id"],
                url=v["url"],
                channel_username=ch.get("username", "unknown"),
                caption=(v.get("caption") or "")[:140] or None,
                thumbnail_url=get_video_thumbnail(v["url"]),
                published_at=v.get("published_at"),
                collected_at=v.get("collected_at"),
                views=v.get("view_count"),
                likes=v.get("like_count"),
                comments=v.get("comment_count"),
                shares=v.get("share_count"),
                hashtags=v.get("hashtags") or [],
                audio_title=None,
                source_query=f"relevance_first:{target_niche}",
                reference_group=group,
                data_label=label if group == "same_topic" else "ngoài chủ đề · học cách quay dựng",
                is_live=not bool(ch.get("is_demo", False)),
            )
        )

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
                        "group": r.reference_group,
                        "channel": r.channel_username,
                        "caption": r.caption,
                        "views": r.views,
                    }
                    for r in refs
                ],
            }
            prompt = (
                "Bạn là trợ lý sáng tạo nội dung TikTok. Với mỗi video trong `reference_videos`, hãy viết bằng tiếng Việt tự nhiên, "
                "TUYỆT ĐỐI KHÔNG dùng từ kỹ thuật như 'same_topic', 'pillar', 'model', 'off_topic_craft':\n"
                "- why_selected: Giải thích tự nhiên theo mẫu: 'Đây là kênh chuyên làm về ..., hợp với kênh của bạn vì giúp bạn học được ... thông qua video này.'\n"
                "- what_to_learn: 1 câu ngắn chỉ ra điểm đắt giá nhất trong video này.\n"
                "- how_to_adapt: 1 câu ngắn gợi ý người dùng bấm xem trực tiếp video gốc này để hình dung cách họ dẫn dắt/chuyển cảnh (kèm lưu ý nếu video nằm ngoài mảng chính của kênh).\n"
                "- opening_and_shots: để chuỗi rỗng \"\".\n"
                "Trả về JSON object có key 'items' gồm: external_video_id, why_selected, what_to_learn, how_to_adapt, opening_and_shots.\n"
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

    note = (
        f"Đã làm mới {refresh_stats['refreshed_channels']} kênh ({refresh_stats['fetched_videos']} video mới), "
        f"chọn {len(refs)} video tham khảo và loại {rejected_count} video lệch chủ đề/quá cũ."
    )
    if refresh_stats["failed_channels"]:
        failed_names = ", ".join(f"@{f['username']}" for f in refresh_stats["failed_channels"])
        note += f" (Không lấy được: {failed_names})."
    return refs, note
