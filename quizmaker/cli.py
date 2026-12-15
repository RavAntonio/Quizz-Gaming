"""Command-line entry point and generation orchestration."""

from __future__ import annotations

import argparse
import json
import logging
import random
import subprocess
from pathlib import Path
from typing import Callable

from quizmaker.content import load_config, load_json, validate_questions
from quizmaker.models import Segment
from quizmaker.youtube import metadata


def main(
    project_root: Path,
    render_video_fn: Callable[[dict, dict, Path, random.Random], tuple[Path, Path, list[Segment]]],
    upload_youtube_fn: Callable[[Path, dict, dict], str],
    load_archive_fn: Callable[[], set[str]],
    save_archive_fn: Callable[[set[str]], None],
    metadata_fn: Callable[[dict], dict] = metadata,
) -> int:
    parser = argparse.ArgumentParser(description="Génère des Shorts de quiz gaming hors ligne.")
    parser.add_argument("--config", type=Path, default=project_root / "config.json")
    parser.add_argument("--content", type=Path)
    parser.add_argument("--validate-content", action="store_true")
    parser.add_argument("--reset-archive", action="store_true", help="Clear used question ids and exit.")
    parser.add_argument("--generate-only", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--upload", action="store_true")
    parser.add_argument("--count", type=int)
    parser.add_argument("--verbose", action="store_true")
    args = parser.parse_args()
    logging.basicConfig(level=logging.DEBUG if args.verbose else logging.INFO, format="%(levelname)s: %(message)s")
    try:
        config = load_config(args.config)
        if args.reset_archive:
            save_archive_fn(set())
            print("Archive reset: all question ids are available again.")
            return 0
        content_path = args.content or project_root / config["content_file"]
        questions = validate_questions(load_json(content_path))
        if args.validate_content:
            print(f"OK: {len(questions)} question(s) valides.")
            return 0
        used = load_archive_fn()
        available = [question for question in questions if question["id"] not in used]
        count = args.count if args.count is not None else int(config["daily_videos"])
        if count < 1:
            raise ValueError("--count doit être supérieur ou égal à 1.")
        selected = available[:count]
        if len(selected) < count:
            raise ValueError(f"Seulement {len(selected)} question(s) non utilisée(s) disponible(s).")
        output_dir = project_root / config["outputdir"]
        rng = random.Random()
        for question in selected:
            video_path, srt_path, segments = render_video_fn(question, config, output_dir, rng)
            used.add(question["id"])
            save_archive_fn(used)
            metadata_path = output_dir / f"{question['id']}.json"
            metadata_path.write_text(
                json.dumps(metadata_fn(question), ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
            duration = segments[-1].start + segments[-1].duration
            logging.info("Généré: %s (%ss), sous-titres: %s", video_path.name, duration, srt_path.name)
            if args.upload and not args.dry_run and not args.generate_only:
                logging.info("Upload YouTube terminé: %s", upload_youtube_fn(video_path, question, config))
            elif args.upload or config.get("upload_enabled"):
                logging.info("Upload ignoré (dry-run ou generate-only).")
        return 0
    except (ValueError, OSError, RuntimeError, subprocess.CalledProcessError) as exc:
        logging.error("%s", exc)
        return 1
