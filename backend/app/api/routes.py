import os
import re
from uuid import UUID, uuid4

from fastapi import APIRouter, BackgroundTasks, HTTPException, Query
from fastapi.responses import PlainTextResponse

from app.core.supabase_client import supabase
from app.ideation.engine import generate_grounded_ideas_with_meta
from app.ideation.trend_briefs import (
    build_trends_from_references,
    enrich_pillar_descriptions,
    enrich_trends_with_briefs,
    filter_ready_trends,
    generate_channel_diagnosis,
)
from app.matching.scorer import score_trend_fit
from app.reports.exporter import render_markdown_report
from app.workers.pipeline import run_live_analysis_pipeline
from app.collectors.reference_finder import find_reference_videos
from app.media.screenshot import get_cached_profile_screenshot
from app.media.thumbnails import get_video_thumbnail
from app.schemas.contracts import (
    AnalysisCreateRequest,
    AnalysisJobOut,
    AnalysisReport,
    AnalyzedVideoOut,
    ChannelDNA,
    ChannelSnapshot,
    ContentPillarOut,
    JobStatus,
    LifecycleStage,
    Niche,
    TrendScoreOut,
    TrendType,
    VoiceProfileOut,
)

router = APIRouter(prefix="/api", tags=["tikpulse"])


NICHE_VI_LABELS: dict[str, str] = {
    "tech_ai": "Công nghệ & AI",
    "education_skills": "Giáo dục & Kỹ năng",
    "lifestyle_review": "Đời sống & Review",
}

LIFECYCLE_VI_LABELS: dict[str, str] = {
    "Emerging": "Mới nổi",
    "Rising": "Đang tăng",
    "Peak": "Đang đạt đỉnh",
    "Declining": "Đang giảm",
}


def _parse_username(raw: str) -> str:
    text = raw.strip()
    m = re.search(r"tiktok\.com/@([0-9A-Za-z._]+)", text)
    if m:
        return m.group(1)
    return text.lstrip("@").split("/")[0].split("?")[0].strip()


@router.post("/analyses", response_model=AnalysisJobOut, status_code=202)
def create_analysis(payload: AnalysisCreateRequest, background_tasks: BackgroundTasks) -> AnalysisJobOut:
    clean_username = _parse_username(payload.channel_input)
    if not clean_username:
        raise HTTPException(status_code=422, detail="Vui lòng nhập TikTok @username hoặc URL hợp lệ.")

    # Deduplicate active jobs for the same channel (only if updated within last 5 minutes)
    from datetime import datetime, timedelta, timezone
    cutoff = (datetime.now(timezone.utc) - timedelta(minutes=5)).isoformat()
    active_res = (
        supabase.table("analysis_jobs")
        .select("id, status, current_step, progress_pct, is_demo")
        .eq("requested_username", clean_username)
        .in_("status", ["queued", "validating_channel", "collecting_videos", "transcribing_audio", "analyzing_dna"])
        .gte("created_at", cutoff)
        .limit(1)
        .execute()
    )
    if active_res.data and not payload.force_refresh:
        j = active_res.data[0]
        return AnalysisJobOut(
            job_id=UUID(j["id"]),
            status=JobStatus(j["status"]),
            current_step=j.get("current_step"),
            progress_pct=j.get("progress_pct", 0),
            is_demo=j.get("is_demo", False),
        )

    detected_niche = payload.niche.value if payload.niche else None
    if detected_niche is None:
        ch_res = (
            supabase.table("channels")
            .select("niche")
            .eq("username", clean_username)
            .limit(1)
            .execute()
        )
        if ch_res.data:
            detected_niche = ch_res.data[0].get("niche")

    job_id = str(uuid4())
    row = {
        "id": job_id,
        "status": JobStatus.QUEUED.value,
        "current_step": "Đang khởi tạo phân tích...",
        "progress_pct": 0,
        "requested_username": clean_username,
        "requested_niche": detected_niche,
        "is_demo": False,
    }
    supabase.table("analysis_jobs").insert(row).execute()
    background_tasks.add_task(run_live_analysis_pipeline, job_id, clean_username, payload.force_refresh)

    return AnalysisJobOut(
        job_id=UUID(job_id),
        status=JobStatus.QUEUED,
        current_step="Đang khởi tạo phân tích...",
        progress_pct=0,
        is_demo=False,
    )


@router.get("/analyses/{job_id}", response_model=AnalysisJobOut)
def get_analysis_status(job_id: UUID) -> AnalysisJobOut:
    res = (
        supabase.table("analysis_jobs")
        .select("id, status, current_step, progress_pct, error_code, error_message, is_demo")
        .eq("id", str(job_id))
        .limit(1)
        .execute()
    )
    if not res.data:
        raise HTTPException(status_code=404, detail="Analysis job not found")

    job = res.data[0]
    return AnalysisJobOut(
        job_id=UUID(job["id"]),
        status=JobStatus(job["status"]),
        current_step=job.get("current_step"),
        progress_pct=job.get("progress_pct", 0),
        error_code=job.get("error_code"),
        error_message=job.get("error_message"),
        is_demo=job.get("is_demo", False),
    )


