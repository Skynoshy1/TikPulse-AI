import shutil
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import yt_dlp
from faster_whisper import WhisperModel

sys.path.append(str(Path(__file__).resolve().parents[1]))

from app.core.supabase_client import supabase

MODEL_NAME = "base"
DEVICE = "cpu"
COMPUTE_TYPE = "int8"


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


def process_one(
    model: WhisperModel,
    vid: dict,
    lang_hint: str,
    tmp_dir: Path,
) -> tuple[str, float, float, str]:
    ext_id = vid["external_video_id"]
    url = vid["url"]
    audio_path: Path | None = None
    dl_sec = 0.0
    asr_sec = 0.0

    try:
        t0 = time.perf_counter()
        audio_path = download_audio(url, tmp_dir, ext_id)
        dl_sec = time.perf_counter() - t0

        t1 = time.perf_counter()
        segments, _ = model.transcribe(str(audio_path), language=lang_hint, beam_size=1)
        seg_list = list(segments)
        asr_sec = time.perf_counter() - t1

        raw_text = " ".join(s.text.strip() for s in seg_list).strip()
        status = "completed" if raw_text else "no_speech"
        return ext_id, dl_sec, asr_sec, status
    except Exception:
        return ext_id, dl_sec, asr_sec, "failed"
    finally:
        if audio_path and audio_path.exists():
            audio_path.unlink(missing_ok=True)


def run_bench(model: WhisperModel, sample_videos: list[tuple[dict, str]], concurrency: int) -> None:
    tmp_dir = Path(__file__).resolve().parents[1] / f"tmp_audio_c{concurrency}"
    tmp_dir.mkdir(parents=True, exist_ok=True)

    t_start = time.perf_counter()
    sum_dl = 0.0
    sum_asr = 0.0
    counts = {"completed": 0, "no_speech": 0, "failed": 0}

    with ThreadPoolExecutor(max_workers=concurrency) as executor:
        futures = [
            executor.submit(process_one, model, vid, lang, tmp_dir)
            for vid, lang in sample_videos
        ]
        for fut in as_completed(futures):
            _, dl_s, asr_s, status = fut.result()
            sum_dl += dl_s
            sum_asr += asr_s
            counts[status] = counts.get(status, 0) + 1

    wall_time = time.perf_counter() - t_start
    remaining = list(tmp_dir.glob("*"))
    shutil.rmtree(tmp_dir, ignore_errors=True)

    print(
        f"concurrency={concurrency} | wall={wall_time:.2f}s | sum_dl={sum_dl:.2f}s | "
        f"sum_asr={sum_asr:.2f}s | completed={counts['completed']} | "
        f"no_speech={counts['no_speech']} | failed={counts['failed']} | "
        f"remaining_files={len(remaining)} | tmp_exists={tmp_dir.exists()}"
    )


def main() -> None:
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
    print(f"Benchmarking {len(sample_videos)} videos | model={MODEL_NAME} | device={DEVICE} | compute={COMPUTE_TYPE}")
    model = WhisperModel(MODEL_NAME, device=DEVICE, compute_type=COMPUTE_TYPE, num_workers=4)

    for c in (2, 3, 4):
        run_bench(model, sample_videos, concurrency=c)


if __name__ == "__main__":
    main()
