import json
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))

from scripts.import_dataset import import_channels, import_trends, import_videos
from app.schemas.contracts import Niche


def build_trend_seeds(demo_dir: Path, trend_dir: Path) -> dict[str, int]:
    trend_dir.mkdir(parents=True, exist_ok=True)
    counts: dict[str, int] = {}

    targets = {
        Niche.TECH_AI: 45,
        Niche.EDUCATION_SKILLS: 52,
        Niche.LIFESTYLE_REVIEW: 53,
    }
    for niche in Niche:
        niche_trends: list[dict] = []
        limit_for_niche = targets[niche]
        # Find channels belonging to this niche
        for ch_file in sorted((demo_dir / "channels").glob("*.json")):
            ch_data = json.loads(ch_file.read_text(encoding="utf-8"))
            if ch_data["niche"] != niche.value:
                continue
            vid_file = demo_dir / "videos" / ch_file.name
            if not vid_file.exists():
                continue
            videos = json.loads(vid_file.read_text(encoding="utf-8"))
            for v in videos:
                if len(niche_trends) >= limit_for_niche:
                    break
                # Create a topic/format trend signal grounded in the real public video
                niche_trends.append(
                    {
                        "type": "topic",
                        "external_id": f"vid_trend_{v['external_video_id']}",
                        "name": (v.get("caption") or f"Video {v['external_video_id']}")[:120],
                        "niche": niche.value,
                        "source": "yt_dlp_niche_sample",
                        "source_url": v.get("url"),
                        "is_demo": True,
                        "video_count": 1,
                        "total_views": v.get("view_count"),
                        "total_likes": v.get("like_count"),
                        "total_comments": v.get("comment_count"),
                        "total_shares": v.get("share_count"),
                        "creator_count": 1,
                        "median_views_per_video": float(v["view_count"]) if v.get("view_count") is not None else None,
                        "captured_at": v["collected_at"],
                    }
                )
            if len(niche_trends) >= limit_for_niche:
                break

        out_file = trend_dir / f"{niche.value}.json"
        out_file.write_text(json.dumps(niche_trends, ensure_ascii=False, indent=2), encoding="utf-8")
        counts[niche.value] = len(niche_trends)

    return counts


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    demo_dir = root / "datasets" / "demo_channels"
    trend_dir = root / "datasets" / "trend_seeds"

    trend_counts = build_trend_seeds(demo_dir, trend_dir)
    print("Built trend_seeds:", trend_counts, f"(total={sum(trend_counts.values())})")

    ch_total = 0
    vid_total = 0
    for ch_file in sorted((demo_dir / "channels").glob("*.json")):
        ch_total += import_channels(ch_file, is_demo=True)
        vid_file = demo_dir / "videos" / ch_file.name
        if vid_file.exists():
            vid_total += import_videos(vid_file, channel_username=ch_file.stem, is_demo=True)

    tr_total = 0
    for tr_file in sorted(trend_dir.glob("*.json")):
        tr_total += import_trends(tr_file, is_demo=True)

    print(f"Imported into Supabase: {ch_total} channels, {vid_total} videos, {tr_total} trends.")


if __name__ == "__main__":
    main()
