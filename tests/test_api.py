import base64
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from backend import server
from backend.practice import Practice


class ApiTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.practice = Practice(Path(self.temp.name) / "words.json")
        self.patch = patch.object(server, "practice", self.practice)
        self.patch.start()
        self.env = patch.dict("os.environ", {"ADMIN_USERNAME": "admin", "ADMIN_PASSWORD": "admin", "COOKIE_SECURE": "0"})
        self.env.start()
        self.client = TestClient(server.app)
        self.headers = {"X-Requested-With": "XMLHttpRequest"}

    def tearDown(self):
        self.client.close()
        self.env.stop()
        self.patch.stop()
        self.temp.cleanup()

    def login(self):
        return self.client.post("/api/login", json={"username": "admin", "password": "admin"}, headers=self.headers)

    def test_auth_and_static(self):
        self.assertEqual(self.client.get("/", follow_redirects=False).status_code, 200)
        self.assertEqual(self.client.get("/manage.html", follow_redirects=False).status_code, 303)
        self.assertEqual(self.client.get("/api/words").status_code, 401)
        self.assertEqual(self.client.post("/api/login", json={"username": "admin", "password": "admin"}).status_code, 403)
        self.assertEqual(self.login().status_code, 200)
        self.assertEqual(self.client.get("/manage.html").status_code, 200)
        self.assertEqual(self.client.post("/api/logout", headers=self.headers).status_code, 200)
        self.assertEqual(self.client.get("/api/words").status_code, 401)

    def test_word_import_and_practice(self):
        self.login()
        saved = self.client.post("/api/words/save", headers=self.headers, json={
            "word": "cat", "ipa": "/kæt/", "meaning": "猫", "grade": 1, "unit": "Unit 1"})
        self.assertEqual(saved.status_code, 200)
        question = self.client.post("/api/question", json={"grade": 1, "unit": "Unit 1", "mode": "chinese_word"}).json()
        self.assertEqual(question["prompt"], "猫")
        self.assertTrue(self.client.post("/api/check", json={"id": question["id"], "answer": "Cat"}).json()["correct"])
        content = base64.b64encode("word,ipa,meaning\ndog,/dɒɡ/,狗\n".encode()).decode()
        result = self.client.post("/api/import", headers=self.headers, json={"filename": "test.csv", "content": content, "confirm": True})
        self.assertEqual(result.json()["added"], 1)
        self.assertEqual(len(self.client.get("/api/words").json()), 2)
        self.assertEqual(self.client.post("/api/check", json={"id": "missing", "answer": "cat"}).status_code, 404)

    def test_audio_variants(self):
        self.practice.save_word("and", "/ænd; ɛnd/")
        question = self.client.post("/api/question", json={"mode": "ipa"}).json()
        self.assertEqual(question["variants"], ["ænd", "ɛnd"])
        with patch.object(server, "synthesize_ipa", return_value=b"wav") as synth:
            response = self.client.post("/api/audio", json={"id": question["id"], "index": 1})
            self.assertEqual(response.status_code, 200)
            synth.assert_called_once_with("ɛnd")
            self.assertEqual(self.client.post("/api/audio", json={"id": question["id"], "index": 2}).status_code, 400)
