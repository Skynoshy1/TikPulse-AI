from typing import Sequence

from sentence_transformers import SentenceTransformer

from app.core.supabase_client import supabase
from app.dna.taxonomy import NICHE_TAXONOMY
from app.schemas.contracts import Niche

MODEL_NAME = "BAAI/bge-m3"
_MODEL_CACHE: dict[str, SentenceTransformer] = {}
_TAXONOMY_EMB_CACHE: dict[Niche, dict[str, list[float]]] = {}


def get_embedding_model(model_name: str = MODEL_NAME) -> SentenceTransformer:
    """Keep embedding model warm in worker memory."""
    if model_name not in _MODEL_CACHE:
        _MODEL_CACHE[model_name] = SentenceTransformer(model_name)
    return _MODEL_CACHE[model_name]


def get_taxonomy_embeddings(
    niche: Niche,
    model_name: str = MODEL_NAME,
) -> dict[str, list[float]]:
    """Return cached taxonomy pillar embeddings for a niche."""
    if niche not in _TAXONOMY_EMB_CACHE:
        model = get_embedding_model(model_name)
        labels = list(NICHE_TAXONOMY[niche].keys())
        texts = [f"{lbl}: {', '.join(NICHE_TAXONOMY[niche][lbl])}" for lbl in labels]
        vecs = model.encode(texts, batch_size=8, normalize_embeddings=True)
        _TAXONOMY_EMB_CACHE[niche] = {lbl: vec.tolist() for lbl, vec in zip(labels, vecs)}
    return _TAXONOMY_EMB_CACHE[niche]


def encode_and_cache_videos(
    videos: Sequence[dict],
    fused_texts: dict[str, str],
    batch_size: int = 16,
    model_name: str = MODEL_NAME,
) -> dict[str, list[float]]:
    """Return embeddings for videos, using Supabase cache and batch-upserting only new ones."""
    vid_ids = [v["id"] for v in videos]
    if not vid_ids:
        return {}

    existing_res = (
        supabase.table("video_features")
        .select("video_id, embedding, embedding_model")
        .in_("video_id", vid_ids)
        .execute()
    )
    cached: dict[str, list[float]] = {}
    for row in existing_res.data:
        if row.get("embedding") is not None and row.get("embedding_model") == model_name:
            emb = row["embedding"]
            if isinstance(emb, str):
                emb = [float(x) for x in emb.strip("[]").split(",")]
            cached[row["video_id"]] = emb

    to_encode = [v for v in videos if v["id"] not in cached and fused_texts.get(v["id"])]
    if to_encode:
        model = get_embedding_model(model_name)
        texts = [fused_texts[v["id"]] for v in to_encode]
        new_embs = model.encode(texts, batch_size=batch_size, normalize_embeddings=True)

        upsert_rows = []
        for v, emb in zip(to_encode, new_embs):
            vec = emb.tolist()
            cached[v["id"]] = vec
            upsert_rows.append(
                {
                    "video_id": v["id"],
                    "embedding": vec,
                    "embedding_model": model_name,
                }
            )
        # Single batch upsert instead of N sequential HTTP calls
        supabase.table("video_features").upsert(upsert_rows, on_conflict="video_id").execute()

    return cached
