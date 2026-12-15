"""FFmpeg rendering for vertical quiz videos."""

import logging
import random
import shutil
import tempfile
from pathlib import Path

from quizmaker.ffmpeg import ffmpeg_command, media_duration
from quizmaker.models import FPS, HEIGHT, PALETTES, WIDTH, Segment
from quizmaker.timeline import build_segments, write_srt
from quizmaker.voice import maybe_generate_voice


VIDEO_EXTENSIONS = {".mp4", ".webm", ".mov"}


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
    filter_parts.extend(
        [
            "drawtext=fontfile=/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf:text='FOOTBALL  /  GUESS THE PLAYER':fontcolor=white@0.9:fontsize=28:x=72:y=1510:shadowcolor=black@0.7:shadowx=2:shadowy=2",
            f"drawbox=x='mod(t*120,1080)':y=300:w=220:h=8:color={accent}@0.55:t=fill",
            "drawbox=x=72:y=1580:w=936:h=10:color=white@0.32:t=fill",
            f"drawbox=x=72:y=1580:w='min(936,936*t/{segment.duration})':h=10:color={accent}:t=fill",
        ]
    )
    filter_graph = ",".join(filter_parts)
    if background_path:
        if background_path.suffix.lower() in VIDEO_EXTENSIONS:
            input_args = ["-stream_loop", "-1", "-ss", str(background_offset), "-i", str(background_path)]
        else:
            input_args = ["-loop", "1", "-i", str(background_path)]
    else:
        input_args = ["-f", "lavfi", "-i", f"color=c={background}:s={WIDTH}x{HEIGHT}:r={FPS}:d={segment.duration}"]
        filter_graph = "drawgrid=w=90:h=90:t=2:c=" + accent + "@0.16," + filter_graph
    ffmpeg_command(
        [
            *input_args,
            "-t",
            str(segment.duration),
            "-vf",
            filter_graph,
            "-c:v",
            "libx264",
            "-preset",
            "veryfast",
            "-pix_fmt",
            "yuv420p",
            "-an",
            str(path),
        ]
    )


def render_video(
    question: dict,
    config: dict,
    output_dir: Path,
    rng: random.Random,
    project_root: Path,
) -> tuple[Path, Path, list[Segment]]:
    segments = build_segments(question, rng)
    output_dir.mkdir(parents=True, exist_ok=True)
    mp4_path = output_dir / f"{question['id']}.mp4"
    captions_dir = output_dir / "captions"
    captions_dir.mkdir(parents=True, exist_ok=True)
    srt_path = captions_dir / f"{question['id']}.srt"
    write_srt(segments, srt_path)
    with tempfile.TemporaryDirectory(prefix="quiz_segments_") as temp:
        temp_dir = Path(temp)
        background_path = find_background(project_root / config.get("assetsdir", "assets"))
        background_duration = (
            media_duration(background_path)
            if background_path and background_path.suffix.lower() in VIDEO_EXTENSIONS
            else 0.0
        )
        song_path = (
            find_song(project_root / config.get("songsdir", "assets/songs"), rng)
            if config.get("music_enabled")
            else None
        )
        video_duration = sum(segment.duration for segment in segments)
        segment_files = []
        for index, segment in enumerate(segments):
            text_file = temp_dir / f"text_{index}.txt"
            text_file.write_text(f"{segment.title}\n{segment.body}", encoding="utf-8")
            segment_path = temp_dir / f"segment_{index}.mp4"
            max_offset = max(0.0, background_duration - segment.duration)
            background_offset = rng.uniform(0.0, max_offset) if max_offset else 0.0
            render_segment_with_background(
                segment,
                text_file,
                segment_path,
                PALETTES[index % len(PALETTES)],
                background_path,
                background_offset,
            )
            segment_files.append(segment_path)
        concat_file = temp_dir / "concat.txt"
        concat_file.write_text("\n".join(f"file '{path}'" for path in segment_files) + "\n", encoding="utf-8")
        ffmpeg_command(["-f", "concat", "-safe", "0", "-i", str(concat_file), "-c", "copy", str(mp4_path)])
        voice_path = maybe_generate_voice(question, segments, config, temp_dir, project_root)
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
                logging.info(
                    "Music: %s, random start %.1fs, volume %.0f%%",
                    song_path.name,
                    song_offset,
                    float(config.get("music_volume", 0.25)) * 100,
                )
                audio_inputs.extend(["-ss", str(song_offset), "-t", str(video_duration), "-i", str(song_path)])
                filters.append(f"[{audio_index}:a]volume={float(config.get('music_volume', 0.25))}[music]")
                audio_labels.append("[music]")
            if len(audio_labels) == 1:
                filters.append(f"{audio_labels[0]}apad,atrim=duration={video_duration}[audio]")
            else:
                filters.append(
                    f"{''.join(audio_labels)}amix=inputs={len(audio_labels)}:duration=longest:"
                    f"dropout_transition=0,atrim=duration={video_duration}[audio]"
                )
            ffmpeg_command(
                [
                    *audio_inputs,
                    "-filter_complex",
                    ";".join(filters),
                    "-map",
                    "0:v",
                    "-map",
                    "[audio]",
                    "-c:v",
                    "copy",
                    "-c:a",
                    "aac",
                    "-b:a",
                    "128k",
                    "-t",
                    str(video_duration),
                    str(final_path),
                ]
            )
            shutil.copy2(final_path, mp4_path)
    return mp4_path, srt_path, segments
