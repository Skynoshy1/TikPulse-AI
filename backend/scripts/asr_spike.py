import math
import shutil
import sys
import time
from pathlib import Path

import yt_dlp
from faster_whisper import WhisperModel

sys.path.append(str(Path(__file__).resolve().parents[1]))

from app.core.supabase_client import supabase

MODEL_NAME = "base"
DEVICE = "cpu"
COMPUTE_TYPE = "int8"
CONCURRENCY = 1  # Sequential in spike to measure per-video baseline cleanly


def download_audio(url: str, out_dir: Path, ext_id: str) -> Path:
    ydl_opts = {
        "format": "bestaudio/best",
        "outtmpl": str(out_dir / f"{ext_id}.%(ext)s"),
        "quiet": True,
        "no_warnings": True,
        "socket_timeout": 15,
    }
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(url, download=True)
        return Path(ydl.prepare_filename(info))


def main() -> None:
    tmp_dir = Path(__file__).resolve().parents[1] / "tmp_audio"
    tmp_dir.mkdir(parents=True, exist_ok=True)

    # Fetch 15 @khoailangthang + 5 @openai videos from Supabase
    ch_res = (
        supabase.table("channels")
        .select("id, username")
        .in_("username", ["khoailangthang", "openai"])
        .execute()
    )
    ch_map = {c["username"]: c["id"] for c in ch_res.data}

    khoai_vids = (
        supabase.table("videos")
        .select("id, external_video_id, url")
        .eq("channel_id", ch_map["khoailangthang"])
        .limit(15)
        .execute()
    ).data
    openai_vids = (
        supabase.table("videos")
        .select("id, external_video_id, url")
        .eq("channel_id", ch_map["openai"])
        .limit(5)
        .execute()
    ).data

    sample_videos = [(v, "vi") for v in khoai_vids] + [(v, "en") for v in openai_vids]
    print(f"ASR Spike: {len(sample_videos)} videos | model={MODEL_NAME} | device={DEVICE} | compute={COMPUTE_TYPE} | concurrency={CONCURRENCY}")

    t_model_start = time.perf_counter()
    model = WhisperModel(MODEL_NAME, device=DEVICE, compute_type=COMPUTE_TYPE)
    print(f"Model load time: {time.perf_counter() - t_model_start:.2f}s\n")

    total_dl = 0.0
    total_asr = 0.0
    t_all_start = time.perf_counter()
    vn_samples: list[tuple[str, str, float]] = []

    for idx, (vid, lang_hint) in enumerate(sample_videos, 1):
        vid_uuid = vid["id"]
        ext_id = vid["external_video_id"]
        url = vid["url"]
        audio_path: Path | None = None
        dl_sec = 0.0
        asr_sec = 0.0

        try:
            t0 = time.perf_counter()
            audio_path = download_audio(url, tmp_dir, ext_id)
            dl_sec = time.perf_counter() - t0
            total_dl += dl_sec

            t1 = time.perf_counter()
            segments, info = model.transcribe(str(audio_path), language=lang_hint, beam_size=1)
            seg_list = list(segments)
            asr_sec = time.perf_counter() - t1
            total_asr += asr_sec

            raw_text = " ".join(s.text.strip() for s in seg_list).strip()
            if seg_list:
                avg_lp = sum(s.avg_logprob for s in seg_list) / len(seg_list)
                conf = max(0.0, min(1.0, math.exp(avg_lp)))
            else:
                conf = 0.0

            status = "completed" if raw_text else "no_speech"
            supabase.table("transcripts").upsert(
                {
                    "video_id": vid_uuid,
                    "raw_text": raw_text,
                    "language": info.language or lang_hint,
                    "asr_model": f"faster-whisper-{MODEL_NAME}-{COMPUTE_TYPE}",
                    "confidence": round(conf, 4),
                    "transcription_status": status,
                    "error_message": None,
                },
                on_conflict="video_id",
            ).execute()

            if lang_hint == "vi" and len(vn_samples) < 3 and raw_text:
                vn_samples.append((ext_id, raw_text[:180], conf))

            print(f"[{idx:02d}/20] {ext_id} ({lang_hint}) | dl={dl_sec:.2f}s | asr={asr_sec:.2f}s | status={status} | conf={conf:.2f}")
        except Exception as exc:
            supabase.table("transcripts").upsert(
                {
                    "video_id": vid_uuid,
                    "language": lang_hint,
                    "asr_model": f"faster-whisper-{MODEL_NAME}-{COMPUTE_TYPE}",
                    "transcription_status": "failed",
                    "error_message": f"{type(exc).__name__}: {str(exc)[:200]}",
                },
                on_conflict="video_id",
            ).execute()
            print(f"[{idx:02d}/20] {ext_id} ({lang_hint}) | ERROR: {type(exc).__name__}: {exc}")
        finally:
            if audio_path and audio_path.exists():
                audio_path.unlink(missing_ok=True)

    total_wall = time.perf_counter() - t_all_start
    remaining_files = list(tmp_dir.glob("*"))
    shutil.rmtree(tmp_dir, ignore_errors=True)

    print("\n=== ASR SPIKE SUMMARY ===")
    print(f"Total download time: {total_dl:.2f}s")
    print(f"Total ASR time:      {total_asr:.2f}s")
    print(f"Total wall time:     {total_wall:.2f}s (target <= 90s for full pipeline)")
    print(f"Remaining temp audio files before rmtree: {len(remaining_files)}")
    print(f"Temp dir exists after cleanup: {tmp_dir.exists()}")

    print("\n=== SAMPLE VIETNAMESE TRANSCRIPTS ===")
    for ext_id, snippet, conf in vn_samples:
        print(f"- {ext_id} (conf={conf:.2f}): {snippet}...")


if __name__ == "__main__":
    main()
