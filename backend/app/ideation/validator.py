from uuid import UUID

from app.schemas.contracts import IdeaRecommendation


def validate_idea_citations(
    idea: IdeaRecommendation,
    allowed_trend_ids: set[UUID],
    allowed_audio_ids: set[str],
    allowed_hashtags: set[str],
    allowed_video_ids: set[str],
) -> list[str]:
    """Return a list of citation/structure errors; empty list means valid (OBJ-3, RN-02)."""
    errors: list[str] = []

    if idea.trend_id not in allowed_trend_ids:
        errors.append(f"Invalid trend_id: {idea.trend_id}")

    if idea.audio_id is not None and idea.audio_id not in allowed_audio_ids:
        errors.append(f"Invalid audio_id: {idea.audio_id}")

    for tag in idea.hashtags:
        clean_tag = tag.lstrip("#").lower()
        if clean_tag not in allowed_hashtags:
            errors.append(f"Unapproved hashtag: {tag}")

    if not idea.evidence_video_ids:
        errors.append("Missing evidence_video_ids")
    else:
        for vid in idea.evidence_video_ids:
            if vid not in allowed_video_ids:
                errors.append(f"Invalid evidence_video_id: {vid}")

    if len(idea.outline) != 3 or any(not part.strip() for part in idea.outline):
        errors.append("Outline must have 3 non-empty parts")

    if not idea.hook_3s.strip() or len(idea.hook_3s) > 200:
        errors.append("hook_3s must be non-empty and <= 200 chars")

    return errors


def filter_and_audit_ideas(
    ideas: list[IdeaRecommendation],
    allowed_trend_ids: set[UUID],
    allowed_audio_ids: set[str],
    allowed_hashtags: set[str],
    allowed_video_ids: set[str],
) -> tuple[list[IdeaRecommendation], list[tuple[str, list[str]]]]:
    """Validate all ideas and separate valid vs rejected."""
    valid: list[IdeaRecommendation] = []
    rejected: list[tuple[str, list[str]]] = []
    seen_titles: set[str] = set()

    for idea in ideas:
        errs = validate_idea_citations(
            idea,
            allowed_trend_ids=allowed_trend_ids,
            allowed_audio_ids=allowed_audio_ids,
            allowed_hashtags=allowed_hashtags,
            allowed_video_ids=allowed_video_ids,
        )
        norm_title = idea.title.strip().lower()
        if norm_title in seen_titles:
            errs.append("Duplicate idea title")

        if errs:
            rejected.append((idea.title, errs))
        else:
            seen_titles.add(norm_title)
            valid.append(idea)

    return valid, rejected
