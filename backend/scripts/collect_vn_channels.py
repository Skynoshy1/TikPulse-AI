import asyncio
import json
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))

from app.collectors.ytdlp_collector import YtdlpAdapter
from app.schemas.contracts import Niche

VN_CANDIDATES: list[tuple[Niche, str]] = [
    # Tech & AI (VN)
    (Niche.TECH_AI, "vinhxo"),
    (Niche.TECH_AI, "duytham"),
    (Niche.TECH_AI, "relab"),
    # Education & Skills (VN)
    (Niche.EDUCATION_SKILLS, "khanhvy"),
    (Niche.EDUCATION_SKILLS, "hieutv"),
    # Lifestyle & Review (VN)
    (Niche.LIFESTYLE_REVIEW, "khoailangthang"),
    (Niche.LIFESTYLE_REVIEW, "tunpham"),
]


async def main() -> None:
    out_dir = Path(__file__).resolve().parents[2] / "datasets" / "demo_channels"
    (out_dir / "channels").mkdir(parents=True, exist_ok=True)
    (out_dir / "videos").mkdir(parents=True, exist_ok=True)

    succeeded = 0
    failed = 0
    total_videos = 0

    for niche, username in VN_CANDIDATES:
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
            print(f"[OK] @{username} ({niche.value}): {len(videos)} videos")
        except Exception as exc:
            failed += 1
            print(f"[ERR] @{username} ({niche.value}): {type(exc).__name__}")

    print(f"\nVN Summary: {succeeded} succeeded, {failed} failed, {total_videos} total videos")


if __name__ == "__main__":
    asyncio.run(main())
