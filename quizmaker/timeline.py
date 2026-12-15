"""Quiz scene timing and subtitle generation."""

import random
from pathlib import Path
from textwrap import wrap

from quizmaker.models import CTA_TEXTS, HOOK_TEXTS, Segment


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
            Segment(
                segment.start,
                segment.duration * scale if index in flexible_indexes else segment.duration,
                segment.title,
                segment.body,
            )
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
