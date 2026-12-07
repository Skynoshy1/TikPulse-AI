import json
from pathlib import Path

from app.collectors.base import SourceHealth
from app.schemas.contracts import ChannelSnapshot, TrendSignal, VideoRecord


class JsonImportAdapter:
    """Adapter that loads validated channel, video, and trend records from local JSON files."""

    def __init__(self, data_dir: Path, is_demo: bool = False) -> None:
        self.data_dir = data_dir
        self.is_demo = is_demo

    async def get_channel(self, username: str) -> ChannelSnapshot:
        clean_name = username.lstrip("@").strip()
        channel_file = self.data_dir / "channels" / f"{clean_name}.json"
        if not channel_file.exists():
            raise FileNotFoundError(f"Channel file not found: {channel_file}")
        raw = json.loads(channel_file.read_text(encoding="utf-8"))
        snapshot = ChannelSnapshot.model_validate(raw)
        if self.is_demo:
            snapshot.is_demo = True
        return snapshot

    async def list_videos(self, username: str, limit: int = 20) -> list[VideoRecord]:
        clean_name = username.lstrip("@").strip()
        videos_file = self.data_dir / "videos" / f"{clean_name}.json"
        if not videos_file.exists():
            raise FileNotFoundError(f"Videos file not found: {videos_file}")
        raw_list = json.loads(videos_file.read_text(encoding="utf-8"))
        records = [VideoRecord.model_validate(item) for item in raw_list[:limit]]
        if self.is_demo:
            for rec in records:
                rec.is_demo = True
        return records

    async def get_trends(self, niche: str) -> list[TrendSignal]:
        trends_file = self.data_dir / "trends" / f"{niche}.json"
        if not trends_file.exists():
            return []
        raw_list = json.loads(trends_file.read_text(encoding="utf-8"))
        signals = [TrendSignal.model_validate(item) for item in raw_list]
        if self.is_demo:
            for sig in signals:
                sig.is_demo = True
        return signals

    async def health_check(self) -> SourceHealth:
        exists = self.data_dir.exists()
        return SourceHealth(
            source_name="json_import" if not self.is_demo else "demo_fallback",
            healthy=exists,
            message="OK" if exists else f"Directory missing: {self.data_dir}",
        )
