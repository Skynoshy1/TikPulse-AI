from uuid import uuid4

from app.matching.scorer import score_trend_fit
from app.schemas.contracts import LifecycleStage, TrendScoreOut, TrendType
from app.trends.scoring import score_niche_trends


def test_score_niche_trends_single_vs_multi_snapshot() -> None:
    items = [
        {
            "id": str(uuid4()),
            "name": "#ai_workflow",
            "type": "hashtag",
            "snapshots": [
                {"captured_at": "2026-12-01T00:00:00Z", "video_count": 10, "total_views": 10000, "creator_count": 8, "total_likes": 800},
                {"captured_at": "2026-12-02T00:00:00Z", "video_count": 20, "total_views": 30000, "creator_count": 15, "total_likes": 2500},
                {"captured_at": "2026-12-03T00:00:00Z", "video_count": 90, "total_views": 600000, "creator_count": 70, "total_likes": 55000},
            ],
        },
        {
            "id": str(uuid4()),
            "name": "#single_snap",
            "type": "topic",
            "snapshots": [
                {"captured_at": "2026-12-03T00:00:00Z", "video_count": 5, "total_views": 5000, "creator_count": 5, "total_likes": 200},
            ],
        },
    ]

    scores = score_niche_trends(items)
    assert len(scores) == 2
    assert scores[0].confidence == 0.85
    assert scores[0].lifecycle_stage in {LifecycleStage.EMERGING, LifecycleStage.RISING}
    assert scores[1].confidence == 0.35  # single snapshot -> low confidence
    assert scores[0].formula_version == "v1.0"


def test_score_trend_fit_and_anti_trend() -> None:
    good_trend = TrendScoreOut(
        trend_id=uuid4(),
        trend_name="#ai_workflow",
        trend_type=TrendType.HASHTAG,
        velocity_score=0.9,
        acceleration_score=0.8,
        trend_score=0.85,
        lifecycle_stage=LifecycleStage.RISING,
        confidence=0.85,
    )
    fit = score_trend_fit(
        trend=good_trend,
        trend_embedding=[1.0, 0.0, 0.0],
        pillar_embeddings=[[0.95, 0.05, 0.0]],
    )
    assert fit.is_anti_trend is False
    assert fit.trend_fit_score > 0.7
    assert "semantic_similarity" in fit.components

    declining_trend = TrendScoreOut(
        trend_id=uuid4(),
        trend_name="#old_meme",
        trend_type=TrendType.FORMAT,
        velocity_score=0.1,
        acceleration_score=0.0,
        trend_score=0.2,
        lifecycle_stage=LifecycleStage.DECLINING,
        confidence=0.8,
    )
    anti = score_trend_fit(
        trend=declining_trend,
        trend_embedding=[1.0, 0.0, 0.0],
        pillar_embeddings=[[1.0, 0.0, 0.0]],
    )
    assert anti.is_anti_trend is True
    assert anti.anti_trend_reason is not None
