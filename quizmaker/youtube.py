"""YouTube metadata and optional OAuth upload integration."""

from pathlib import Path


def metadata(question: dict) -> dict:
    return {
        "title": f"Guess the Football Player: {question['answer']}",
        "description": (
            f"Can you guess this football player from the clues?\n\n"
            f"Verification source: {question['source']}\n\n"
            "Drop your answer in the comments."
        ),
        "hashtags": ["#Football", "#Soccer", "#GuessThePlayer", "#Shorts"],
        "tags": ["football", "soccer quiz", "guess the player", question["difficulty"]],
    }


def upload_youtube(video_path: Path, question: dict, config: dict, project_root: Path) -> str:
    try:
        from googleapiclient.discovery import build
        from googleapiclient.http import MediaFileUpload
        from google_auth_oauthlib.flow import InstalledAppFlow
    except ImportError as exc:
        raise RuntimeError("Dépendances YouTube absentes; installez requirements.txt pour uploader.") from exc
    credentials_path = project_root / "client_secret.json"
    if not credentials_path.exists():
        raise RuntimeError("client_secret.json est requis pour OAuth Desktop et ne doit jamais être versionné.")
    flow = InstalledAppFlow.from_client_secrets_file(
        str(credentials_path),
        ["https://www.googleapis.com/auth/youtube.upload"],
    )
    credentials = flow.run_local_server(port=0)
    service = build("youtube", "v3", credentials=credentials)
    info = metadata(question)
    request = service.videos().insert(
        part="snippet,status",
        body={
            "snippet": {
                "title": info["title"][:100],
                "description": info["description"],
                "tags": info["tags"],
                "categoryId": str(config["youtube_category_id"]),
            },
            "status": {"privacyStatus": config["privacy_status"]},
        },
        media_body=MediaFileUpload(str(video_path), mimetype="video/mp4"),
    )
    return request.execute()["id"]
