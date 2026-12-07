import sys
import time
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))

from app.core.supabase_client import supabase
from app.dna.embedder import encode_and_cache_videos, get_taxonomy_embeddings
from app.dna.engine import build_channel_dna
from app.dna.repository import save_channel_dna
from app.nlp.normalizer import fuse_video_text
from app.schemas.contracts import Niche


def run_for_channel(username: str) -> None:
    ch = (
        supabase.table("channels")
        .select("id, username, niche, is_demo")
        .eq("username", username)
        .limit(1)
        .execute()
    ).data[0]
    niche = Niche(ch["niche"])

    videos = (
        supabase.table("videos")
        .select("id, external_video_id, caption, hashtags, view_count, like_count, comment_count, share_count")
        .eq("channel_id", ch["id"])
        .limit(15)
        .execute()
    ).data

    tr_res = (
        supabase.table("transcripts")
        .select("video_id, raw_text, confidence")
        .in_("video_id", [v["id"] for v in videos])
        .execute()
    )
    tr_map = {t["video_id"]: t.get("raw_text") or "" for t in tr_res.data}
    conf_map = {
        t["video_id"]: float(t["confidence"])
        for t in tr_res.data
        if t.get("confidence") is not None
    }

    fused_texts = {
        v["id"]: fuse_video_text(v.get("caption"), v.get("hashtags"), tr_map.get(v["id"]))
        for v in videos
    }

    t0 = time.perf_counter()
    vid_embs = encode_and_cache_videos(videos, fused_texts, batch_size=16)
    emb_sec = time.perf_counter() - t0

    t1 = time.perf_counter()
    tax_embs = get_taxonomy_embeddings(niche)
    tax_sec = time.perf_counter() - t1

    t2 = time.perf_counter()
    dna = build_channel_dna(
        channel_username=ch["username"],
        niche=niche,
        videos=videos,
        video_embeddings=vid_embs,
        taxonomy_embeddings=tax_embs,
        transcripts_by_id=tr_map,
        transcript_confidences=conf_map,
        is_demo=ch["is_demo"],
    )
    dna_sec = time.perf_counter() - t2

    ext_to_uuid = {v["external_video_id"]: v["id"] for v in videos}
    n_pillars, n_vp = save_channel_dna(ch["id"], dna, ext_to_uuid, taxonomy_embeddings=tax_embs)

    print(f"\n=== @{username} ({niche.value}) ===")
    print(f"Timing: emb={emb_sec:.2f}s | tax={tax_sec:.2f}s | dna={dna_sec:.4f}s | saved={n_pillars} pillars, {n_vp} voice_profile")
    print(f"Confidence: {dna.confidence}")
    for p in dna.pillars:
        print(f"  - {p.label}: {p.share_pct}% (avg_eng={p.avg_engagement:.4f})")
    print(f"  Hooks: {dna.voice_profile.hook_patterns[:2]}")


def main() -> None:
    for user in ("openai", "duolingo", "khoailangthang"):
        run_for_channel(user)


if __name__ == "__main__":
    main()
