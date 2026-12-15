# Quiz Gaming Shorts

Local generator for American English football player guessing Shorts. It does not download VODs or creator clips. Without a football asset, FFmpeg creates an animated fallback background. Piper voice and YouTube upload are optional.

The code is split into focused modules under `quizmaker/`:

- `content.py` validates quiz data and manages the used-question archive.
- `timeline.py` builds timed scenes and subtitle files.
- `render.py` assembles video scenes and audio with FFmpeg.
- `voice.py` generates and fits optional Piper narration.
- `youtube.py` builds metadata and handles optional uploads.
- `cli.py` coordinates a generation run; `models.py` holds shared defaults and types.

`quiz_pipeline.py` remains available as a backwards-compatible entry point; new runs can use `python -m quizmaker`.

## Installation

```bash
sudo apt install ffmpeg
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt  # upload YouTube + Piper local
cp config.example.json config.json
```

The American Piper model `en_US-ryan-high` is stored in `assets/voice/` and enabled in `config.json` with `voice_enabled: true` and `voice_model`. `en_US-lessac-high` is a softer alternative. Put only licensed media in `assets/football/`; see [assets/README.md](assets/README.md) for formats and sources. A local image or video is cropped and darkened behind the clues. Music is selected randomly from `assets/songs/`, starts at a random point at least 10 seconds after the beginning when possible, leaves at least 10 seconds before the source ending, and is mixed at `music_volume: 0.25` under the voice.

Each video opens with “Guess the football player”, shows four clues one at a time, counts down, reveals the player, and ends with “Drop your answer in the comments.”

## Commandes

```bash
python -m quizmaker --validate-content
python -m quizmaker --generate-only --count 1
python -m quizmaker --dry-run --count 3
python -m quizmaker --upload --count 1
python -m unittest discover -v
```

Chaque génération produit un MP4 vertical 1080x1920, un fichier SRT séparé dans `output/captions/` et un JSON de métadonnées dans `output/`. Le dossier séparé évite que certains lecteurs le chargent automatiquement par-dessus le texte intégré. Les identifiants sont archivés après une génération FFmpeg réussie. `--dry-run` n'effectue jamais d'upload ; `--generate-only` force également l'absence d'upload.

Le texte est déjà intégré dans le MP4. Si ton lecteur affiche aussi le fichier `.srt` comme sous-titres externes, désactive l'affichage des sous-titres pour éviter de voir le texte deux fois. Le SRT reste utile pour YouTube et l'accessibilité.

## YouTube

L'upload utilise OAuth Desktop et demande un `client_secret.json` local non versionné. Le fichier doit provenir de votre propre projet Google Cloud avec YouTube Data API v3 activée. Aucun secret n'est inclus dans le code.

## Limites connues

- Les écrans sont concaténés avec une barre animée ; aucune image ou musique n'est téléchargée automatiquement.
- La voix Piper est prévue dans la configuration mais n'est pas nécessaire à la génération.
- La programmation YouTube est conservée dans la configuration, mais l'upload de base utilise le statut de confidentialité configuré.
- Les sources doivent être vérifiées par l'utilisateur avant publication.