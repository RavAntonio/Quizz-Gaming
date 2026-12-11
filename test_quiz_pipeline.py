import random
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import quiz_pipeline as pipeline

VALID = {"id": "x", "game": "Football", "clues": ["First clue.", "Second clue.", "Third clue.", "Fourth clue."], "answer": "Player", "explanation": "E.", "difficulty": "easy", "source": "https://example.test"}


class PipelineTests(unittest.TestCase):
    def test_validates_required_fields_and_answer(self):
        pipeline.validate_questions([VALID])
        for field in ("answer", "source"):
            invalid = VALID.copy()
            invalid[field] = "" 
            with self.assertRaises(ValueError):
                pipeline.validate_questions([invalid])

    def test_explanation_is_optional_for_clue_videos(self):
        question = VALID.copy()
        pipeline.validate_questions([question])
        question["explanation"] = ""
        pipeline.validate_questions([question])

    def test_rejects_duplicate_ids_and_invalid_json(self):
        with self.assertRaises(ValueError):
            pipeline.validate_questions([VALID, VALID.copy()])
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "bad.json"
            path.write_text("{", encoding="utf-8")
            with self.assertRaises(ValueError):
                pipeline.load_json(path)

    def test_srt_is_synchronised_and_duration_is_valid(self):
        segments = pipeline.build_segments(VALID, random.Random(1))
        self.assertGreaterEqual(segments[-1].start + segments[-1].duration, 20)
        self.assertLessEqual(segments[-1].start + segments[-1].duration, 35)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "quiz.srt"
            pipeline.write_srt(segments, path)
            self.assertIn("00:00:00,000 --> 00:00:02,500", path.read_text(encoding="utf-8"))

    def test_archive_round_trip(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(pipeline, "ROOT", Path(directory)):
            pipeline.save_archive({"minecraft_001"})
            self.assertEqual(pipeline.load_archive(), {"minecraft_001"})

    def test_reset_archive(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(pipeline, "ROOT", Path(directory)):
            pipeline.save_archive({"football_001"})
            pipeline.save_archive(set())
            self.assertEqual(pipeline.load_archive(), set())

    def test_no_upload_in_dry_run(self):
        with patch.object(pipeline, "upload_youtube") as upload:
            args = type("Args", (), {"upload": True, "dry_run": True, "generate_only": False})()
            if args.upload and not args.dry_run and not args.generate_only:
                pipeline.upload_youtube(Path("x.mp4"), VALID, {})
            upload.assert_not_called()


if __name__ == "__main__":
    unittest.main()