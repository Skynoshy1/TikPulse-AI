import sys
from pathlib import Path
from uuid import uuid4

sys.path.append(str(Path(__file__).resolve().parents[1]))

from app.core.supabase_client import supabase
from app.workers.pipeline import run_live_analysis_pipeline


def main() -> None:
    candidate = "redbull"
    # 1. Verify channel does not exist in Supabase before crawl
    pre = supabase.table("channels").select("id").eq("username", candidate).execute()
    print(f"Pre-crawl check @{candidate} in Supabase: {len(pre.data)} rows")

    job_id = str(uuid4())
    supabase.table("analysis_jobs").insert(
        {
            "id": job_id,
            "status": "queued",
            "current_step": "queued",
            "progress_pct": 0,
            "requested_username": candidate,
            "is_demo": False,
        }
    ).execute()

    res = run_live_analysis_pipeline(job_id, candidate, force_refresh=True)
    print("Pipeline result:", res)

    post_ch = supabase.table("channels").select("id, username, niche, follower_count, is_demo").eq("username", candidate).execute()
    print("Post-crawl channel in Supabase:", post_ch.data)


if __name__ == "__main__":
    main()
