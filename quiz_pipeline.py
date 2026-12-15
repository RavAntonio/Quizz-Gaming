#!/usr/bin/env python3
"""Backward-compatible command and public API for the quiz video generator."""

from pathlib import Path

from quizmaker.cli import main as _run_cli
from quizmaker.content import (
    load_config,
    load_json,
    load_archive as _load_archive,
    save_archive as _save_archive,
    validate_questions,
)
from quizmaker.ffmpeg import ffmpeg_command, media_duration
from quizmaker.models import (
    CTA_TEXTS,
    DEFAULT_CONFIG,
    FPS,
    HEIGHT,
    HOOK_TEXTS,
    PALETTES,
    REQUIRED_FIELDS,
    VALID_DIFFICULTIES,
    WIDTH,
    Segment,
)
from quizmaker.render import (
    find_background,
    find_song,
    render_segment,
    render_segment_with_background,
    render_video as _render_video,
)
from quizmaker.timeline import build_segments, split_lines, srt_timestamp, write_srt
from quizmaker.voice import (
    maybe_generate_voice as _maybe_generate_voice,
    piper_binary as _piper_binary,
    synthesize_countdown,
    synthesize_piper,
    voice_script,
)
from quizmaker.youtube import metadata, upload_youtube as _upload_youtube


ROOT = Path(__file__).resolve().parent


def archive_path() -> Path:
    return ROOT / "state" / "used_questions.json"


def load_archive() -> set[str]:
    return _load_archive(ROOT)


def save_archive(used: set[str]) -> None:
    _save_archive(used, ROOT)


def render_video(question: dict, config: dict, output_dir: Path, rng):
    return _render_video(question, config, output_dir, rng, ROOT)


def maybe_generate_voice(question: dict, segments: list[Segment], config: dict, directory: Path):
    return _maybe_generate_voice(question, segments, config, directory, ROOT)


def piper_binary(config: dict) -> str | None:
    return _piper_binary(config, ROOT)


def upload_youtube(video_path: Path, question: dict, config: dict) -> str:
    return _upload_youtube(video_path, question, config, ROOT)


def main() -> int:
    return _run_cli(
        ROOT,
        render_video,
        upload_youtube,
        load_archive,
        save_archive,
        metadata,
    )


if __name__ == "__main__":
    raise SystemExit(main())
