import asyncio
import json
from datetime import datetime, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.collectors.json_import import JsonImportAdapter
from app.dna.taxonomy import NICHE_TAXONOMY, get_niche_pillars
from app.main import app
from app.schemas.contracts import (
    ChannelSnapshot,
    Niche,
    TrendSignal,
    TrendType,
    VideoRecord,
)


def test_niche_taxonomy_has_three_mvp_niches() -> None:
    assert set(NICHE_TAXONOMY.keys()) == {
        Niche.TECH_AI,
        Niche.EDUCATION_SKILLS,
        Niche.LIFESTYLE_REVIEW,
    }
    for niche in Niche:
        pillars = get_niche_pillars(niche)
        assert 3 <= len(pillars) <= 5


def test_json_import_adapter_reads_and_labels_demo(tmp_path: Path) -> None:
    (tmp_path / "channels").mkdir()
    (tmp_path / "videos").mkdir()
    (tmp_path / "trends").mkdir()

    now = datetime.now(timezone.utc).isoformat()
    (tmp_path / "channels" / "test_chan.json").write_text(
        json.dumps(
            {
                "username": "test_chan",
                "display_name": "Test Channel",
                "niche": "tech_ai",
                "follower_count": 1000,
                "source": "json_import",
                "is_demo": False,
                "last_collected_at": now,
            }
        ),
        encoding="utf-8",
    )
    (tmp_path / "videos" / "test_chan.json").write_text(
        json.dumps(
            [
                {
                    "external_video_id": "vid_001",
                    "source": "json_import",
                    "caption": "Test AI video",
                    "hashtags": ["ai", "tech"],
                    "collected_at": now,
                }
            ]
        ),
        encoding="utf-8",
    )
    (tmp_path / "trends" / "tech_ai.json").write_text(
        json.dumps(
            [
                {
                    "type": "hashtag",
                    "external_id": "ht_ai",
                    "name": "#ai",
                    "niche": "tech_ai",
                    "source": "json_import",
                    "video_count": 50,
                    "captured_at": now,
                }
            ]
        ),
        encoding="utf-8",
    )

    adapter = JsonImportAdapter(data_dir=tmp_path, is_demo=True)
    health = asyncio.run(adapter.health_check())
    assert health.healthy is True
    assert health.source_name == "demo_fallback"

    channel = asyncio.run(adapter.get_channel("@test_chan"))
    assert isinstance(channel, ChannelSnapshot)
    assert channel.is_demo is True

    videos = asyncio.run(adapter.list_videos("test_chan", limit=5))
    assert len(videos) == 1
    assert isinstance(videos[0], VideoRecord)
    assert videos[0].is_demo is True

    trends = asyncio.run(adapter.get_trends("tech_ai"))
    assert len(trends) == 1
    assert isinstance(trends[0], TrendSignal)
    assert trends[0].type == TrendType.HASHTAG
    assert trends[0].is_demo is True


def test_health_endpoint() -> None:
    client = TestClient(app)
    res = client.get("/health")
    assert res.status_code == 200
    assert res.json() == {"status": "ok"}
