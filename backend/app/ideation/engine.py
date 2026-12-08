import json
import os
import time
from typing import Sequence
from uuid import UUID

from google import genai
from google.genai import types

from app.ideation.validator import filter_and_audit_ideas
from app.schemas.contracts import (
    ChannelDNA,
    IdeaObjective,
    IdeaRecommendation,
    ProductionDifficulty,
    TrendFitResult,
)

GEMINI_MODEL = "gemini-3.5-flash-lite"


def call_gemini_with_retry(
    client: genai.Client,
    model: str,
    contents: str,
    config: types.GenerateContentConfig,
    max_attempts: int = 3,
):
    """Call Gemini with short backoff on transient 503/429 errors."""
    last_exc: Exception | None = None
    for attempt in range(max_attempts):
        try:
            return client.models.generate_content(
                model=model,
                contents=contents,
                config=config,
            )
        except Exception as exc:
            last_exc = exc
            msg = str(exc)
            if ("503" in msg or "429" in msg or "UNAVAILABLE" in msg) and attempt < max_attempts - 1:
                time.sleep(1.5 * (attempt + 1))
                continue
            raise
    raise last_exc  # type: ignore[misc]


def _generate_offline_candidates(
    dna: ChannelDNA,
    best_trends: Sequence[TrendFitResult],
    allowed_audio_ids: set[str],
    allowed_hashtags: set[str],
    allowed_video_ids: set[str],
) -> list[IdeaRecommendation]:
    default_audio = next(iter(sorted(allowed_audio_ids)), None)
    default_tags = sorted(allowed_hashtags)[:3]
    fallback_ev = sorted(allowed_video_ids)[:2]
    hooks = dna.voice_profile.hook_patterns or ["Hôm nay mình sẽ chia sẻ góc nhìn thực tế về chủ đề này"]
    objectives = [
        IdeaObjective.DISCOVERY,
        IdeaObjective.SAVES,
        IdeaObjective.COMMENTS,
        IdeaObjective.PRODUCT_INTEREST,
    ]

    candidates: list[IdeaRecommendation] = []
    for idx, trend in enumerate(best_trends[:5]):
        pillar = dna.pillars[idx % len(dna.pillars)]
        hook_example = hooks[idx % len(hooks)]
        ev_ids = pillar.representative_video_ids[:2] or fallback_ev
        candidates.append(
            IdeaRecommendation(
                title=f"[{pillar.label}] {trend.trend_name[:60]}",
                objective=objectives[idx % len(objectives)],
                content_pillar_id=pillar.id,
                trend_id=trend.trend_id,
                audio_id=default_audio,
                hashtags=default_tags,
                hook_3s=hook_example[:180],
                outline=[
                    f"Mở đầu (0-3s): {hook_example[:80]}",
                    f"Thân bài: Triển khai góc nhìn '{pillar.label}' gắn với trend '{trend.trend_name[:50]}'",
                    "Kết bài & CTA: Kêu gọi người xem bình luận trải nghiệm cá nhân",
                ],
                cta="Bạn đã thử cách này chưa? Bình luận bên dưới nhé!",
                production_difficulty=ProductionDifficulty.LOW,
                fit_explanation=trend.explanation,
                risk_notes=["Kiểm tra lại độ phù hợp ngữ cảnh trước khi quay."],
                evidence_video_ids=ev_ids,
            )
        )
    return candidates


def _generate_gemini_candidates(
    api_key: str,
    dna: ChannelDNA,
    best_trends: Sequence[TrendFitResult],
    allowed_audio_ids: set[str],
    allowed_hashtags: set[str],
    allowed_video_ids: set[str],
    max_ideas: int,
) -> list[IdeaRecommendation]:
    client = genai.Client(api_key=api_key)
    prompt_payload = {
        "channel_username": dna.channel_username,
        "niche": dna.niche.value,
        "pillars": [{"id": str(p.id) if p.id else None, "label": p.label, "share_pct": p.share_pct} for p in dna.pillars],
        "voice_hooks": dna.voice_profile.hook_patterns[:3],
        "trends": [{"trend_id": str(t.trend_id), "name": t.trend_name, "fit_score": t.trend_fit_score} for t in best_trends],
        "allowed_audio_ids": sorted(allowed_audio_ids)[:5],
        "allowed_hashtags": sorted(allowed_hashtags)[:10],
        "allowed_video_ids": sorted(allowed_video_ids)[:10],
        "count": min(max_ideas, len(best_trends)),
    }
    instruction = (
        "Bạn là trợ lý chiến lược TikTok cho TikPulse AI. Hãy sinh danh sách JSON gồm 3-5 ý tưởng video tiếng Việt "
        "theo đúng giọng văn của kênh. Chỉ được dùng trend_id, audio_id, hashtags và evidence_video_ids nằm trong danh sách cấp phép. "
        "Trả về JSON object có key 'ideas' là mảng các object khớp schema: "
        "{title, objective (discovery|saves|comments|product_interest), content_pillar_id, trend_id, audio_id, "
        "hashtags (list), hook_3s, outline (list 3 strings), cta, production_difficulty (low|medium|high), "
        "fit_explanation, risk_notes (list), evidence_video_ids (list)}.\n"
        f"Dữ liệu đầu vào:\n{json.dumps(prompt_payload, ensure_ascii=False)}"
    )

    t0 = time.perf_counter()
    resp = call_gemini_with_retry(
        client=client,
        model=GEMINI_MODEL,
        contents=instruction,
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            temperature=0.4,
        ),
    )
    _ = time.perf_counter() - t0
    data = json.loads(resp.text or "{}")
    raw_ideas = data.get("ideas", []) if isinstance(data, dict) else []
    return [IdeaRecommendation.model_validate(item) for item in raw_ideas]


