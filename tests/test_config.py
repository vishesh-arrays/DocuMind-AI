"""First-run configuration regression tests."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from src import utils


class ConfigTests(unittest.TestCase):
    def test_first_run_creates_local_config_from_example(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            example = root / "config.example.json"
            example.write_text(json.dumps({
                "app_name": "DocuMind AI",
                "ocr": {"tesseract_cmd": "", "language": "eng"},
                "ui": {"theme": "light"},
            }), encoding="utf-8")

            with patch.object(utils, "ROOT", root):
                config = utils.load_config()

            local = root / "config.json"
            self.assertTrue(local.exists())
            self.assertEqual(config["ocr"]["tesseract_cmd"], "")
            self.assertEqual(config["rag"]["chat_model"], "qwen3:4b")
            self.assertEqual(config["ui"]["theme"], "light")

    def test_existing_config_receives_new_default_keys(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "config.json").write_text(
                json.dumps({"ui": {"theme": "dark"}}),
                encoding="utf-8",
            )

            with patch.object(utils, "ROOT", root):
                config = utils.load_config()

            self.assertEqual(config["ui"]["theme"], "dark")
            self.assertEqual(config["rag"]["embedding_model"], "nomic-embed-text")
            self.assertEqual(config["input_dir"], "data/input")


if __name__ == "__main__":
    unittest.main(verbosity=2)
