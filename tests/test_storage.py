import json
import sqlite3
import tempfile
import unittest
from pathlib import Path

from backend.practice import Practice


class StorageTests(unittest.TestCase):
    def test_migration_runs_once_and_preserves_images(self):
        with tempfile.TemporaryDirectory() as directory:
            legacy = Path(directory) / "words.json"
            legacy.write_text(json.dumps([{"word": "cat", "ipa": "/kæt/", "meaning": "猫",
                                            "image": "/uploads/cat.png"}]), encoding="utf-8")
            practice = Practice(legacy)
            self.assertEqual(practice.list_words()[0]["image"], "/uploads/cat.png")
            practice.delete_word("cat")
            self.assertEqual(Practice(legacy).list_words(), [])
            self.assertTrue(legacy.exists())
            with sqlite3.connect(legacy.with_suffix(".sqlite3")) as conn:
                self.assertEqual(conn.execute("PRAGMA integrity_check").fetchone()[0], "ok")

    def test_changes_persist(self):
        with tempfile.TemporaryDirectory() as directory:
            legacy = Path(directory) / "words.json"
            practice = Practice(legacy)
            practice.save_word("apple", "/æpəl/", meaning="苹果")
            practice.save_word("apples", "/æpəlz/", original="apple", meaning="苹果")
            self.assertEqual(Practice(legacy).list_words()[0]["word"], "apples")
