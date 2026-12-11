#!/usr/bin/env python3
"""Offline-first generator for American English football player Shorts."""

from __future__ import annotations

import argparse
import json
import logging
import random
import re
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path
from textwrap import wrap

ROOT = Path(__file__).resolve().parent
WIDTH, HEIGHT, FPS = 1080, 1920, 30
REQUIRED_FIELDS = {"id", "game", "clues", "answer", "difficulty", "source"}
VALID_DIFFICULTIES = {"easy", "medium", "hard"}
DEFAULT_CONFIG = {
    "content_mode": "gaming_quiz", "content_file": "content.json", "outputdir": "output",
    "assetsdir": "assets/football", "daily_videos": 3, "language": "en-US", "voice_enabled": False,
    "voice_provider": "piper", "music_enabled": False, "upload_enabled": False,
    "songsdir": "assets/songs", "music_volume": 0.25,
    "privacy_status": "private", "schedule_enabled": False, "schedule_start_hour_utc": 12,
    "schedule_interval_hours": 4, "youtube_category_id": "20",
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
PALETTES = [("#10243a", "#ff5b5f"), ("#122b3f", "#ffd166"), ("#102d38", "#45d6c8"), ("#182b2a", "#a8e063")]


@dataclass(frozen=True)
class Segment:
    start: float
    duration: float
    title: str
    body: str


def load_json(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"Impossible de lire {path}: {exc}") from exc


def validate_questions(data) -> list[dict]:
    if not isinstance(data, list):
        raise ValueError("Le contenu doit être une liste JSON de questions.")
    seen = set()
    for index, question in enumerate(data, 1):
        if not isinstance(question, dict):
            raise ValueError(f"Question {index}: objet JSON attendu.")
        missing = REQUIRED_FIELDS - question.keys()
        if missing:
            raise ValueError(f"Question {index}: champs manquants: {', '.join(sorted(missing))}.")
        question_id = str(question["id"]).strip()
        if not question_id or question_id in seen:
            raise ValueError(f"Question {index}: identifiant absent ou dupliqué: {question_id!r}.")
        seen.add(question_id)
        if not isinstance(question["clues"], list) or len(question["clues"]) < 4:
            raise ValueError(f"Question {question_id}: at least four clues are required.")
        if not str(question["source"]).strip():
            raise ValueError(f"Question {question_id}: une source est obligatoire.")
        if question["difficulty"] not in VALID_DIFFICULTIES:
            raise ValueError(f"Question {question_id}: difficulté invalide.")
        if not all(str(question.get(field, "")).strip() for field in ("game", "answer")):
            raise ValueError(f"Question {question_id}: required text cannot be empty.")
        if not all(str(clue).strip() for clue in question["clues"]):
            raise ValueError(f"Question {question_id}: clues cannot be empty.")
    return data


def load_config(path: Path) -> dict:
    config = DEFAULT_CONFIG.copy()
    if path.exists():
        loaded = load_json(path)
        if not isinstance(loaded, dict):
            raise ValueError("La configuration doit être un objet JSON.")
        config.update(loaded)
    return config


def archive_path() -> Path:
    return ROOT / "state" / "used_questions.json"


def load_archive() -> set[str]:
    path = archive_path()
    if not path.exists():
        return set()
    data = load_json(path)
    if not isinstance(data, list) or not all(isinstance(item, str) for item in data):
        raise ValueError("state/used_questions.json doit être une liste d'identifiants.")
    return set(data)


def save_archive(used: set[str]) -> None:
    path = archive_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(sorted(used), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def split_lines(text: str, width: int = 32) -> str:
    lines = []
    for source_line in str(text).splitlines() or [""]:
        lines.extend(wrap(" ".join(source_line.split()), width=width, break_long_words=False) or [""])
    return "\n".join(lines)


def srt_timestamp(seconds: float) -> str:
    millis = round(seconds * 1000)
    hours, millis = divmod(millis, 3_600_000)
    minutes, millis = divmod(millis, 60_000)
    secs, millis = divmod(millis, 1000)
    return f"{hours:02}:{minutes:02}:{secs:02},{millis:03}"


def build_segments(question: dict, rng: random.Random) -> list[Segment]:
    clues = list(question["clues"])
    rng.shuffle(clues)
    start = 0.0
    result = [Segment(start, 2.5, "FOOTBALL CHALLENGE", rng.choice(HOOK_TEXTS))]
    start += 2.5
    for index, clue in enumerate(clues[:4], 1):
        duration = max(3.0, min(5.0, 1.8 + len(clue.split()) * 0.22))
        result.append(Segment(start, duration, f"CLUE {index} / 4", split_lines(clue, 30)))
        start += duration
    for duration, title, body in [
        (3, "COUNTDOWN", "3     2     1"),
        (3, "YOUR TURN", rng.choice(CTA_TEXTS)),
    ]:
        result.append(Segment(start, duration, title, body))
        start += duration
    total_duration = sum(segment.duration for segment in result)
    if total_duration > 34.5:
        flexible_indexes = [1, 2, 3, 4]
        fixed_duration = sum(segment.duration for index, segment in enumerate(result) if index not in flexible_indexes)
        flexible_duration = 34.5 - fixed_duration
        scale = flexible_duration / sum(result[index].duration for index in flexible_indexes)
        result = [
            Segment(segment.start, segment.duration * scale if index in flexible_indexes else segment.duration, segment.title, segment.body)
            for index, segment in enumerate(result)
        ]
        start = 0.0
        fitted_result = []
        for segment in result:
            fitted_result.append(Segment(start, segment.duration, segment.title, segment.body))
            start += segment.duration
        result = fitted_result
    return result


def write_srt(segments: list[Segment], path: Path) -> None:
    entries = []
    for number, segment in enumerate(segments, 1):
        text = f"{segment.title}\n{segment.body}"
        entries.append(f"{number}\n{srt_timestamp(segment.start)} --> {srt_timestamp(segment.start + segment.duration)}\n{text}\n")
    path.write_text("\n".join(entries), encoding="utf-8")


def ffmpeg_command(args: list[str]) -> None:
    if not shutil.which("ffmpeg"):
        raise RuntimeError("FFmpeg est introuvable. Installez-le avant de générer une vidéo.")
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *args], check=True)