@router.get("/trends")
def list_trends(
    niche: Niche = Query(...),
    limit: int = Query(default=20, ge=1, le=100),
) -> dict:
    res = (
        supabase.table("trend_entities")
        .select("id, type, external_id, name, niche, source, is_demo, last_seen_at")
        .eq("niche", niche.value)
        .order("last_seen_at", desc=True)
        .limit(limit)
        .execute()
    )
    return {"niche": niche.value, "items": res.data}


def _parse_vec(val) -> list[float] | None:
    if val is None:
        return None
    if isinstance(val, list):
        return [float(x) for x in val]
    if isinstance(val, str):
        return [float(x) for x in val.strip("[]").split(",")]
    return None


def _build_report_for_job(job_id: UUID) -> AnalysisReport:
    job_res = (
        supabase.table("analysis_jobs")
        .select("id, requested_username, requested_niche, is_demo, created_at")
        .eq("id", str(job_id))
        .limit(1)
        .execute()
    )
    if not job_res.data:
        raise HTTPException(status_code=404, detail="Analysis job not found")
    job = job_res.data[0]
    username = (job.get("requested_username") or "khoailangthang").lstrip("@")

    ch_res = (
        supabase.table("channels")
        .select("id, username, display_name, niche, follower_count, source, is_demo, last_collected_at")
        .eq("username", username)
        .limit(1)
        .execute()
    )
    if not ch_res.data:
        raise HTTPException(status_code=404, detail=f"Channel @{username} not found in database")
    ch = ch_res.data[0]
    niche = Niche(ch["niche"])

    pillars_rows = (
        supabase.table("content_pillars")
        .select("id, label, description, share_pct, avg_engagement, representative_video_ids, centroid_embedding, confidence")
        .eq("channel_id", ch["id"])
        .execute()
    ).data
    if not pillars_rows:
        raise HTTPException(status_code=404, detail=f"Channel DNA not yet computed for @{username}")

    vp_rows = (
        supabase.table("voice_profiles")
        .select("tone, sentence_style, common_phrases, hook_patterns, cta_patterns, example_video_ids")
        .eq("channel_id", ch["id"])
        .limit(1)
        .execute()
    ).data
    vp = vp_rows[0] if vp_rows else {}

    vids = (
        supabase.table("videos")
        .select("id, external_video_id, hashtags, audio_id, like_count")
        .eq("channel_id", ch["id"])
        .limit(20)
        .execute()
    ).data
    uuid_to_ext = {v["id"]: v["external_video_id"] for v in vids}
    allowed_video_ids = {v["external_video_id"] for v in vids}
    allowed_audio_ids = {v["audio_id"] for v in vids if v.get("audio_id")}
    allowed_hashtags = {h.lstrip("#").lower() for v in vids for h in (v.get("hashtags") or []) if h}
    if not allowed_hashtags:
        allowed_hashtags = {niche.value}

    likes_vals = [v["like_count"] for v in vids if v.get("like_count") is not None]
    total_likes = sum(likes_vals) if likes_vals else None

    pillars_out = [
        ContentPillarOut(
            id=UUID(p["id"]),
            label=p["label"],
            description=p.get("description"),
            share_pct=p["share_pct"],
            avg_engagement=p.get("avg_engagement"),
            representative_video_ids=[uuid_to_ext.get(uid, uid) for uid in (p.get("representative_video_ids") or [])],
            confidence=p["confidence"],
        )
        for p in pillars_rows[:5]
    ]
    pillar_embs = [_parse_vec(p.get("centroid_embedding")) for p in pillars_rows]
    pillar_embs = [pe for pe in pillar_embs if pe is not None]

    dna = ChannelDNA(
        channel_username=ch["username"],
        niche=niche,
        pillars=pillars_out,
        voice_profile=VoiceProfileOut(
            tone=vp.get("tone"),
            sentence_style=vp.get("sentence_style"),
            common_phrases=vp.get("common_phrases") or [],
            hook_patterns=vp.get("hook_patterns") or [],
            cta_patterns=vp.get("cta_patterns") or [],
            example_video_ids=[uuid_to_ext.get(uid, uid) for uid in (vp.get("example_video_ids") or [])],
        ),
        confidence=round(sum(p.confidence for p in pillars_out) / len(pillars_out), 4),
        is_demo=ch.get("is_demo", True),
    )

    trend_entities = (
        supabase.table("trend_entities")
        .select("id, type, name, source_url, embedding")
        .eq("niche", niche.value)
        .limit(50)
        .execute()
    ).data
    t_ids = [t["id"] for t in trend_entities]
    t_scores = (
        supabase.table("trend_scores")
        .select("trend_id, velocity_score, acceleration_score, saturation_penalty, trend_score, lifecycle_stage, confidence, formula_version")
        .in_("trend_id", t_ids)
        .execute()
    ).data if t_ids else []
    score_map = {s["trend_id"]: s for s in t_scores}

    fit_results = []
    for te in trend_entities:
        sc = score_map.get(te["id"])
        if not sc:
            continue
        t_out = TrendScoreOut(
            trend_id=UUID(te["id"]),
            trend_name=te["name"],
            trend_type=TrendType(te["type"]),
            velocity_score=sc["velocity_score"],
            acceleration_score=sc["acceleration_score"],
            saturation_penalty=sc["saturation_penalty"],
            trend_score=sc["trend_score"],
            lifecycle_stage=LifecycleStage(sc["lifecycle_stage"]),
            confidence=sc["confidence"],
            formula_version=sc["formula_version"],
        )
        fit_res = score_trend_fit(
            trend=t_out,
            trend_embedding=_parse_vec(te.get("embedding")),
            pillar_embeddings=pillar_embs,
        )
        fit_res.source_url = te.get("source_url")
        fit_res.trend_type = te["type"]
        fit_res.lifecycle_label = LIFECYCLE_VI_LABELS.get(sc["lifecycle_stage"], sc["lifecycle_stage"])
        if fit_res.is_anti_trend:
            fit_res.fit_label = "Không nên dùng"
        elif fit_res.trend_fit_score >= 0.7:
            fit_res.fit_label = "Rất phù hợp"
        elif fit_res.trend_fit_score >= 0.55:
            fit_res.fit_label = "Có thể thử"
        else:
            fit_res.fit_label = "Cần cân nhắc"
        fit_results.append(fit_res)

    best_trends = sorted([r for r in fit_results if not r.is_anti_trend], key=lambda r: r.opportunity_score, reverse=True)[:10]
    sample_caps_res = (
        supabase.table("videos")
        .select("caption")
        .eq("channel_id", ch["id"])
        .order("published_at", desc=True)
        .limit(6)
        .execute()
    ).data
    sample_captions = [r["caption"] for r in sample_caps_res if r.get("caption")]
    enrich_pillar_descriptions(dna, sample_captions=sample_captions)
    enrich_trends_with_briefs(best_trends[:5], dna, sample_captions=sample_captions)
    ref_videos, ref_note = find_reference_videos(dna, sample_captions=sample_captions, limit=5)
    dynamic_trends = build_trends_from_references(dna, ref_videos, sample_captions=sample_captions)
    if dynamic_trends:
        best_trends = dynamic_trends
    anti_trends = sorted([r for r in fit_results if r.is_anti_trend], key=lambda r: r.trend_score, reverse=True)[:10]

    ideas, _, ideation_meta = generate_grounded_ideas_with_meta(
        dna=dna,
        top_trends=best_trends,
        allowed_audio_ids=allowed_audio_ids,
        allowed_hashtags=allowed_hashtags,
        allowed_video_ids=allowed_video_ids,
        max_ideas=5,
    )

    trend_fit_map = {str(t.trend_id): t.trend_fit_score for t in best_trends}
    for idea in ideas:
        if dna.confidence < 0.4 or not any(p.avg_engagement for p in pillars_out):
            idea.growth_estimate_label = "Chưa đủ dữ liệu để ước tính"
        else:
            fit = trend_fit_map.get(str(idea.trend_id), 0.6)
            low = max(5, int(fit * 15))
            high = min(35, low + 12)
            idea.growth_estimate_label = f"Tiềm năng tăng tương tác khoảng {low}–{high}%"

    top_pillar = max(pillars_out, key=lambda p: p.share_pct).label if pillars_out else None
    eng_vals = [p.avg_engagement for p in pillars_out if p.avg_engagement is not None]
    avg_eng_pct = round(sum(eng_vals) / len(eng_vals) * 100.0, 2) if eng_vals else None
    niche_vi = NICHE_VI_LABELS.get(niche.value, niche.value)
    conf_vi = "Độ chắc chắn cao" if dna.confidence >= 0.7 else ("Độ chắc chắn trung bình" if dna.confidence >= 0.5 else "Cần xác nhận lại ngách")

    channel_summary = {
        "video_count": len(vids),
        "total_likes": total_likes,
        "avg_engagement_pct": avg_eng_pct,
        "top_pillar": top_pillar,
        "style_summary": f"Kênh tập trung chính vào {top_pillar or niche_vi}, phong cách gần gũi và nhất quán.",
    }

    used_gemini = ideation_meta.get("provider") == "gemini"
    channel_is_demo = bool(ch.get("is_demo", False))
    final_status = JobStatus.COMPLETED.value if used_gemini else JobStatus.FALLBACK_DEMO.value
    supabase.table("analysis_jobs").update(
        {
            "status": final_status,
            "current_step": "completed",
            "progress_pct": 100,
            "is_demo": channel_is_demo,
        }
    ).eq("id", str(job_id)).execute()

    if channel_is_demo:
        ds = "supabase_demo_gemini_ideation" if used_gemini else "supabase_demo_offline_ideation"
        avatar_url = None
    else:
        ds = "tiktok_live_gemini" if used_gemini else "tiktok_live_offline"
        from app.collectors.ytdlp_collector import YtdlpAdapter
        meta_html = YtdlpAdapter()._fetch_profile_html_meta(ch["username"])
        avatar_url = meta_html.get("avatar_url")

    # Fetch up to 15 analyzed videos with transcript status
    vids_res = (
        supabase.table("videos")
        .select("id, external_video_id, url, caption, published_at, view_count, like_count")
        .eq("channel_id", ch["id"])
        .order("published_at", desc=True)
        .limit(15)
        .execute()
    ).data
    vid_ids = [v["id"] for v in vids_res]
    tr_map: dict[str, str] = {}
    if vid_ids:
        tr_rows = (
            supabase.table("transcripts")
            .select("video_id, transcription_status")
            .in_("video_id", vid_ids)
            .execute()
        ).data
        tr_map = {r["video_id"]: (r.get("transcription_status") or "") for r in tr_rows}

    _STATUS_VI = {
        "completed": "Đã nghe lời thoại",
        "no_speech": "Không có lời thoại",
        "failed": "Chưa trích xuất được lời thoại",
    }
    analyzed_videos = []
    for v in vids_res:
        thumb = get_video_thumbnail(v["url"])
        t_status = tr_map.get(v["id"])
        analyzed_videos.append(
            AnalyzedVideoOut(
                external_video_id=v["external_video_id"],
                url=v["url"],
                caption=v.get("caption"),
                thumbnail_url=thumb,
                published_at=v.get("published_at"),
                views=v.get("view_count"),
                likes=v.get("like_count"),
                transcription_status=t_status or None,
                transcript_status_label=_STATUS_VI.get(t_status, "Chưa có dữ liệu lời thoại"),
            )
        )

    return AnalysisReport(
        job_id=job_id,
        channel=ChannelSnapshot(
            username=ch["username"],
            display_name=ch.get("display_name"),
            avatar_url=avatar_url,
            niche=niche,
            follower_count=ch.get("follower_count"),
            source=ch["source"],
            is_demo=channel_is_demo,
            last_collected_at=ch.get("last_collected_at"),
        ),
        dna=dna,
        trends=filter_ready_trends(best_trends),
        anti_trends=anti_trends,
        ideas=ideas,
        data_source=ds,
        collected_at=ch.get("last_collected_at"),
        is_cached=True,
        is_demo=channel_is_demo,
        ideation_meta=ideation_meta,
        detected_niche_label=niche_vi,
        niche_confidence_label=conf_vi,
        channel_summary=channel_summary,
        growth_disclaimer=(
            "Mức tăng trưởng chỉ là ước tính tham khảo dựa trên dữ liệu hiện có và không bảo đảm kết quả thực tế. "
            "Hiệu quả phụ thuộc vào chất lượng nội dung, thời điểm đăng và phản ứng của khán giả."
        ),
        analyzed_videos=analyzed_videos,
        profile_screenshot=get_cached_profile_screenshot(ch["username"]),
        reference_videos=ref_videos,
        reference_discovery_note=ref_note,
        channel_diagnosis=generate_channel_diagnosis(
            dna=dna,
            sample_captions=sample_captions,
            total_views=sum((v.get("view_count") or 0) for v in vids_res),
            total_likes=sum((v.get("like_count") or 0) for v in vids_res),
            avg_engagement_pct=(channel_summary or {}).get("avg_engagement_pct"),
            reference_videos=ref_videos,
        ),
    )


@router.get("/analyses/{job_id}/report", response_model=AnalysisReport)
def get_analysis_report(job_id: UUID) -> AnalysisReport:
    return _build_report_for_job(job_id)


@router.get("/analyses/{job_id}/export")
def export_analysis_report(job_id: UUID, format: str = Query(default="markdown")) -> PlainTextResponse:
    report = _build_report_for_job(job_id)
    if format != "markdown":
        raise HTTPException(status_code=400, detail="Only markdown export is currently supported")
    md = render_markdown_report(report)
    return PlainTextResponse(
        content=md,
        media_type="text/markdown; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="tikpulse_{report.channel.username}.md"'},
    )
