import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))

from app.core.supabase_client import supabase


def main() -> None:
    tech_users = ("mkbhd", "mrwhosetheboss", "linustech")
    for uname in tech_users:
        supabase.table("channels").update({"niche": "tech_ai"}).eq("username", uname).execute()

    entities = supabase.table("trend_entities").select("id, source_url, niche").execute().data
    updated = 0
    for e in entities:
        url = (e.get("source_url") or "").lower()
        if any(f"/@{u}" in url for u in tech_users) and e.get("niche") != "tech_ai":
            supabase.table("trend_entities").update({"niche": "tech_ai"}).eq("id", e["id"]).execute()
            supabase.table("trend_niches").delete().eq("trend_id", e["id"]).execute()
            supabase.table("trend_niches").insert({"trend_id": e["id"], "niche": "tech_ai"}).execute()
            updated += 1

    print(f"Updated {updated} trend_entities and trend_niches to tech_ai.")


if __name__ == "__main__":
    main()
