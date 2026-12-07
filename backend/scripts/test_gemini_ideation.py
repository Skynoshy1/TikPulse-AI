import os
import sys
import time
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()
sys.path.append(str(Path(__file__).resolve().parents[1]))

from app.core.supabase_client import supabase
from app.ideation.engine import GEMINI_MODEL, generate_grounded_ideas
from app.schemas.contracts import (
    ChannelDNA,
    ContentPillarOut,
    Niche,
    TrendFitResult,
    VoiceProfileOut,
)
from uuid import UUID


def main() -> None:
    has_key = bool(os.getenv("GEMINI_API_KEY", "").strip())
    print(f"GEMINI_API_KEY present: {has_key} | Model: {GEMINI_MODEL}")

    ch = supabase.table("channels").select("id, username, niche, is_demo").eq("username", "khoailangthang").limit(1).execute().data[0]
    pillars_rows = supabase.table("content_pillars").select("id, label, share_pct, representative_video_ids, confidence").eq("channel_id", ch["id"]).execute().data
    vp_rows = supabase.table("voice_profiles").select("tone, hook_patterns, example_video_ids").eq("channel_id", ch["id"]).limit(1).execute().data
    vids = supabase.table("videos").select("id, external_video_id, hashtags, audio_id").eq("channel_id", ch["id"]).limit(15).execute().data

    uuid_to_ext = {v["id"]: v["external_video_id"] for v in vids}
    allowed_vids = {v["external_video_id"] for v in vids}
    allowed_audio = {v["audio_id"] for v in vids if v.get("audio_id")}
    allowed_tags = {h.lstrip("#").lower() for v in vids for h in (v.get("hashtags") or []) if h} or {"lifestyle_review"}

    dna = ChannelDNA(
        channel_username=ch["username"],
        niche=Niche(ch["niche"]),
        pillars=[
            ContentPillarOut(
                id=UUID(p["id"]),
                label=p["label"],
                share_pct=p["share_pct"],
                representative_video_ids=[uuid_to_ext.get(u, u) for u in (p.get("representative_video_ids") or [])],
                confidence=p["confidence"],
            )
            for p in pillars_rows[:5]
        ],
        voice_profile=VoiceProfileOut(
            tone=vp_rows[0].get("tone") if vp_rows else "conversational_authentic",
            hook_patterns=(vp_rows[0].get("hook_patterns") or []) if vp_rows else [],
            example_video_ids=[uuid_to_ext.get(u, u) for u in ((vp_rows[0].get("example_video_ids") or []) if vp_rows else [])],
        ),
        confidence=0.85,
        is_demo=True,
    )

    trends_rows = supabase.table("trend_entities").select("id, name").eq("niche", "lifestyle_review").limit(5).execute().data
    trends = [
        TrendFitResult(
            trend_id=UUID(t["id"]),
            trend_name=t["name"],
            trend_score=0.65,
            trend_fit_score=0.65,
            opportunity_score=0.42,
            explanation="Matched lifestyle_review trend",
            is_anti_trend=False,
        )
        for t in trends_rows
    ]

    t0 = time.perf_counter()
    valid, rejected = generate_grounded_ideas(
        dna=dna,
        top_trends=trends,
        allowed_audio_ids=allowed_audio,
        allowed_hashtags=allowed_tags,
        allowed_video_ids=allowed_vids,
        max_ideas=3,
    )
    elapsed = time.perf_counter() - t0
    print(f"Elapsed: {elapsed:.2f}s | Valid ideas: {len(valid)} | Rejected: {len(rejected)}")
    for idx, idea in enumerate(valid, 1):
        print(f"\n{idx}. {idea.title}")
        print(f"   Hook: {idea.hook_3s}")
        print(f"   Outline: {idea.outline}")


if __name__ == "__main__":
    main()
