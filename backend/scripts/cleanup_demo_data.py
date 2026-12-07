import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))

from app.core.supabase_client import supabase


def main() -> None:
    # 1. Reassign @mkbhd and @mrwhosetheboss to tech_ai
    for uname in ("mkbhd", "mrwhosetheboss"):
        supabase.table("channels").update({"niche": "tech_ai"}).eq("username", uname).execute()
    print("Reassigned @mkbhd and @mrwhosetheboss to tech_ai.")

    # 2. Clean up old/test trend_entities not from yt_dlp_niche_sample
    old_res = (
        supabase.table("trend_entities")
        .select("id, name, source")
        .neq("source", "yt_dlp_niche_sample")
        .execute()
    )
    old_ids = [r["id"] for r in old_res.data]
    if old_ids:
        supabase.table("trend_entities").delete().in_("id", old_ids).execute()
    print(f"Cleaned up {len(old_ids)} old/non-seed trend_entities.")


if __name__ == "__main__":
    main()
