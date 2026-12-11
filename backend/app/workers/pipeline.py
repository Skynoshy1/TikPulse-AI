import asyncio
import math
import os
import shutil
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import yt_dlp
from faster_whisper import WhisperModel

from app.collectors.ytdlp_collector import YtdlpAdapter
from app.core.supabase_client import supabase
from app.dna.embedder import encode_and_cache_videos, get_taxonomy_embeddings
from app.dna.engine import build_channel_dna
from app.dna.repository import save_channel_dna
from app.nlp.normalizer import fuse_video_text
from app.schemas.contracts import JobStatus, Niche

ASR_CONCURRENCY = max(1, int(os.getenv("ASR_CONCURRENCY", "1")))
ASR_CPU_THREADS = max(1, int(os.getenv("ASR_CPU_THREADS", "2")))
_ASR_MODEL: WhisperModel | None = None
_HEAVY_PIPELINE_SEMAPHORE = asyncio.Semaphore(1)


def _get_asr_model() -> WhisperModel:
    global _ASR_MODEL
    if _ASR_MODEL is None:
        _ASR_MODEL = WhisperModel(
            "base",
            device="cpu",
            compute_type="int8",
            cpu_threads=ASR_CPU_THREADS,
            num_workers=ASR_CONCURRENCY,
        )
    return _ASR_MODEL


def _update_job(
    job_id: str,
    status: JobStatus,
    current_step: str,
    progress_pct: int,
    error_code: str | None = None,
    error_message: str | None = None,
    channel_id: str | None = None,
    is_demo: bool | None = None,
    finished: bool = False,
) -> None:
    payload: dict = {
        "status": status.value,
        "current_step": current_step,
        "progress_pct": progress_pct,
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }
    if error_code is not None:
        payload["error_code"] = error_code
    if error_message is not None:
        payload["error_message"] = error_message
    if channel_id is not None:
        payload["channel_id"] = channel_id
    if is_demo is not None:
        payload["is_demo"] = is_demo
    if finished:
        payload["finished_at"] = datetime.now(timezone.utc).isoformat()
    supabase.table("analysis_jobs").update(payload).eq("id", job_id).execute()


def _transcribe_one(model: WhisperModel, vid: dict, tmp_dir: Path) -> tuple[str, dict]:
    vid_uuid = vid["id"]
    ext_id = vid["external_video_id"]
    url = vid["url"]
    audio_path: Path | None = None
    try:
        ydl_opts = {
            "format": "bestaudio/best",
            "outtmpl": str(tmp_dir / f"{ext_id}.%(ext)s"),
            "quiet": True,
            "no_warnings": True,
            "socket_timeout": 15,
        }
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=True)
            audio_path = Path(ydl.prepare_filename(info))

        segments, info_asr = model.transcribe(str(audio_path), beam_size=1)
        seg_list = list(segments)
        raw_text = " ".join(s.text.strip() for s in seg_list).strip()
        if seg_list:
            avg_lp = sum(s.avg_logprob for s in seg_list) / len(seg_list)
            conf = max(0.0, min(1.0, math.exp(avg_lp)))
        else:
            conf = 0.0
        status = "completed" if raw_text else "no_speech"
        return status, {
            "video_id": vid_uuid,
            "raw_text": raw_text,
            "language": info_asr.language or "vi",
            "asr_model": "faster-whisper-base-int8",
            "confidence": round(conf, 4),
            "transcription_status": status,
            "error_message": None,
        }
    except Exception as exc:
        return "failed", {
            "video_id": vid_uuid,
            "language": "vi",
            "asr_model": "faster-whisper-base-int8",
            "transcription_status": "failed",
            "error_message": f"{type(exc).__name__}: {str(exc)[:200]}",
        }
    finally:
        if audio_path and audio_path.exists():
            audio_path.unlink(missing_ok=True)