def render_segment(segment: Segment, text_file: Path, path: Path, palette: tuple[str, str]) -> None:
    render_segment_with_background(segment, text_file, path, palette, None)


def find_background(assets_dir: Path) -> Path | None:
    goal_video = assets_dir / "goal.mp4"
    if goal_video.exists():
        return goal_video
    for extension in ("*.mp4", "*.webm", "*.mov", "*.jpg", "*.jpeg", "*.png"):
        candidates = sorted(assets_dir.glob(extension))
        if candidates:
            return candidates[0]
    return None


def find_song(songs_dir: Path, rng: random.Random) -> Path | None:
    songs = []
    for extension in ("*.mp3", "*.wav", "*.m4a", "*.aac", "*.ogg"):
        songs.extend(songs_dir.glob(extension))
    return rng.choice(sorted(songs)) if songs else None


def media_duration(path: Path) -> float:
    try:
        return float(subprocess.check_output([
            "ffprobe", "-v", "error", "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1", str(path),
        ], text=True).strip())
    except (OSError, subprocess.CalledProcessError, ValueError) as exc:
        raise RuntimeError(f"Could not read media duration for {path}: {exc}") from exc


def render_segment_with_background(
    segment: Segment,
    text_file: Path,
    path: Path,
    palette: tuple[str, str],
    background_path: Path | None,
    background_offset: float = 0.0,
) -> None:
    background, accent = palette
    title, *body_lines = text_file.read_text(encoding="utf-8").splitlines()
    title_path = text_file.parent / f"{text_file.stem}.title"
    title_path.write_text(title, encoding="utf-8")
    longest_line = max((len(line) for line in body_lines), default=0)
    body_font_size = 60 if longest_line <= 18 else 52 if longest_line <= 23 else 46 if longest_line <= 28 else 40
    body_line_step = body_font_size + 24
    body_height = len(body_lines) * body_line_step
    body_start = 760 + max(0, (430 - body_height) // 2)
    filter_parts = [
        "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920",
        "eq=brightness=-0.06:contrast=1.08:saturation=1.28",
        "drawbox=x=0:y=0:w=1080:h=1920:color=black@0.08:t=fill",
        f"drawbox=x=42:y=470:w=996:h=930:color={background}@0.42:t=fill",
        f"drawbox=x=42:y=470:w=996:h=12:color={accent}:t=fill",
        f"drawbox=x=42:y=470:w=14:h=930:color={accent}@0.88:t=fill",
        f"drawtext=fontfile=/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf:textfile={title_path}:fontcolor={accent}:fontsize=42:x=(w-text_w)/2:y=520:shadowcolor=black@0.65:shadowx=2:shadowy=2:expansion=none",
    ]
    for index, line in enumerate(body_lines):
        line_path = text_file.parent / f"{text_file.stem}.line{index}"
        line_path.write_text(line, encoding="utf-8")
        filter_parts.append(
            f"drawtext=fontfile=/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf:textfile={line_path}:fontcolor=white:fontsize={body_font_size}:x=(w-text_w)/2:y={body_start + index * body_line_step}:shadowcolor=black@0.78:shadowx=3:shadowy=3:expansion=none"
        )
    filter_parts.extend([
        f"drawtext=fontfile=/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf:text='FOOTBALL  /  GUESS THE PLAYER':fontcolor=white@0.9:fontsize=28:x=72:y=1510:shadowcolor=black@0.7:shadowx=2:shadowy=2",
        f"drawbox=x='mod(t*120,1080)':y=300:w=220:h=8:color={accent}@0.55:t=fill",
        f"drawbox=x=72:y=1580:w=936:h=10:color=white@0.32:t=fill",
        f"drawbox=x=72:y=1580:w='min(936,936*t/{segment.duration})':h=10:color={accent}:t=fill",
    ])
    filter_graph = ",".join(filter_parts)
    if background_path:
        if background_path.suffix.lower() in {".mp4", ".webm", ".mov"}:
            input_args = ["-stream_loop", "-1", "-ss", str(background_offset), "-i", str(background_path)]
        else:
            input_args = ["-loop", "1", "-i", str(background_path)]
    else:
        input_args = ["-f", "lavfi", "-i", f"color=c={background}:s={WIDTH}x{HEIGHT}:r={FPS}:d={segment.duration}"]
        filter_graph = "drawgrid=w=90:h=90:t=2:c=" + accent + "@0.16," + filter_graph
    ffmpeg_command([*input_args, "-t", str(segment.duration), "-vf", filter_graph, "-c:v", "libx264", "-preset", "veryfast", "-pix_fmt", "yuv420p", "-an", str(path)])


def render_video(question: dict, config: dict, output_dir: Path, rng: random.Random) -> tuple[Path, Path, list[Segment]]:
    segments = build_segments(question, rng)
    output_dir.mkdir(parents=True, exist_ok=True)
    mp4_path = output_dir / f"{question['id']}.mp4"
    captions_dir = output_dir / "captions"
    captions_dir.mkdir(parents=True, exist_ok=True)
    srt_path = captions_dir / f"{question['id']}.srt"
    write_srt(segments, srt_path)
    with tempfile.TemporaryDirectory(prefix="quiz_segments_") as temp:
        temp_dir = Path(temp)
        background_path = find_background(ROOT / config.get("assetsdir", "assets"))
        background_duration = media_duration(background_path) if background_path and background_path.suffix.lower() in {".mp4", ".webm", ".mov"} else 0.0
        song_path = find_song(ROOT / config.get("songsdir", "assets/songs"), rng) if config.get("music_enabled") else None
        video_duration = sum(segment.duration for segment in segments)
        segment_files = []
        for index, segment in enumerate(segments):
            text_file = temp_dir / f"text_{index}.txt"
            text_file.write_text(f"{segment.title}\n{segment.body}", encoding="utf-8")
            segment_path = temp_dir / f"segment_{index}.mp4"
            max_offset = max(0.0, background_duration - segment.duration)
            background_offset = rng.uniform(0.0, max_offset) if max_offset else 0.0
            render_segment_with_background(segment, text_file, segment_path, PALETTES[index % len(PALETTES)], background_path, background_offset)
            segment_files.append(segment_path)
        concat_file = temp_dir / "concat.txt"
        concat_file.write_text("\n".join(f"file '{path}'" for path in segment_files) + "\n", encoding="utf-8")
        ffmpeg_command(["-f", "concat", "-safe", "0", "-i", str(concat_file), "-c", "copy", str(mp4_path)])
        voice_path = maybe_generate_voice(question, segments, config, temp_dir)
        if voice_path or song_path:
            final_path = temp_dir / "final_audio.mp4"
            audio_inputs = ["-i", str(mp4_path)]
            filters = []
            audio_labels = []
            audio_index = 1
            if voice_path:
                audio_inputs.extend(["-i", str(voice_path)])
                filters.append(f"[{audio_index}:a]volume=1[voice]")
                audio_labels.append("[voice]")
                audio_index += 1
            if song_path:
                song_duration = media_duration(song_path)
                max_offset = song_duration - video_duration - 10.0
                song_offset = rng.uniform(10.0, max_offset) if max_offset >= 10.0 else 0.0
                logging.info("Music: %s, random start %.1fs, volume %.0f%%", song_path.name, song_offset, float(config.get("music_volume", 0.25)) * 100)
                audio_inputs.extend(["-ss", str(song_offset), "-t", str(video_duration), "-i", str(song_path)])
                filters.append(f"[{audio_index}:a]volume={float(config.get('music_volume', 0.25))}[music]")
                audio_labels.append("[music]")
            if len(audio_labels) == 1:
                filters.append(f"{audio_labels[0]}apad,atrim=duration={video_duration}[audio]")
            else:
                filters.append(f"{''.join(audio_labels)}amix=inputs={len(audio_labels)}:duration=longest:dropout_transition=0,atrim=duration={video_duration}[audio]")
            ffmpeg_command([*audio_inputs, "-filter_complex", ";".join(filters), "-map", "0:v", "-map", "[audio]", "-c:v", "copy", "-c:a", "aac", "-b:a", "128k", "-t", str(video_duration), str(final_path)])
            shutil.copy2(final_path, mp4_path)
    return mp4_path, srt_path, segments


def metadata(question: dict) -> dict:
    return {
        "title": f"Guess the Football Player: {question['answer']}",
        "description": f"Can you guess this football player from the clues?\n\nVerification source: {question['source']}\n\nDrop your answer in the comments.",
        "hashtags": ["#Football", "#Soccer", "#GuessThePlayer", "#Shorts"],
        "tags": ["football", "soccer quiz", "guess the player", question["difficulty"]],
    }


def voice_script(question: dict, segment: Segment) -> str:
    if segment.title == "FOOTBALL CHALLENGE":
        return segment.body
    if segment.title.startswith("CLUE"):
        return f"{segment.title}. {segment.body.replace(chr(10), ' ')}"
    if segment.title == "COUNTDOWN":
        return "Three... two... one!"
    return segment.body


def piper_binary(config: dict) -> str | None:
    configured = config.get("piper_command")
    candidates = [configured] if configured else [str(ROOT / ".venv" / "bin" / "piper"), shutil.which("piper")]
    for candidate in candidates:
        if not candidate or not Path(candidate).exists() and not shutil.which(candidate):
            continue
        try:
            help_result = subprocess.run([candidate, "--help"], capture_output=True, text=True, check=False)
        except OSError:
            continue
        if "--model" in help_result.stdout + help_result.stderr:
            return candidate
    return None


def synthesize_piper(piper: str, model: Path, text: str, output: Path, length_scale: str, sentence_silence: str) -> None:
    subprocess.run([
        piper, "--model", str(model), "--length-scale", length_scale,
        "--sentence-silence", sentence_silence, "--output_file", str(output),
    ], input=text, text=True, check=True)


def synthesize_countdown(piper: str, model: Path, directory: Path, length_scale: str) -> Path:
    words = []
    for index, word in enumerate(("Three", "Two", "One")):
        word_path = directory / f"countdown_{index}.wav"
        synthesize_piper(piper, model, word, word_path, length_scale, "0")
        words.append(word_path)
    output = directory / "countdown_spaced.wav"
    gap = "0.75"
    ffmpeg_command([
        "-i", str(words[0]), "-f", "lavfi", "-t", gap, "-i", "anullsrc=r=22050:cl=mono",
        "-i", str(words[1]), "-f", "lavfi", "-t", gap, "-i", "anullsrc=r=22050:cl=mono",
        "-i", str(words[2]), "-filter_complex",
        "[0:a][1:a][2:a][3:a][4:a]concat=n=5:v=0:a=1[a]", "-map", "[a]",
        "-ar", "22050", "-ac", "1", str(output),
    ])
    return output


def maybe_generate_voice(question: dict, segments: list[Segment], config: dict, directory: Path) -> Path | None:
    if not config.get("voice_enabled"):
        return None
    piper = piper_binary(config)
    model_value = config.get("voice_model", "assets/voice/en_US-ryan-high.onnx")
    model = Path(model_value)
    if not model.is_absolute():
        model = ROOT / model
    if not piper or not model.exists():
        logging.warning("Voix désactivée: Piper TTS ou voice_model local est absent.")
        return None
    normalized_files = []
    for index, segment in enumerate(segments):
        source_path = directory / f"voice_{index}.wav"
        normalized_path = directory / f"voice_{index}_fit.wav"
        length_scale = str(config.get("voice_length_scale", 0.9))
        if segment.title == "COUNTDOWN":
            source_path = synthesize_countdown(piper, model, directory, length_scale)
        else:
            synthesize_piper(piper, model, voice_script(question, segment), source_path, length_scale, str(config.get("voice_sentence_silence", 0.15)))
        source_duration = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(source_path)], text=True).strip())
        filters = []
        if source_duration > segment.duration:
            speed = min(2.0, source_duration / segment.duration)
            filters.append(f"atempo={speed:.4f}")
            logging.warning("Voice for %s is %.1fs long; speeding it up %.2fx to fit %.1fs.", segment.title, source_duration, speed, segment.duration)
        filters.extend(["apad", f"atrim=duration={segment.duration}"])
        ffmpeg_command(["-i", str(source_path), "-af", ",".join(filters), "-ar", "22050", "-ac", "1", str(normalized_path)])
        normalized_files.append(normalized_path)
    concat_file = directory / "voice_concat.txt"
    concat_file.write_text("\n".join(f"file '{path}'" for path in normalized_files) + "\n", encoding="utf-8")
    voice_path = directory / "voice.wav"
    ffmpeg_command(["-f", "concat", "-safe", "0", "-i", str(concat_file), "-c", "copy", str(voice_path)])
    return voice_path


