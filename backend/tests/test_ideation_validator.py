from uuid import uuid4

from app.ideation.engine import generate_grounded_ideas
from app.ideation.validator import validate_idea_citations
from app.schemas.contracts import (
    ChannelDNA,
    ContentPillarOut,
    IdeaObjective,
    IdeaRecommendation,
    Niche,
    ProductionDifficulty,
    TrendFitResult,
    VoiceProfileOut,
)


def test_citation_validator_catches_fabricated_ids() -> None:
    real_trend_id = uuid4()
    fake_trend_id = uuid4()

    bad_idea = IdeaRecommendation(
        title="Fake Idea",
        objective=IdeaObjective.DISCOVERY,
        trend_id=fake_trend_id,
        audio_id="fake_audio_999",
        hashtags=["approved_tag", "invented_tag"],
        hook_3s="Hook 3s",
        outline=["Part 1", "Part 2", "Part 3"],
        cta="Comment below",
        production_difficulty=ProductionDifficulty.LOW,
        fit_explanation="Fits well",
        evidence_video_ids=["fake_vid_1"],
    )

    errors = validate_idea_citations(
        bad_idea,
        allowed_trend_ids={real_trend_id},
        allowed_audio_ids={"real_audio_1"},
        allowed_hashtags={"approved_tag"},
        allowed_video_ids={"real_vid_1"},
    )
    assert len(errors) == 4
    assert any("Invalid trend_id" in e for e in errors)
    assert any("Invalid audio_id" in e for e in errors)
    assert any("Unapproved hashtag" in e for e in errors)
    assert any("Invalid evidence_video_id" in e for e in errors)


def test_generate_grounded_ideas_100_percent_traceable() -> None:
    dna = ChannelDNA(
        channel_username="khoailangthang",
        niche=Niche.LIFESTYLE_REVIEW,
        pillars=[
            ContentPillarOut(
                label="Food & Cafe Discovery",
                share_pct=50.0,
                representative_video_ids=["vid_1", "vid_2"],
                confidence=0.8,
            ),
            ContentPillarOut(
                label="Travel & Experience",
                share_pct=50.0,
                representative_video_ids=["vid_3"],
                confidence=0.8,
            ),
        ],
        voice_profile=VoiceProfileOut(
            tone="authentic",
            hook_patterns=["Mời mọi người cùng Khoai đi ăn thử món này nha"],
            example_video_ids=["vid_1"],
        ),
        confidence=0.85,
        is_demo=True,
    )

    trends = [
        TrendFitResult(
            trend_id=uuid4(),
            trend_name=f"Trend {i}",
            trend_score=0.7,
            trend_fit_score=0.8,
            opportunity_score=0.5,
            explanation="High semantic fit",
            is_anti_trend=False,
        )
        for i in range(4)
    ]

    valid, rejected = generate_grounded_ideas(
        dna=dna,
        top_trends=trends,
        allowed_audio_ids={"audio_vn_1"},
        allowed_hashtags={"amthuc", "dulich", "review"},
        allowed_video_ids={"vid_1", "vid_2", "vid_3"},
    )

    assert len(valid) == 4
    assert len(rejected) == 0
    for idea in valid:
        assert idea.trend_id in {t.trend_id for t in trends}
        assert idea.audio_id == "audio_vn_1"
        assert set(idea.hashtags).issubset({"amthuc", "dulich", "review"})
        assert set(idea.evidence_video_ids).issubset({"vid_1", "vid_2", "vid_3"})


def test_ideation_provider_three_cases(monkeypatch) -> None:
    from app.ideation import engine

    dna = ChannelDNA(
        channel_username="khoailangthang",
        niche=Niche.LIFESTYLE_REVIEW,
        pillars=[
            ContentPillarOut(
                label="Food & Cafe Discovery",
                share_pct=100.0,
                representative_video_ids=["vid_1"],
                confidence=0.8,
            )
        ],
        voice_profile=VoiceProfileOut(tone="authentic", hook_patterns=["Hook 1"], example_video_ids=["vid_1"]),
        confidence=0.85,
        is_demo=True,
    )
    t_id = uuid4()
    trends = [
        TrendFitResult(
            trend_id=t_id,
            trend_name="Trend A",
            trend_score=0.7,
            trend_fit_score=0.8,
            opportunity_score=0.5,
            explanation="Fit",
            is_anti_trend=False,
        )
    ]

    # Case 1: No API key -> offline_fallback
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    valid, _, meta = engine.generate_grounded_ideas_with_meta(
        dna, trends, {"audio_1"}, {"tag1"}, {"vid_1"}
    )
    assert len(valid) == 1
    assert meta["provider"] == "offline_fallback"
    assert meta["fallback_reason"] == "GEMINI_API_KEY not configured"

    # Case 2: Gemini raises error -> offline_fallback with sanitized reason
    monkeypatch.setenv("GEMINI_API_KEY", "secret_key_123")

    def _fail_gemini(**kwargs):
        raise RuntimeError("404 error with secret_key_123")

    monkeypatch.setattr(engine, "_generate_gemini_candidates", _fail_gemini)
    valid, _, meta = engine.generate_grounded_ideas_with_meta(
        dna, trends, {"audio_1"}, {"tag1"}, {"vid_1"}
    )
    assert len(valid) == 1
    assert meta["provider"] == "offline_fallback"
    assert "secret_key_123" not in meta["fallback_reason"]
    assert "***REDACTED***" in meta["fallback_reason"]

    # Case 3: Gemini succeeds & passes Citation Validator -> provider == "gemini"
    def _ok_gemini(**kwargs):
        return [
            IdeaRecommendation(
                title="Gemini Idea",
                objective=IdeaObjective.DISCOVERY,
                trend_id=t_id,
                audio_id="audio_1",
                hashtags=["tag1"],
                hook_3s="Hook hay",
                outline=["P1", "P2", "P3"],
                cta="CTA",
                production_difficulty=ProductionDifficulty.LOW,
                fit_explanation="Fit",
                evidence_video_ids=["vid_1"],
            )
        ]

    monkeypatch.setattr(engine, "_generate_gemini_candidates", _ok_gemini)
    valid, _, meta = engine.generate_grounded_ideas_with_meta(
        dna, trends, {"audio_1"}, {"tag1"}, {"vid_1"}
    )
    assert len(valid) == 1
    assert meta["provider"] == "gemini"
    assert meta["fallback_reason"] is None