def generate_grounded_ideas_with_meta(
    dna: ChannelDNA,
    top_trends: Sequence[TrendFitResult],
    allowed_audio_ids: set[str],
    allowed_hashtags: set[str],
    allowed_video_ids: set[str],
    max_ideas: int = 5,
) -> tuple[list[IdeaRecommendation], list[tuple[str, list[str]]], dict]:
    """Generate 3-5 grounded ideas and return (valid, rejected, meta) with actual provider."""
    best_trends = [t for t in top_trends if not t.is_anti_trend][:max_ideas]
    if not best_trends or not dna.pillars:
        return [], [], {
            "provider": "offline_fallback",
            "model_used": "offline_template_v1",
            "latency_sec": 0.0,
            "valid_count": 0,
            "rejected_count": 0,
            "fallback_reason": "No eligible trends or pillars",
        }

    allowed_trend_ids: set[UUID] = {t.trend_id for t in best_trends}
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    t0 = time.perf_counter()

    if api_key:
        try:
            gem_candidates = _generate_gemini_candidates(
                api_key=api_key,
                dna=dna,
                best_trends=best_trends,
                allowed_audio_ids=allowed_audio_ids,
                allowed_hashtags=allowed_hashtags,
                allowed_video_ids=allowed_video_ids,
                max_ideas=max_ideas,
            )
            valid, rejected = filter_and_audit_ideas(
                gem_candidates,
                allowed_trend_ids=allowed_trend_ids,
                allowed_audio_ids=allowed_audio_ids,
                allowed_hashtags=allowed_hashtags,
                allowed_video_ids=allowed_video_ids,
            )
            if valid:
                return valid, rejected, {
                    "provider": "gemini",
                    "model_used": GEMINI_MODEL,
                    "latency_sec": round(time.perf_counter() - t0, 2),
                    "valid_count": len(valid),
                    "rejected_count": len(rejected),
                    "fallback_reason": None,
                }
            fallback_reason = "Gemini returned 0 valid ideas after Citation Validator"
        except Exception as exc:
            msg = str(exc).replace(api_key, "***REDACTED***")
            fallback_reason = f"{type(exc).__name__}: {msg[:200]}"
    else:
        fallback_reason = "GEMINI_API_KEY not configured"

    off_candidates = _generate_offline_candidates(
        dna=dna,
        best_trends=best_trends,
        allowed_audio_ids=allowed_audio_ids,
        allowed_hashtags=allowed_hashtags,
        allowed_video_ids=allowed_video_ids,
    )
    valid, rejected = filter_and_audit_ideas(
        off_candidates,
        allowed_trend_ids=allowed_trend_ids,
        allowed_audio_ids=allowed_audio_ids,
        allowed_hashtags=allowed_hashtags,
        allowed_video_ids=allowed_video_ids,
    )
    return valid, rejected, {
        "provider": "offline_fallback",
        "model_used": "offline_template_v1",
        "latency_sec": round(time.perf_counter() - t0, 2),
        "valid_count": len(valid),
        "rejected_count": len(rejected),
        "fallback_reason": fallback_reason,
    }


def generate_grounded_ideas(
    dna: ChannelDNA,
    top_trends: Sequence[TrendFitResult],
    allowed_audio_ids: set[str],
    allowed_hashtags: set[str],
    allowed_video_ids: set[str],
    max_ideas: int = 5,
) -> tuple[list[IdeaRecommendation], list[tuple[str, list[str]]]]:
    valid, rejected, _ = generate_grounded_ideas_with_meta(
        dna=dna,
        top_trends=top_trends,
        allowed_audio_ids=allowed_audio_ids,
        allowed_hashtags=allowed_hashtags,
        allowed_video_ids=allowed_video_ids,
        max_ideas=max_ideas,
    )
    return valid, rejected
