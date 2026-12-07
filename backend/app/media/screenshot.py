import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

from app.schemas.contracts import ProfileScreenshotOut

ENABLE_PROFILE_SCREENSHOT = os.getenv("ENABLE_PROFILE_SCREENSHOT", "false").lower() == "true"
SCREENSHOT_DIR = Path(os.getenv("SCREENSHOT_DIR", "/tmp/tikpulse_screenshots"))


def get_cached_profile_screenshot(username: str) -> ProfileScreenshotOut:
    """Return cached public profile screenshot status or disabled/fallback state.

    Controlled by ENABLE_PROFILE_SCREENSHOT (default false). Never logs in,
    never uses personal cookies, and never blocks the main analysis pipeline.
    """
    if not ENABLE_PROFILE_SCREENSHOT:
        return ProfileScreenshotOut(
            status="disabled",
            image_url=None,
            captured_at=None,
            message="Ảnh chụp hồ sơ đang tắt (dùng ảnh bìa video thật và nút mở kênh TikTok).",
        )

    clean = username.strip().lstrip("@")
    target_file = SCREENSHOT_DIR / f"{clean}.png"
    if target_file.exists():
        mtime = datetime.fromtimestamp(target_file.stat().st_mtime, tz=timezone.utc)
        if datetime.now(timezone.utc) - mtime < timedelta(hours=24):
            return ProfileScreenshotOut(
                status="completed",
                image_url=f"/api/screenshots/{clean}.png",
                captured_at=mtime,
                message="Ảnh chụp hồ sơ công khai (cache 24 giờ).",
            )

    return ProfileScreenshotOut(
        status="fallback",
        image_url=None,
        captured_at=None,
        message="Chưa có ảnh chụp hồ sơ; hiển thị bằng ảnh bìa video thật.",
    )
