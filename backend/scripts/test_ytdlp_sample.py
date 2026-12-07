import asyncio
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))

from app.collectors.ytdlp_collector import YtdlpAdapter
from app.schemas.contracts import Niche


async def main() -> None:
    samples = [
        (Niche.TECH_AI, "openai"),
        (Niche.EDUCATION_SKILLS, "teded"),
        (Niche.LIFESTYLE_REVIEW, "mkbhd"),
    ]
    for niche, username in samples:
        adapter = YtdlpAdapter(niche=niche, sleep_sec=1.5)
        print(f"\n=== Testing {niche.value}: @{username} ===")
        try:
            channel = await adapter.get_channel(username)
            print("Channel:", channel.model_dump(mode="json"))
            videos = await adapter.list_videos(username, limit=2)
            print(f"Videos fetched: {len(videos)}")
            for v in videos:
                print(
                    {
                        "id": v.external_video_id,
                        "duration_sec": v.duration_sec,
                        "view_count": v.view_count,
                        "like_count": v.like_count,
                        "comment_count": v.comment_count,
                        "share_count": v.share_count,
                        "audio_id": v.audio_id,
                        "hashtags_count": len(v.hashtags),
                        "completeness": v.completeness_status.value,
                    }
                )
        except Exception as exc:
            print(f"ERROR for @{username}: {type(exc).__name__}: {exc}")


if __name__ == "__main__":
    asyncio.run(main())
