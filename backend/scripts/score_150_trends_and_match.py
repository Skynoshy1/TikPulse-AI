import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))

from app.core.supabase_client import supabase
from app.dna.embedder import get_embedding_model
from app.matching.scorer import score_trend_fit
from app.schemas.contracts import Niche
from app.trends.scoring import score_niche_trends


def _parse_vec(val) -> list[float] | None:
    if val is None:
        return None
    if isinstance(val, list):
        return [float(x) for x in val]
    if isinstance(val, str):
        return [float(x) for x in val.strip("[]").split(",")]
    return None


def main() -> None:
    all_scores_to_insert: list[dict] = []
    scored_by_niche: dict[str, list] = {}
    trend_emb_map: dict[str, list[float]] = {}

    model = get_embedding_model()

    for niche in Niche:
        entities = (
            supabase.table("trend_entities")
            .select("id, type, name, niche, embedding")
            .eq("niche", niche.value)
            .execute()
        ).data
        if not entities:
            continue

        # Encode missing trend_entities embeddings in batch
        missing = [e for e in entities if e.get("embedding") is None]
        if missing:
            vecs = model.encode([e["name"] for e in missing], batch_size=16, normalize_embeddings=True)
            for e, vec in zip(missing, vecs):
                v_list = vec.tolist()
                e["embedding"] = v_list
                supabase.table("trend_entities").update({"embedding": v_list}).eq("id", e["id"]).execute()

        for e in entities:
            parsed = _parse_vec(e.get("embedding"))
            if parsed is not None:
                trend_emb_map[e["id"]] = parsed

        entity_ids = [e["id"] for e in entities]
        snaps = (
            supabase.table("trend_snapshots")
            .select("trend_id, captured_at, video_count, total_views, total_likes, total_comments, total_shares, creator_count")
            .in_("trend_id", entity_ids)
            .execute()
        ).data

        snap_map: dict[str, list[dict]] = {eid: [] for eid in entity_ids}
        for s in snaps:
            snap_map[s["trend_id"]].append(s)

        items = [
            {
                "id": e["id"],
                "name": e["name"],
                "type": e["type"],
                "snapshots": snap_map[e["id"]],
            }
            for e in entities
        ]

        scores = score_niche_trends(items)
        scored_by_niche[niche.value] = scores

        for sc in scores:
            all_scores_to_insert.append(
                {
                    "trend_id": str(sc.trend_id),
                    "velocity_score": sc.velocity_score,
                    "acceleration_score": sc.acceleration_score,
                    "saturation_penalty": sc.saturation_penalty,
                    "trend_score": sc.trend_score,
                    "lifecycle_stage": sc.lifecycle_stage.value,
                    "confidence": sc.confidence,
                    "formula_version": sc.formula_version,
                }
            )

    if all_scores_to_insert:
        supabase.table("trend_scores").insert(all_scores_to_insert).execute()

    print(f"Scored and saved {len(all_scores_to_insert)} records to Supabase trend_scores.")

    # Match @khoailangthang DNA against lifestyle_review trends
    ch = (
        supabase.table("channels")
        .select("id, username, niche")
        .eq("username", "khoailangthang")
        .limit(1)
        .execute()
    ).data[0]

    pillars = (
        supabase.table("content_pillars")
        .select("label, centroid_embedding")
        .eq("channel_id", ch["id"])
        .execute()
    ).data
    pillar_embs = [_parse_vec(p["centroid_embedding"]) for p in pillars if p.get("centroid_embedding")]
    pillar_embs = [pe for pe in pillar_embs if pe is not None]

    fit_results = [
        score_trend_fit(
            trend=sc,
            trend_embedding=trend_emb_map.get(str(sc.trend_id)),
            pillar_embeddings=pillar_embs,
        )
        for sc in scored_by_niche.get(ch["niche"], [])
    ]

    best_fits = sorted(
        [r for r in fit_results if not r.is_anti_trend],
        key=lambda r: r.opportunity_score,
        reverse=True,
    )[:5]
    anti_trends = sorted(
        [r for r in fit_results if r.is_anti_trend],
        key=lambda r: r.trend_score,
        reverse=True,
    )[:5]

    print(f"\n=== TOP 5 BEST-FIT TRENDS FOR @{ch['username']} ({ch['niche']}) ===")
    for r in best_fits:
        print(f"  - {r.trend_name[:60]} | opp={r.opportunity_score:.4f} | fit={r.trend_fit_score:.4f} | trend={r.trend_score:.4f}")

    print(f"\n=== TOP 5 ANTI-TRENDS FOR @{ch['username']} ===")
    for r in anti_trends:
        print(f"  - {r.trend_name[:60]} | trend={r.trend_score:.4f} | fit={r.trend_fit_score:.4f} | reason={r.anti_trend_reason}")


if __name__ == "__main__":
    main()
