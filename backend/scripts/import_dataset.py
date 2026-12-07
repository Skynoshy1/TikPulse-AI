import argparse
import csv
import json
import sys
from pathlib import Path
from typing import Any

sys.path.append(str(Path(__file__).resolve().parents[1]))

from app.core.supabase_client import supabase
from app.schemas.contracts import ChannelSnapshot, TrendSignal, VideoRecord


def _load_records(file_path: Path) -> list[dict[str, Any]]:
    if file_path.suffix.lower() == ".json":
        data = json.loads(file_path.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else [data]
    if file_path.suffix.lower() == ".csv":
        with file_path.open("r", encoding="utf-8-sig", newline="") as f:
            return list(csv.DictReader(f))
    raise ValueError(f"Unsupported file format: {file_path.suffix}")


def import_channels(file_path: Path, is_demo: bool = False) -> int:
    rows = _load_records(file_path)
    count = 0
    for raw in rows:
        ch = ChannelSnapshot.model_validate(raw)
        payload = {
            "username": ch.username.lstrip("@").strip(),
            "display_name": ch.display_name,
            "niche": ch.niche.value,
            "follower_count": ch.follower_count,
            "source": ch.source,
            "is_demo": is_demo or ch.is_demo,
            "last_collected_at": ch.last_collected_at.isoformat() if ch.last_collected_at else None,
        }
        supabase.table("channels").upsert(payload, on_conflict="username").execute()
        count += 1
    return count


def import_videos(file_path: Path, channel_username: str, is_demo: bool = False) -> int:
    clean_user = channel_username.lstrip("@").strip()
    ch_res = supabase.table("channels").select("id").eq("username", clean_user).limit(1).execute()
    if not ch_res.data:
        raise RuntimeError(f"Channel '{clean_user}' not found in Supabase. Import channel first.")
    channel_id = ch_res.data[0]["id"]

    rows = _load_records(file_path)
    count = 0
    for raw in rows:
        if isinstance(raw.get("hashtags"), str):
            raw["hashtags"] = [h.strip() for h in raw["hashtags"].split(",") if h.strip()]
        vid = VideoRecord.model_validate(raw)
        payload = {
            "channel_id": channel_id,
            "external_video_id": vid.external_video_id,
            "source": vid.source,
            "url": vid.url,
            "caption": vid.caption,
            "hashtags": vid.hashtags,
            "audio_id": vid.audio_id,
            "duration_sec": vid.duration_sec,
            "published_at": vid.published_at.isoformat() if vid.published_at else None,
            "view_count": vid.view_count,
            "like_count": vid.like_count,
            "comment_count": vid.comment_count,
            "share_count": vid.share_count,
            "is_demo": is_demo or vid.is_demo,
            "completeness_status": vid.completeness_status.value,
            "collected_at": vid.collected_at.isoformat(),
            "raw_payload": vid.raw_payload,
        }
        supabase.table("videos").upsert(payload, on_conflict="source,external_video_id").execute()
        count += 1
    return count


def import_trends(file_path: Path, is_demo: bool = False) -> int:
    rows = _load_records(file_path)
    count = 0
    for raw in rows:
        sig = TrendSignal.model_validate(raw)
        entity_payload = {
            "type": sig.type.value,
            "external_id": sig.external_id,
            "name": sig.name,
            "niche": sig.niche.value,
            "source": sig.source,
            "source_url": sig.source_url,
            "is_demo": is_demo or sig.is_demo,
            "last_seen_at": sig.captured_at.isoformat(),
        }
        existing = (
            supabase.table("trend_entities")
            .select("id")
            .eq("type", sig.type.value)
            .eq("external_id", sig.external_id)
            .limit(1)
            .execute()
        )
        if existing.data:
            trend_id = existing.data[0]["id"]
            supabase.table("trend_entities").update(entity_payload).eq("id", trend_id).execute()
        else:
            res = supabase.table("trend_entities").insert(entity_payload).execute()
            trend_id = res.data[0]["id"]

        supabase.table("trend_niches").upsert(
            {
                "trend_id": trend_id,
                "niche": sig.niche.value,
                "last_seen_at": sig.captured_at.isoformat(),
            },
            on_conflict="trend_id,niche",
        ).execute()

        supabase.table("trend_snapshots").insert(
            {
                "trend_id": trend_id,
                "captured_at": sig.captured_at.isoformat(),
                "video_count": sig.video_count,
                "total_views": sig.total_views,
                "total_likes": sig.total_likes,
                "total_comments": sig.total_comments,
                "total_shares": sig.total_shares,
                "creator_count": sig.creator_count,
                "median_views_per_video": sig.median_views_per_video,
            }
        ).execute()
        count += 1
    return count


def main() -> None:
    parser = argparse.ArgumentParser(description="Import JSON/CSV dataset into Supabase")
    parser.add_argument("--type", choices=["channels", "videos", "trends"], required=True)
    parser.add_argument("--file", type=Path, required=True)
    parser.add_argument("--channel", type=str, help="Required when --type=videos")
    parser.add_argument("--demo", action="store_true", help="Mark imported records as demo data")
    args = parser.parse_args()

    if args.type == "channels":
        n = import_channels(args.file, is_demo=args.demo)
    elif args.type == "videos":
        if not args.channel:
            raise SystemExit("--channel is required when --type=videos")
        n = import_videos(args.file, channel_username=args.channel, is_demo=args.demo)
    else:
        n = import_trends(args.file, is_demo=args.demo)

    print(f"Imported {n} {args.type} records successfully.")


if __name__ == "__main__":
    main()
