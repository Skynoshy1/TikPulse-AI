import asyncio
import json
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))

from app.collectors.ytdlp_collector import YtdlpAdapter
from app.schemas.contracts import Niche

CANDIDATES: list[tuple[Niche, str]] = [
    # Tech & AI
    (Niche.TECH_AI, "openai"),
    (Niche.TECH_AI, "google"),
    (Niche.TECH_AI, "microsoft"),
    (Niche.TECH_AI, "nvidia"),
    (Niche.TECH_AI, "anthropicai"),
    # Education & Skills
    (Niche.EDUCATION_SKILLS, "duolingo"),
    (Niche.EDUCATION_SKILLS, "khanacademy"),
    (Niche.EDUCATION_SKILLS, "nasa"),
    (Niche.EDUCATION_SKILLS, "natgeo"),
    (Niche.EDUCATION_SKILLS, "bbcnews"),
    # Lifestyle & Review
    (Niche.LIFESTYLE_REVIEW, "mkbhd"),
    (Niche.LIFESTYLE_REVIEW, "mrwhosetheboss"),
    (Niche.LIFESTYLE_REVIEW, "unboxtherapy"),
    (Niche.LIFESTYLE_REVIEW, "linustech"),
    (Niche.LIFESTYLE_REVIEW, "zachking"),
]


async def main() -> None:
    out_dir = Path(__file__).resolve().parents[2] / "datasets" / "demo_channels"
    (out_dir / "channels").mkdir(parents=True, exist_ok=True)
    (out_dir / "videos").mkdir(parents=True, exist_ok=True)

    succeeded = 0
    failed = 0
    total_videos = 0
    audio_values: set[str] = set()

    for niche, username in CANDIDATES:
        adapter = YtdlpAdapter(niche=niche, sleep_sec=1.0)
        try:
            channel = await adapter.get_channel(username)
            videos = await adapter.list_videos(username, limit=15)
            if len(videos) < 5:
                print(f"[SKIP] @{username} ({niche.value}): only {len(videos)} videos")
                failed += 1
                continue

            (out_dir / "channels" / f"{username}.json").write_text(
                json.dumps(channel.model_dump(mode="json"), ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
            (out_dir / "videos" / f"{username}.json").write_text(
                json.dumps([v.model_dump(mode="json") for v in videos], ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
            succeeded += 1
            total_videos += len(videos)
            for v in videos:
                if v.audio_id:
                    audio_values.add(v.audio_id)
            print(f"[OK] @{username} ({niche.value}): {len(videos)} videos")
        except Exception as exc:
            failed += 1
            print(f"[ERR] @{username} ({niche.value}): {type(exc).__name__}")

    print(f"\nSummary: {succeeded} succeeded, {failed} failed, {total_videos} total videos")
    print(f"Sample audio_id values ({len(audio_values)} unique): {list(audio_values)[:10]}")


if __name__ == "__main__":
    asyncio.run(main())
