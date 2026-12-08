import asyncio
import json
import re
from datetime import datetime, timezone
from typing import Any

import httpx
import yt_dlp

from app.collectors.base import SourceHealth
from app.schemas.contracts import (
    ChannelSnapshot,
    CompletenessStatus,
    Niche,
    TrendSignal,
    VideoRecord,
)

HASHTAG_RE = re.compile(r"#([0-9A-Za-zÀ-ỹ_]+)")


def _extract_hashtags(text: str | None) -> list[str]:
    if not text:
        return []
    return list(dict.fromkeys(HASHTAG_RE.findall(text)))


def _determine_completeness(entry: dict[str, Any]) -> CompletenessStatus:
    metrics = [entry.get("view_count"), entry.get("like_count"), entry.get("comment_count")]
    if all(m is None for m in metrics):
        return CompletenessStatus.MISSING_METRICS
    if any(m is None for m in metrics) or not entry.get("timestamp"):
        return CompletenessStatus.PARTIAL
    return CompletenessStatus.COMPLETE


class YtdlpAdapter:
    """Experimental public TikTok metadata collector using yt-dlp (rate-limited)."""

    def __init__(self, niche: Niche = Niche.TECH_AI, sleep_sec: float = 1.5) -> None:
        self.niche = niche
        self.sleep_sec = sleep_sec

    def _ydl_opts(self, limit: int) -> dict[str, Any]:
        return {
            "quiet": True,
            "no_warnings": True,
            "skip_download": True,
            "extract_flat": False,
            "playlistend": limit,
            "socket_timeout": 15,
            "sleep_interval": self.sleep_sec,
            "max_sleep_interval": self.sleep_sec + 1.0,
        }

    def _fetch_profile_sync(self, username: str, limit: int) -> dict[str, Any]:
        clean = username.strip().lstrip("@")
        url = f"https://www.tiktok.com/@{clean}"
        with yt_dlp.YoutubeDL(self._ydl_opts(limit)) as ydl:
            return ydl.extract_info(url, download=False) or {}

    def _fetch_profile_html_meta(self, username: str) -> dict[str, Any]:
        url = f"https://www.tiktok.com/@{username}"
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
            "Accept-Language": "vi-VN,vi;q=0.9,en-US;q=0.8",
        }
        try:
            with httpx.Client(timeout=10.0, follow_redirects=True) as client:
                resp = client.get(url, headers=headers)
            if resp.status_code != 200:
                return {}
            m = re.search(
                r'<script id="__UNIVERSAL_DATA_FOR_REHYDRATION__"[^>]*>(.*?)</script>',
                resp.text,
                re.DOTALL,
            )
            if not m:
                return {}
            data = json.loads(m.group(1))
            user_detail = (
                data.get("__DEFAULT_SCOPE__", {})
                .get("webapp.user-detail", {})
                .get("userInfo", {})
            )
            user = user_detail.get("user", {})
            stats = user_detail.get("stats", {})
            return {
                "display_name": user.get("nickname"),
                "avatar_url": user.get("avatarLarger") or user.get("avatarMedium"),
                "follower_count": stats.get("followerCount"),
            }
        except Exception:
            return {}

    async def get_channel(self, username: str) -> ChannelSnapshot:
        clean = username.strip().lstrip("@")
        html_meta = await asyncio.to_thread(self._fetch_profile_html_meta, clean)
        if html_meta.get("follower_count") is not None or html_meta.get("avatar_url"):
            return ChannelSnapshot(
                username=clean,
                display_name=html_meta.get("display_name") or clean,
                avatar_url=html_meta.get("avatar_url"),
                niche=self.niche,
                follower_count=html_meta.get("follower_count"),
                source="yt_dlp",
                is_demo=False,
                last_collected_at=datetime.now(timezone.utc),
            )
        info = await asyncio.to_thread(self._fetch_profile_sync, clean, 1)
        return ChannelSnapshot(
            username=clean,
            display_name=info.get("uploader") or info.get("title") or clean,
            avatar_url=None,
            niche=self.niche,
            follower_count=info.get("channel_follower_count"),
            source="yt_dlp",
            is_demo=False,
            last_collected_at=datetime.now(timezone.utc),
        )

    async def list_videos(self, username: str, limit: int = 5) -> list[VideoRecord]:
        clean = username.strip().lstrip("@")
        info = await asyncio.to_thread(self._fetch_profile_sync, clean, limit)
        entries = info.get("entries") or []
        now = datetime.now(timezone.utc)
        records: list[VideoRecord] = []

        for entry in entries[:limit]:
            if not isinstance(entry, dict):
                continue
            caption = entry.get("description") or entry.get("title")
            ts = entry.get("timestamp")
            published_at = (
                datetime.fromtimestamp(ts, tz=timezone.utc) if isinstance(ts, (int, float)) else None
            )
            audio_id = entry.get("track") or entry.get("music")
            records.append(
                VideoRecord(
                    external_video_id=str(entry.get("id") or ""),
                    source="yt_dlp",
                    url=entry.get("webpage_url") or entry.get("url"),
                    thumbnail_url=entry.get("thumbnail"),
                    caption=caption,
                    hashtags=_extract_hashtags(caption),
                    audio_id=str(audio_id) if audio_id else None,
                    duration_sec=int(entry["duration"]) if entry.get("duration") else None,
                    published_at=published_at,
                    view_count=entry.get("view_count"),
                    like_count=entry.get("like_count"),
                    comment_count=entry.get("comment_count"),
                    share_count=entry.get("repost_count"),
                    is_demo=False,
                    completeness_status=_determine_completeness(entry),
                    collected_at=now,
                    raw_payload={
                        "id": entry.get("id"),
                        "extractor": entry.get("extractor"),
                        "track": entry.get("track"),
                        "artist": entry.get("artist"),
                    },
                )
            )
        return records

    async def get_trends(self, niche: str) -> list[TrendSignal]:
        # yt-dlp does not provide TikTok Creative Center trend rankings directly.
        return []

    async def health_check(self) -> SourceHealth:
        return SourceHealth(
            source_name="yt_dlp",
            healthy=True,
            message="yt-dlp initialized (subject to TikTok rate limits)",
        )