def _detect_best_niche(vid_embs: dict[str, list[float]]) -> Niche:
    if not vid_embs:
        return Niche.LIFESTYLE_REVIEW
    mean_vec = np.mean(np.array(list(vid_embs.values()), dtype=np.float32), axis=0)
    norm = float(np.linalg.norm(mean_vec))
    if norm > 0:
        mean_vec = mean_vec / norm

    best_niche = Niche.LIFESTYLE_REVIEW
    best_sim = -1.0
    for niche in Niche:
        tax_embs = get_taxonomy_embeddings(niche)
        sims = [float(np.dot(mean_vec, np.asarray(v, dtype=np.float32))) for v in tax_embs.values()]
        avg_top = max(sims) if sims else 0.0
        if avg_top > best_sim:
            best_sim = avg_top
            best_niche = niche
    return best_niche


def run_live_analysis_pipeline(job_id: str, username: str, force_refresh: bool = False) -> dict:
    """Execute full live TikTok channel analysis pipeline and persist to Supabase."""
    timings: dict[str, float] = {}
    t_total = time.perf_counter()

    # 1. Check 24h cache
    _update_job(job_id, JobStatus.VALIDATING_CHANNEL, "Đang kiểm tra dữ liệu kênh...", 10)
    ch_res = (
        supabase.table("channels")
        .select("id, username, niche, is_demo, last_collected_at")
        .eq("username", username)
        .limit(1)
        .execute()
    )
    if ch_res.data and not force_refresh:
        ch = ch_res.data[0]
        last_at = ch.get("last_collected_at")
        pillars_res = (
            supabase.table("content_pillars")
            .select("id")
            .eq("channel_id", ch["id"])
            .limit(1)
            .execute()
        )
        if last_at and pillars_res.data:
            dt = datetime.fromisoformat(last_at.replace("Z", "+00:00"))
            if datetime.now(timezone.utc) - dt < timedelta(hours=24):
                _update_job(
                    job_id,
                    JobStatus.COMPLETED,
                    "Đang chuẩn bị video tham khảo và gợi ý (dữ liệu cache còn mới)...",
                    88,
                    channel_id=ch["id"],
                    is_demo=ch.get("is_demo", False),
                    finished=True,
                )
                return {"cache_hit": True, "username": username, "total_sec": round(time.perf_counter() - t_total, 2)}

    # 2. Crawl public profile & 15 videos via yt-dlp
    _update_job(job_id, JobStatus.COLLECTING_VIDEOS, "Đang kết nối TikTok và lấy video công khai...", 25)
    t_crawl = time.perf_counter()
    adapter = YtdlpAdapter(niche=Niche.LIFESTYLE_REVIEW, sleep_sec=1.0)
    try:
        ch_snap = asyncio.run(adapter.get_channel(username))
        videos = asyncio.run(adapter.list_videos(username, limit=15))
    except Exception as exc:
        _update_job(
            job_id,
            JobStatus.FAILED,
            "TikTok đang giới hạn truy cập",
            25,
            error_code="SOURCE_BLOCKED",
            error_message="TikTok đang giới hạn việc lấy dữ liệu của kênh này, vui lòng thử lại sau hoặc nhập kênh khác.",
            finished=True,
        )
        return {"error": "SOURCE_BLOCKED", "detail": type(exc).__name__}

    if len(videos) < 5:
        _update_job(
            job_id,
            JobStatus.FAILED,
            "Kênh có quá ít video công khai",
            25,
            error_code="INSUFFICIENT_VIDEOS",
            error_message=f"Kênh @{username} chỉ có {len(videos)} video công khai (cần tối thiểu 5 video).",
            finished=True,
        )
        return {"error": "INSUFFICIENT_VIDEOS"}
    timings["crawl_sec"] = round(time.perf_counter() - t_crawl, 2)

    now_iso = datetime.now(timezone.utc).isoformat()
    ch_upsert = (
        supabase.table("channels")
        .upsert(
            {
                "username": username,
                "display_name": ch_snap.display_name,
                "niche": ch_snap.niche.value,
                "follower_count": ch_snap.follower_count,
                "source": "yt_dlp",
                "is_demo": False,
                "last_collected_at": now_iso,
            },
            on_conflict="username",
        )
        .execute()
    )
    channel_id = ch_upsert.data[0]["id"]

    vid_rows = [
        {
            "channel_id": channel_id,
            "external_video_id": v.external_video_id,
            "source": "yt_dlp",
            "url": v.url,
            "caption": v.caption,
            "hashtags": v.hashtags,
            "audio_id": v.audio_id,
            "duration_sec": v.duration_sec,
            "published_at": v.published_at.isoformat() if v.published_at else None,
            "view_count": v.view_count,
            "like_count": v.like_count,
            "comment_count": v.comment_count,
            "share_count": v.share_count,
            "is_demo": False,
            "completeness_status": v.completeness_status.value,
            "collected_at": v.collected_at.isoformat(),
            "raw_payload": v.raw_payload,
        }
        for v in videos
    ]
    supabase.table("videos").upsert(vid_rows, on_conflict="source,external_video_id").execute()
    db_vids = (
        supabase.table("videos")
        .select("id, external_video_id, url, caption, hashtags, view_count, like_count, comment_count, share_count")
        .eq("channel_id", channel_id)
        .limit(15)
        .execute()
    ).data

    # 3. ASR with faster-whisper (balanced concurrency) + temp audio cleanup
    _update_job(job_id, JobStatus.TRANSCRIBING_AUDIO, "Đang nghe và chuyển lời thoại video...", 50, channel_id=channel_id, is_demo=False)
    t_asr = time.perf_counter()
    tmp_dir = Path(__file__).resolve().parents[2] / f"tmp_audio_{job_id[:8]}"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    asr_model = _get_asr_model()
    asr_counts = {"completed": 0, "no_speech": 0, "failed": 0}
    tr_rows: list[dict] = []

    with ThreadPoolExecutor(max_workers=ASR_CONCURRENCY) as executor:
        futures = [executor.submit(_transcribe_one, asr_model, v, tmp_dir) for v in db_vids]
        for fut in as_completed(futures):
            st, row = fut.result()
            asr_counts[st] = asr_counts.get(st, 0) + 1
            tr_rows.append(row)

    remaining_audio = len(list(tmp_dir.glob("*")))
    shutil.rmtree(tmp_dir, ignore_errors=True)
    if tr_rows:
        supabase.table("transcripts").upsert(tr_rows, on_conflict="video_id").execute()
    timings["asr_sec"] = round(time.perf_counter() - t_asr, 2)

    # 4. Embedding + Auto-niche + Channel DNA
    _update_job(job_id, JobStatus.ANALYZING_DNA, "Đang phân tích phong cách & chủ đề kênh...", 75)
    t_dna = time.perf_counter()
    tr_map = {r["video_id"]: r.get("raw_text") or "" for r in tr_rows}
    conf_map = {r["video_id"]: float(r["confidence"]) for r in tr_rows if r.get("confidence") is not None}
    fused = {v["id"]: fuse_video_text(v.get("caption"), v.get("hashtags"), tr_map.get(v["id"])) for v in db_vids}

    vid_embs = encode_and_cache_videos(db_vids, fused, batch_size=16)
    detected_niche = _detect_best_niche(vid_embs)
    supabase.table("channels").update({"niche": detected_niche.value}).eq("id", channel_id).execute()

    tax_embs = get_taxonomy_embeddings(detected_niche)
    dna = build_channel_dna(
        channel_username=username,
        niche=detected_niche,
        videos=db_vids,
        video_embeddings=vid_embs,
        taxonomy_embeddings=tax_embs,
        transcripts_by_id=tr_map,
        transcript_confidences=conf_map,
        is_demo=False,
    )
    ext_to_uuid = {v["external_video_id"]: v["id"] for v in db_vids}
    save_channel_dna(channel_id, dna, ext_to_uuid, taxonomy_embeddings=tax_embs)
    timings["dna_sec"] = round(time.perf_counter() - t_dna, 2)
    timings["total_sec"] = round(time.perf_counter() - t_total, 2)

    _update_job(job_id, JobStatus.COMPLETED, "Đang chuẩn bị video tham khảo và gợi ý...", 88, channel_id=channel_id, is_demo=False, finished=True)
    return {
        "cache_hit": False,
        "username": username,
        "detected_niche": detected_niche.value,
        "videos_crawled": len(db_vids),
        "asr_counts": asr_counts,
        "remaining_audio_files": remaining_audio,
        "timings": timings,
    }
