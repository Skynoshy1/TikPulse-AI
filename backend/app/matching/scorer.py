from typing import Sequence
from uuid import UUID

import numpy as np

from app.schemas.contracts import LifecycleStage, TrendFitResult, TrendScoreOut


def _cosine_sim(a: Sequence[float], b: Sequence[float]) -> float:
    va = np.asarray(a, dtype=np.float32)
    vb = np.asarray(b, dtype=np.float32)
    denom = float(np.linalg.norm(va) * np.linalg.norm(vb))
    if denom == 0.0:
        return 0.0
    return float(np.dot(va, vb) / denom)


def score_trend_fit(
    trend: TrendScoreOut,
    trend_embedding: Sequence[float] | None,
    pillar_embeddings: Sequence[Sequence[float]],
    audience_intent_fit: float | None = None,
    format_capability_fit: float = 0.75,
    brand_safety_fit: float = 0.9,
    production_feasibility: float = 0.8,
    novelty: float = 0.7,
) -> TrendFitResult:
    """Compute explainable Trend-Fit Score and Anti-Trend classification."""
    if trend_embedding is not None and pillar_embeddings:
        sims = [max(0.0, _cosine_sim(trend_embedding, pe)) for pe in pillar_embeddings]
        sem_sim = max(sims)
    else:
        sem_sim = 0.5

    intent_fit = audience_intent_fit if audience_intent_fit is not None else min(1.0, sem_sim * 1.1)

    fit_score = (
        0.30 * sem_sim
        + 0.20 * intent_fit
        + 0.15 * format_capability_fit
        + 0.15 * brand_safety_fit
        + 0.10 * production_feasibility
        + 0.10 * novelty
    )
    fit_score = round(max(0.0, min(1.0, fit_score)), 4)
    opp_score = round(trend.trend_score * fit_score * trend.confidence, 4)

    components = {
        "semantic_similarity": round(sem_sim, 4),
        "audience_intent_fit": round(intent_fit, 4),
        "format_capability_fit": round(format_capability_fit, 4),
        "brand_safety_fit": round(brand_safety_fit, 4),
        "production_feasibility": round(production_feasibility, 4),
        "novelty": round(novelty, 4),
    }

    is_anti = False
    anti_reason: str | None = None
    if trend.lifecycle_stage == LifecycleStage.DECLINING:
        is_anti = True
        anti_reason = "Trend đang ở giai đoạn Declining (suy giảm hoặc bão hòa cao)."
    elif sem_sim < 0.35 or fit_score < 0.45:
        is_anti = True
        anti_reason = "Mức độ tương đồng với Content Pillars thấp, dễ làm lệch định vị kênh."
    elif brand_safety_fit < 0.50:
        is_anti = True
        anti_reason = "Rủi ro an toàn thương hiệu cao."

    explanation = (
        f"Trend '{trend.trend_name}' ({trend.lifecycle_stage.value}) đạt Trend Score {trend.trend_score:.2f} "
        f"và Trend-Fit {fit_score:.2f} (Semantic={sem_sim:.2f}, Confidence={trend.confidence:.2f})."
    )

    return TrendFitResult(
        trend_id=trend.trend_id or UUID("00000000-0000-0000-0000-000000000000"),
        trend_name=trend.trend_name,
        trend_score=trend.trend_score,
        trend_fit_score=fit_score,
        opportunity_score=opp_score,
        components=components,
        explanation=explanation,
        is_anti_trend=is_anti,
        anti_trend_reason=anti_reason,
    )
