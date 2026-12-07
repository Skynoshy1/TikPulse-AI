from typing import Protocol

from pydantic import BaseModel

from app.schemas.contracts import ChannelSnapshot, TrendSignal, VideoRecord


class SourceHealth(BaseModel):
    source_name: str
    healthy: bool
    message: str | None = None


class DataSourceAdapter(Protocol):
    async def get_channel(self, username: str) -> ChannelSnapshot: ...

    async def list_videos(self, username: str, limit: int = 20) -> list[VideoRecord]: ...

    async def get_trends(self, niche: str) -> list[TrendSignal]: ...

    async def health_check(self) -> SourceHealth: ...
