import json
from collections import defaultdict
from pathlib import Path


def main() -> None:
    demo_dir = Path(__file__).resolve().parents[2] / "datasets" / "demo_channels"
    fields = [
        "caption",
        "hashtags",
        "audio_id",
        "duration_sec",
        "view_count",
        "like_count",
        "comment_count",
        "share_count",
    ]
    niche_totals: dict[str, int] = defaultdict(int)
    niche_present: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))

    for ch_file in sorted((demo_dir / "channels").glob("*.json")):
        ch = json.loads(ch_file.read_text(encoding="utf-8"))
        niche = ch["niche"]
        vid_file = demo_dir / "videos" / ch_file.name
        if not vid_file.exists():
            continue
        videos = json.loads(vid_file.read_text(encoding="utf-8"))
        for v in videos:
            niche_totals[niche] += 1
            for f in fields:
                val = v.get(f)
                if f == "hashtags":
                    if isinstance(val, list) and len(val) > 0:
                        niche_present[niche][f] += 1
                elif val is not None and val != "":
                    niche_present[niche][f] += 1

    print("=== DATA QUALITY REPORT ===")
    for niche, total in sorted(niche_totals.items()):
        print(f"\nNiche: {niche} (total_videos={total})")
        for f in fields:
            cnt = niche_present[niche][f]
            pct = (cnt / total * 100.0) if total else 0.0
            print(f"  - {f}: {cnt}/{total} ({pct:.1f}%)")


if __name__ == "__main__":
    main()
