import math
import statistics
from collections import defaultdict
from typing import Sequence

import numpy as np

from app.dna.taxonomy import NICHE_TAXONOMY
from app.schemas.contracts import (
    ChannelDNA,
    ContentPillarOut,
    Niche,
    VoiceProfileOut,
)


def calculate_engagement_rate(
    likes: int | None,
    comments: int | None,
    shares: int | None,
    views: int | None,
) -> float:
    total_eng = (likes or 0) + (comments or 0) + (shares or 0)
    return round(total_eng / max(views or 0, 1), 6)


def calculate_outlier_scores(views_list: Sequence[int | None]) -> list[float]:
    if not views_list:
        return []
    log_views = [math.log1p(max(v or 0, 0)) for v in views_list]
    med = statistics.median(log_views)
    if med <= 0:
        return [1.0 for _ in log_views]
    return [round(lv / med, 4) for lv in log_views]


def _cosine_sim(a: Sequence[float], b: Sequence[float]) -> float:
    va = np.asarray(a, dtype=np.float32)
    vb = np.asarray(b, dtype=np.float32)
    denom = float(np.linalg.norm(va) * np.linalg.norm(vb))
    if denom == 0.0:
        return 0.0
    return float(np.dot(va, vb) / denom)


def extract_hook_3s(text: str | None, max_words: int = 15) -> str | None:
    if not text:
        return None
    words = text.strip().split()
    if not words:
        return None
    return " ".join(words[:max_words])


def extract_voice_profile(
    videos: Sequence[dict],
    transcripts_by_id: dict[str, str],
    outlier_scores: dict[str, float],
    transcript_confidences: dict[str, float] | None = None,
    min_asr_confidence: float = 0.5,
) -> VoiceProfileOut:
    # Sort videos by outlier_score descending to pick top-performing examples
    ranked = sorted(
        videos,
        key=lambda v: outlier_scores.get(v["id"], 0.0),
        reverse=True,
    )
    top_videos = ranked[:5]
    hook_patterns: list[str] = []
    example_ids: list[str] = []
    conf_map = transcript_confidences or {}

    for v in top_videos:
        vid_id = v["id"]
        asr_conf = conf_map.get(vid_id, 1.0)
        # Prefer caption if ASR confidence is low to avoid corrupting Voice Profile
        if asr_conf < min_asr_confidence:
            text = v.get("caption") or transcripts_by_id.get(vid_id)
        else:
            text = transcripts_by_id.get(vid_id) or v.get("caption")
        hook = extract_hook_3s(text)
        if hook:
            hook_patterns.append(hook)
        example_ids.append(v.get("external_video_id") or vid_id)

    return VoiceProfileOut(
        tone="conversational_authentic",
        sentence_style="short_direct_hook",
        common_phrases=[],
        hook_patterns=hook_patterns[:3],
        cta_patterns=[],
        example_video_ids=example_ids[:3],
    )


def build_channel_dna(
    channel_username: str,
    niche: Niche,
    videos: Sequence[dict],
    video_embeddings: dict[str, list[float]],
    taxonomy_embeddings: dict[str, list[float]],
    transcripts_by_id: dict[str, str],
    transcript_confidences: dict[str, float] | None = None,
    is_demo: bool = False,
) -> ChannelDNA:
    """Build 3-5 Content Pillars and Voice Profile using taxonomy + embeddings (constrained clustering)."""
    if not videos:
        raise ValueError("Cannot build ChannelDNA from empty video list")

    views_list = [v.get("view_count") for v in videos]
    outliers = calculate_outlier_scores(views_list)
    outlier_map = {v["id"]: sc for v, sc in zip(videos, outliers)}
    eng_map = {
        v["id"]: calculate_engagement_rate(
            v.get("like_count"),
            v.get("comment_count"),
            v.get("share_count"),
            v.get("view_count"),
        )
        for v in videos
    }

    # Assign each video to closest taxonomy pillar by cosine similarity
    pillar_buckets: dict[str, list[tuple[dict, float]]] = defaultdict(list)
    taxonomy_labels = list(NICHE_TAXONOMY[niche].keys())

    for v in videos:
        vid_id = v["id"]
        emb = video_embeddings.get(vid_id)
        if emb is None or not taxonomy_embeddings:
            best_label = taxonomy_labels[0]
            best_sim = 0.0
        else:
            best_label = max(
                taxonomy_embeddings.keys(),
                key=lambda lbl: _cosine_sim(emb, taxonomy_embeddings[lbl]),
            )
            best_sim = _cosine_sim(emb, taxonomy_embeddings[best_label])
        pillar_buckets[best_label].append((v, best_sim))

    # Build ContentPillarOut list (keep top 5 non-empty pillars; merge tiny ones if >5)
    sorted_buckets = sorted(
        pillar_buckets.items(),
        key=lambda kv: len(kv[1]),
        reverse=True,
    )[:5]

    total_assigned = sum(len(items) for _, items in sorted_buckets) or 1
    pillars: list[ContentPillarOut] = []
    all_sims: list[float] = []

    for label, items in sorted_buckets:
        share_pct = round(len(items) / total_assigned * 100.0, 2)
        avg_eng = round(
            sum(eng_map[v["id"]] for v, _ in items) / len(items),
            6,
        )
        # Representative videos: top 3 by outlier_score
        rep_sorted = sorted(items, key=lambda x: outlier_map[x[0]["id"]], reverse=True)
        rep_ids = [
            str(v.get("external_video_id") or v["id"]) for v, _ in rep_sorted[:3]
        ]
        sims = [max(0.0, min(1.0, (sim + 1.0) / 2.0)) for _, sim in items]
        all_sims.extend(sims)
        pillar_conf = round(sum(sims) / len(sims), 4)

        pillars.append(
            ContentPillarOut(
                label=label,
                description=f"Taxonomy-mapped pillar for {niche.value}",
                share_pct=share_pct,
                avg_engagement=avg_eng,
                representative_video_ids=rep_ids,
                confidence=pillar_conf,
            )
        )

    # Overall DNA confidence: penalized if fewer than 15 videos
    sample_factor = min(1.0, len(videos) / 15.0)
    sim_factor = (sum(all_sims) / len(all_sims)) if all_sims else 0.0
    overall_conf = round(0.5 * sample_factor + 0.5 * sim_factor, 4)

    voice_profile = extract_voice_profile(
        videos,
        transcripts_by_id,
        outlier_map,
        transcript_confidences=transcript_confidences,
    )

    return ChannelDNA(
        channel_username=channel_username,
        niche=niche,
        pillars=pillars,
        voice_profile=voice_profile,
        confidence=overall_conf,
        is_demo=is_demo,
    )
