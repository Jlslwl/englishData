import base64
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path

from backend import auth
from backend.importer import read_import
from backend.practice import Practice


class GroupAuthTests(unittest.TestCase):
    def test_admin_session(self):
        self.assertIsNone(auth.login("admin", "wrong"))
        token = auth.login("admin", "admin")
        self.assertTrue(auth.authenticated(token))
        self.assertEqual(auth.session_token("admin_session=" + token), token)
        auth.logout(token)
        self.assertFalse(auth.authenticated(token))

    def test_existing_database_upgrade(self):
        with tempfile.TemporaryDirectory() as directory:
            legacy = Path(directory) / "words.json"
            db = legacy.with_suffix(".sqlite3")
            with sqlite3.connect(db) as conn:
                conn.execute("CREATE TABLE words (id INTEGER PRIMARY KEY, word TEXT, normalized TEXT UNIQUE, ipa TEXT, meaning TEXT, image TEXT)")
                conn.execute("INSERT INTO words VALUES (1,'cat','cat','/kæt/','猫','')")
                conn.execute("CREATE TABLE metadata (key TEXT PRIMARY KEY, value TEXT)")
                conn.execute("INSERT INTO metadata VALUES ('json_migration','done')")
            practice = Practice(legacy)
            self.assertIsNone(practice.list_words()[0]["grade"])
            practice.save_word("cat", "/kæt/", original="cat", meaning="猫", grade=2, unit="Unit 1")
            row = Practice(legacy).list_words()[0]
            self.assertEqual((row["grade"], row["unit"]), (2, "Unit 1"))

    def test_group_import(self):
        data = "英文单词,音标,中文解释,年级,单元\ncat,/kæt/,猫,二年级,Unit 1\n"
        rows, errors = read_import("test.csv", base64.b64encode(data.encode()).decode())
        self.assertFalse(errors)
        with tempfile.TemporaryDirectory() as directory:
            practice = Practice(Path(directory) / "words.json")
            self.assertEqual(practice.import_words(rows)["added"], 1)
            self.assertEqual(practice.list_words()[0]["grade"], 2)
            self.assertEqual(practice.list_words()[0]["unit"], "Unit 1")
