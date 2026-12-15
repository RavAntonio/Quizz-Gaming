"""Optional Piper text-to-speech generation and audio fitting."""

import logging
import shutil
import subprocess
from pathlib import Path

from quizmaker.ffmpeg import ffmpeg_command, media_duration
from quizmaker.models import Segment


def voice_script(question: dict, segment: Segment) -> str:
    if segment.title == "FOOTBALL CHALLENGE":
        return segment.body
    if segment.title.startswith("CLUE"):
        return f"{segment.title}. {segment.body.replace(chr(10), ' ')}"
    if segment.title == "COUNTDOWN":
        return "Three... two... one!"
    return segment.body


def piper_binary(config: dict, project_root: Path) -> str | None:
    configured = config.get("piper_command")
    candidates = [configured] if configured else [str(project_root / ".venv" / "bin" / "piper"), shutil.which("piper")]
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


def synthesize_piper(
    piper: str,
    model: Path,
    text: str,
    output: Path,
    length_scale: str,
    sentence_silence: str,
) -> None:
    subprocess.run(
        [
            piper,
            "--model",
            str(model),
            "--length-scale",
            length_scale,
            "--sentence-silence",
            sentence_silence,
            "--output_file",
            str(output),
        ],
        input=text,
        text=True,
        check=True,
    )


def synthesize_countdown(piper: str, model: Path, directory: Path, length_scale: str) -> Path:
    words = []
    for index, word in enumerate(("Three", "Two", "One")):
        word_path = directory / f"countdown_{index}.wav"
        synthesize_piper(piper, model, word, word_path, length_scale, "0")
        words.append(word_path)
    output = directory / "countdown_spaced.wav"
    gap = "0.75"
    ffmpeg_command(
        [
            "-i",
            str(words[0]),
            "-f",
            "lavfi",
            "-t",
            gap,
            "-i",
            "anullsrc=r=22050:cl=mono",
            "-i",
            str(words[1]),
            "-f",
            "lavfi",
            "-t",
            gap,
            "-i",
            "anullsrc=r=22050:cl=mono",
            "-i",
            str(words[2]),
            "-filter_complex",
            "[0:a][1:a][2:a][3:a][4:a]concat=n=5:v=0:a=1[a]",
            "-map",
            "[a]",
            "-ar",
            "22050",
            "-ac",
            "1",
            str(output),
        ]
    )
    return output


def maybe_generate_voice(
    question: dict,
    segments: list[Segment],
    config: dict,
    directory: Path,
    project_root: Path,
) -> Path | None:
    if not config.get("voice_enabled"):
        return None
    piper = piper_binary(config, project_root)
    model_value = config.get("voice_model", "assets/voice/en_US-ryan-high.onnx")
    model = Path(model_value)
    if not model.is_absolute():
        model = project_root / model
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
            synthesize_piper(
                piper,
                model,
                voice_script(question, segment),
                source_path,
                length_scale,
                str(config.get("voice_sentence_silence", 0.15)),
            )
        source_duration = media_duration(source_path)
        filters = []
        if source_duration > segment.duration:
            speed = min(2.0, source_duration / segment.duration)
            filters.append(f"atempo={speed:.4f}")
            logging.warning(
                "Voice for %s is %.1fs long; speeding it up %.2fx to fit %.1fs.",
                segment.title,
                source_duration,
                speed,
                segment.duration,
            )
        filters.extend(["apad", f"atrim=duration={segment.duration}"])
        ffmpeg_command(
            [
                "-i",
                str(source_path),
                "-af",
                ",".join(filters),
                "-ar",
                "22050",
                "-ac",
                "1",
                str(normalized_path),
            ]
        )
        normalized_files.append(normalized_path)
    concat_file = directory / "voice_concat.txt"
    concat_file.write_text("\n".join(f"file '{path}'" for path in normalized_files) + "\n", encoding="utf-8")
    voice_path = directory / "voice.wav"
    ffmpeg_command(["-f", "concat", "-safe", "0", "-i", str(concat_file), "-c", "copy", str(voice_path)])
    return voice_path
