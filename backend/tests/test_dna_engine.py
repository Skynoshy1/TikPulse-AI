from app.dna.engine import (
    build_channel_dna,
    calculate_engagement_rate,
    calculate_outlier_scores,
    extract_hook_3s,
)
from app.schemas.contracts import Niche


def test_engagement_rate_and_outlier_scores() -> None:
    assert calculate_engagement_rate(100, 10, 5, 1000) == 0.115
    assert calculate_engagement_rate(10, 0, 0, 0) == 10.0  # guarded by max(views, 1)

    scores = calculate_outlier_scores([100, 1000, 10000])
    assert len(scores) == 3
    assert scores[0] < scores[1] < scores[2]
    assert scores[1] == 1.0


def test_extract_hook_3s() -> None:
    assert extract_hook_3s("Mời mọi người cùng Khoai đi siêu thị Thái Lan mua đồ", max_words=5) == "Mời mọi người cùng Khoai"
    assert extract_hook_3s(None) is None


def test_build_channel_dna_constrained_pillars() -> None:
    videos = [
        {"id": "v1", "external_video_id": "ext1", "view_count": 1000, "like_count": 100, "comment_count": 10, "share_count": 5, "caption": "Ăn bánh canh"},
        {"id": "v2", "external_video_id": "ext2", "view_count": 5000, "like_count": 500, "comment_count": 50, "share_count": 20, "caption": "Review quán cafe"},
        {"id": "v3", "external_video_id": "ext3", "view_count": 2000, "like_count": 200, "comment_count": 20, "share_count": 10, "caption": "Du lịch Đà Lạt"},
    ]
    vid_embs = {
        "v1": [1.0, 0.0, 0.0],
        "v2": [0.9, 0.1, 0.0],
        "v3": [0.0, 1.0, 0.0],
    }
    tax_embs = {
        "Food & Cafe Discovery": [1.0, 0.0, 0.0],
        "Travel & Experience": [0.0, 1.0, 0.0],
        "Daily Vlog & Routine": [0.0, 0.0, 1.0],
    }
    transcripts = {
        "v1": "Hôm nay đi ăn bánh canh ngon lắm mọi người ơi",
        "v2": "Quán cafe này view đẹp xỉu luôn",
        "v3": "Lịch trình du lịch Đà Lạt 3 ngày 2 đêm",
    }

    dna = build_channel_dna(
        channel_username="test_vn",
        niche=Niche.LIFESTYLE_REVIEW,
        videos=videos,
        video_embeddings=vid_embs,
        taxonomy_embeddings=tax_embs,
        transcripts_by_id=transcripts,
        is_demo=True,
    )

    assert dna.channel_username == "test_vn"
    assert 1 <= len(dna.pillars) <= 5
    assert round(sum(p.share_pct for p in dna.pillars), 1) == 100.0
    assert dna.pillars[0].label == "Food & Cafe Discovery"
    assert "ext2" in dna.pillars[0].representative_video_ids
    assert len(dna.voice_profile.hook_patterns) == 3
    assert 0.0 < dna.confidence <= 1.0
