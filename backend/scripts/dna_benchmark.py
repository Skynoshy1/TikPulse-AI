import sys
import time
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))

from app.core.supabase_client import supabase
from app.dna.embedder import encode_and_cache_videos, get_embedding_model
from app.dna.engine import build_channel_dna
from app.dna.taxonomy import NICHE_TAXONOMY
from app.nlp.normalizer import fuse_video_text
from app.schemas.contracts import Niche


def main() -> None:
    ch = (
        supabase.table("channels")
        .select("id, username, niche, is_demo")
        .eq("username", "khoailangthang")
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
        .select("video_id, raw_text")
        .in_("video_id", [v["id"] for v in videos])
        .execute()
    )
    tr_map = {t["video_id"]: t.get("raw_text") or "" for t in tr_res.data}

    fused_texts = {
        v["id"]: fuse_video_text(v.get("caption"), v.get("hashtags"), tr_map.get(v["id"]))
        for v in videos
    }

    t0 = time.perf_counter()
    vid_embs = encode_and_cache_videos(videos, fused_texts, batch_size=16)
    emb_sec = time.perf_counter() - t0

    # Encode taxonomy labels (5 short strings)
    t1 = time.perf_counter()
    model = get_embedding_model()
    tax_texts = [f"{lbl}: {', '.join(kws)}" for lbl, kws in NICHE_TAXONOMY[niche].items()]
    tax_vecs = model.encode(tax_texts, batch_size=8, normalize_embeddings=True)
    tax_embs = {lbl: vec.tolist() for lbl, vec in zip(NICHE_TAXONOMY[niche].keys(), tax_vecs)}
    tax_sec = time.perf_counter() - t1

    t2 = time.perf_counter()
    dna = build_channel_dna(
        channel_username=ch["username"],
        niche=niche,
        videos=videos,
        video_embeddings=vid_embs,
        taxonomy_embeddings=tax_embs,
        transcripts_by_id=tr_map,
        is_demo=ch["is_demo"],
    )
    dna_sec = time.perf_counter() - t2

    print(f"=== @khoailangthang DNA BENCHMARK ===")
    print(f"Video embedding (cached) time: {emb_sec:.2f}s")
    print(f"Taxonomy encode time (incl. warm model): {tax_sec:.2f}s")
    print(f"DNA clustering + Voice Profile time: {dna_sec:.4f}s")
    print(f"Overall DNA Confidence: {dna.confidence}")
    print("\nContent Pillars:")
    for p in dna.pillars:
        print(f"  - {p.label}: {p.share_pct}% | avg_eng={p.avg_engagement:.4f} | conf={p.confidence} | reps={p.representative_video_ids}")
    print("\nVoice Profile Hook Patterns:")
    for h in dna.voice_profile.hook_patterns:
        print(f"  - {h}")


if __name__ == "__main__":
    main()
