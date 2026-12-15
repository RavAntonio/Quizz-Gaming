"""Small wrappers around the FFmpeg command-line tools."""

import shutil
import subprocess
from pathlib import Path


def ffmpeg_command(args: list[str]) -> None:
    if not shutil.which("ffmpeg"):
        raise RuntimeError("FFmpeg est introuvable. Installez-le avant de générer une vidéo.")
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *args], check=True)


def media_duration(path: Path) -> float:
    try:
        return float(
            subprocess.check_output(
                [
                    "ffprobe",
                    "-v",
                    "error",
                    "-show_entries",
                    "format=duration",
                    "-of",
                    "default=noprint_wrappers=1:nokey=1",
                    str(path),
                ],
                text=True,
            ).strip()
        )
    except (OSError, subprocess.CalledProcessError, ValueError) as exc:
        raise RuntimeError(f"Could not read media duration for {path}: {exc}") from exc
