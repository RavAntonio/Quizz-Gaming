"""Loading, validating, and archiving quiz content."""

import json
from pathlib import Path

from quizmaker.models import DEFAULT_CONFIG, REQUIRED_FIELDS, VALID_DIFFICULTIES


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


def archive_path(project_root: Path) -> Path:
    return project_root / "state" / "used_questions.json"


def load_archive(project_root: Path) -> set[str]:
    path = archive_path(project_root)
    if not path.exists():
        return set()
    data = load_json(path)
    if not isinstance(data, list) or not all(isinstance(item, str) for item in data):
        raise ValueError("state/used_questions.json doit être une liste d'identifiants.")
    return set(data)


def save_archive(used: set[str], project_root: Path) -> None:
    path = archive_path(project_root)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(sorted(used), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