def upload_youtube(video_path: Path, question: dict, config: dict) -> str:
    try:
        from googleapiclient.discovery import build
        from googleapiclient.http import MediaFileUpload
        from google_auth_oauthlib.flow import InstalledAppFlow
    except ImportError as exc:
        raise RuntimeError("Dépendances YouTube absentes; installez requirements.txt pour uploader.") from exc
    credentials_path = ROOT / "client_secret.json"
    if not credentials_path.exists():
        raise RuntimeError("client_secret.json est requis pour OAuth Desktop et ne doit jamais être versionné.")
    flow = InstalledAppFlow.from_client_secrets_file(str(credentials_path), ["https://www.googleapis.com/auth/youtube.upload"])
    credentials = flow.run_local_server(port=0)
    service = build("youtube", "v3", credentials=credentials)
    info = metadata(question)
    request = service.videos().insert(part="snippet,status", body={"snippet": {
        "title": info["title"][:100], "description": info["description"],
        "tags": info["tags"], "categoryId": str(config["youtube_category_id"]),
    }, "status": {"privacyStatus": config["privacy_status"]}}, media_body=MediaFileUpload(str(video_path), mimetype="video/mp4"))
    return request.execute()["id"]


def main() -> int:
    parser = argparse.ArgumentParser(description="Génère des Shorts de quiz gaming hors ligne.")
    parser.add_argument("--config", type=Path, default=ROOT / "config.json")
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
            save_archive(set())
            print("Archive reset: all question ids are available again.")
            return 0
        content_path = args.content or ROOT / config["content_file"]
        questions = validate_questions(load_json(content_path))
        if args.validate_content:
            print(f"OK: {len(questions)} question(s) valides.")
            return 0
        used = load_archive()
        available = [question for question in questions if question["id"] not in used]
        count = args.count if args.count is not None else int(config["daily_videos"])
        if count < 1:
            raise ValueError("--count doit être supérieur ou égal à 1.")
        selected = available[:count]
        if len(selected) < count:
            raise ValueError(f"Seulement {len(selected)} question(s) non utilisée(s) disponible(s).")
        output_dir = ROOT / config["outputdir"]
        rng = random.Random()
        for question in selected:
            video_path, srt_path, segments = render_video(question, config, output_dir, rng)
            used.add(question["id"])
            save_archive(used)
            (output_dir / f"{question['id']}.json").write_text(json.dumps(metadata(question), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            logging.info("Généré: %s (%ss), sous-titres: %s", video_path.name, segments[-1].start + segments[-1].duration, srt_path.name)
            if args.upload and not args.dry_run and not args.generate_only:
                logging.info("Upload YouTube terminé: %s", upload_youtube(video_path, question, config))
            elif args.upload or config.get("upload_enabled"):
                logging.info("Upload ignoré (dry-run ou generate-only).")
        return 0
    except (ValueError, OSError, RuntimeError, subprocess.CalledProcessError) as exc:
        logging.error("%s", exc)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())