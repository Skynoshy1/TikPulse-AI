import os
import sys
import time
from pathlib import Path

import psutil
from sentence_transformers import SentenceTransformer

sys.path.append(str(Path(__file__).resolve().parents[1]))

from app.core.supabase_client import supabase
from app.nlp.normalizer import fuse_video_text

MODEL_NAME = "BAAI/bge-m3"


def get_rss_mb() -> float:
    return psutil.Process(os.getpid()).memory_info().rss / (1024 * 1024)


def main() -> None:
    # Fetch 15 @khoailangthang + 5 @openai videos + their transcripts
    ch_res = (
        supabase.table("channels")
        .select("id, username")
        .in_("username", ["khoailangthang", "openai"])
        .execute()
    )
    ch_map = {c["username"]: c["id"] for c in ch_res.data}

    khoai_vids = (
        supabase.table("videos")
        .select("id, external_video_id, caption, hashtags")
        .eq("channel_id", ch_map["khoailangthang"])
        .limit(15)
        .execute()
    ).data
    openai_vids = (
        supabase.table("videos")
        .select("id, external_video_id, caption, hashtags")
        .eq("channel_id", ch_map["openai"])
        .limit(5)
        .execute()
    ).data

    videos = khoai_vids + openai_vids
    vid_ids = [v["id"] for v in videos]

    tr_res = (
        supabase.table("transcripts")
        .select("video_id, raw_text")
        .in_("video_id", vid_ids)
        .execute()
    )
    tr_map = {t["video_id"]: t.get("raw_text") for t in tr_res.data}

    texts: list[str] = []
    valid_videos: list[dict] = []
    for v in videos:
        fused = fuse_video_text(v.get("caption"), v.get("hashtags"), tr_map.get(v["id"]))
        if fused:
            texts.append(fused)
            valid_videos.append(v)

    print(f"Prepared {len(texts)} fused texts for embedding.")
    mem_before = get_rss_mb()
    t0 = time.perf_counter()
    model = SentenceTransformer(MODEL_NAME)
    load_sec = time.perf_counter() - t0
    mem_after = get_rss_mb()
    print(f"Model: {MODEL_NAME} | Load time: {load_sec:.2f}s | RSS before: {mem_before:.1f} MB | RSS after: {mem_after:.1f} MB (+{mem_after - mem_before:.1f} MB)")

    t1 = time.perf_counter()
    embeddings = model.encode(texts, batch_size=8, normalize_embeddings=True)
    encode_sec = time.perf_counter() - t1
    print(f"Encoded {len(texts)} texts in {encode_sec:.2f}s | Dim: {len(embeddings[0])}")

    t2 = time.perf_counter()
    for v, emb in zip(valid_videos, embeddings):
        supabase.table("video_features").upsert(
            {
                "video_id": v["id"],
                "embedding": emb.tolist(),
                "embedding_model": MODEL_NAME,
            },
            on_conflict="video_id",
        ).execute()
    db_sec = time.perf_counter() - t2
    print(f"Upserted {len(valid_videos)} embeddings to Supabase video_features in {db_sec:.2f}s")

    # Verify read-back from Supabase
    check_res = (
        supabase.table("video_features")
        .select("video_id, embedding_model")
        .in_("video_id", [v["id"] for v in valid_videos])
        .execute()
    )
    print(f"Verified {len(check_res.data)}/{len(valid_videos)} rows in Supabase video_features.")


if __name__ == "__main__":
    main()
