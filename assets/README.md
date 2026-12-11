# Backgrounds

For the football project, place the goal compilation at `assets/goal.mp4`. It is selected first and a random excerpt is used independently for each screen on every generation. The video is cropped to 1080x1920 and darkened behind the clues.

Important: the supplied `goal.mp4` visibly contains an `@SH10COMPS` watermark. Only publish it if you own the footage or have permission to reuse it. A watermark is not proof of a reuse license.

For other local backgrounds, the generator selects the first matching file in this order:

1. `*.mp4`
2. `*.webm`
3. `*.mov`
4. `*.jpg`, `*.jpeg`, `*.png`

Use media that you created yourself or downloaded with a licence that permits reuse. Good places to search are:

- Pexels Videos: https://www.pexels.com/videos/
- Pixabay Videos: https://pixabay.com/videos/
- Unsplash Photos: https://unsplash.com/
- Wikimedia Commons: https://commons.wikimedia.org/

Search terms that fit this project: `pixel art dungeon`, `voxel landscape`, `neon gaming room`, `retro arcade`, or `abstract geometric loop`. Keep the licence information with the asset when required.

The pipeline crops the media to 1080x1920, darkens it behind the text, and loops short videos automatically. If this folder is empty, it uses the animated FFmpeg fallback.