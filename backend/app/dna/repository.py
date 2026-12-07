from app.core.supabase_client import supabase
from app.schemas.contracts import ChannelDNA


def save_channel_dna(
    channel_id: str,
    dna: ChannelDNA,
    ext_to_uuid: dict[str, str],
    taxonomy_embeddings: dict[str, list[float]] | None = None,
    analysis_job_id: str | None = None,
) -> tuple[int, int]:
    """Persist Content Pillars and Voice Profile to Supabase."""
    # Clear previous standalone DNA rows for this channel if no job_id
    if analysis_job_id is None:
        supabase.table("content_pillars").delete().eq("channel_id", channel_id).is_("analysis_job_id", "null").execute()
        supabase.table("voice_profiles").delete().eq("channel_id", channel_id).is_("analysis_job_id", "null").execute()

    pillar_rows = []
    for p in dna.pillars:
        rep_uuids = [ext_to_uuid[eid] for eid in p.representative_video_ids if eid in ext_to_uuid]
        row = {
            "channel_id": channel_id,
            "analysis_job_id": analysis_job_id,
            "label": p.label,
            "description": p.description,
            "share_pct": p.share_pct,
            "avg_engagement": p.avg_engagement,
            "representative_video_ids": rep_uuids,
            "confidence": p.confidence,
            "formula_version": "v1.0",
        }
        if taxonomy_embeddings and p.label in taxonomy_embeddings:
            row["centroid_embedding"] = taxonomy_embeddings[p.label]
        pillar_rows.append(row)

    if pillar_rows:
        supabase.table("content_pillars").insert(pillar_rows).execute()

    vp = dna.voice_profile
    ex_uuids = [ext_to_uuid[eid] for eid in vp.example_video_ids if eid in ext_to_uuid]
    vp_row = {
        "channel_id": channel_id,
        "analysis_job_id": analysis_job_id,
        "tone": vp.tone,
        "sentence_style": vp.sentence_style,
        "common_phrases": vp.common_phrases,
        "hook_patterns": vp.hook_patterns,
        "cta_patterns": vp.cta_patterns,
        "example_video_ids": ex_uuids,
    }
    supabase.table("voice_profiles").insert(vp_row).execute()

    return len(pillar_rows), 1
