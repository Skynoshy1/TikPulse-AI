from uuid import uuid4

from fastapi.testclient import TestClient

from app.core.supabase_client import supabase
from app.main import app


def test_post_analyses_and_get_status_integration() -> None:
    client = TestClient(app)
    test_username = f"__test_chan_{uuid4().hex[:8]}"
    created_job_id: str | None = None

    try:
        res = client.post(
            "/api/analyses",
            json={"channel_input": f"@{test_username}", "niche": "tech_ai"},
        )
        assert res.status_code == 202
        data = res.json()
        created_job_id = data["job_id"]
        assert data["status"] == "queued"

        get_res = client.get(f"/api/analyses/{created_job_id}")
        assert get_res.status_code == 200
        assert get_res.json()["job_id"] == created_job_id
        # TestClient runs BackgroundTasks synchronously, so fake channel transitions to failed
        assert get_res.json()["status"] in {"queued", "failed"}
    finally:
        if created_job_id:
            supabase.table("analysis_jobs").delete().eq("id", created_job_id).execute()


def test_get_trends_integration_with_cleanup() -> None:
    client = TestClient(app)
    ext_id = f"__test_ht_{uuid4().hex[:8]}"
    trend_id: str | None = None

    try:
        ins = (
            supabase.table("trend_entities")
            .insert(
                {
                    "type": "hashtag",
                    "external_id": ext_id,
                    "name": f"#{ext_id}",
                    "niche": "tech_ai",
                    "source": "integration_test",
                    "is_demo": True,
                }
            )
            .execute()
        )
        trend_id = ins.data[0]["id"]

        res = client.get("/api/trends?niche=tech_ai&limit=50")
        assert res.status_code == 200
        body = res.json()
        assert body["niche"] == "tech_ai"
        matched = [item for item in body["items"] if item["external_id"] == ext_id]
        assert len(matched) == 1
        assert matched[0]["is_demo"] is True
        assert matched[0]["source"] == "integration_test"
    finally:
        if trend_id:
            supabase.table("trend_entities").delete().eq("id", trend_id).execute()
