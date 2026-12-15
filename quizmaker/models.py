"""Shared data types and project defaults."""

from dataclasses import dataclass


WIDTH, HEIGHT, FPS = 1080, 1920, 30
REQUIRED_FIELDS = {"id", "game", "clues", "answer", "difficulty", "source"}
VALID_DIFFICULTIES = {"easy", "medium", "hard"}
DEFAULT_CONFIG = {
    "content_mode": "gaming_quiz",
    "content_file": "content.json",
    "outputdir": "output",
    "assetsdir": "assets/football",
    "daily_videos": 3,
    "language": "en-US",
    "voice_enabled": False,
    "voice_provider": "piper",
    "music_enabled": False,
    "upload_enabled": False,
    "songsdir": "assets/songs",
    "music_volume": 0.25,
    "privacy_status": "private",
    "schedule_enabled": False,
    "schedule_start_hour_utc": 12,
    "schedule_interval_hours": 4,
    "youtube_category_id": "20",
}
CTA_TEXTS = ["Drop your answer in the comments."]
HOOK_TEXTS = [
    "Only true football fans get this one.",
    "Most fans need all four clues.",
    "This player is harder to recognize than you think.",
    "Think you know football legends? Prove it.",
    "A real football expert should get this.",
    "Can you name the player before the countdown ends?",
]
PALETTES = [
    ("#10243a", "#ff5b5f"),
    ("#122b3f", "#ffd166"),
    ("#102d38", "#45d6c8"),
    ("#182b2a", "#a8e063"),
]


@dataclass(frozen=True)
class Segment:
    start: float
    duration: float
    title: str
    body: str
