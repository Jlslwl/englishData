import tempfile
import unittest
from pathlib import Path

from backend.practice import Practice


class ModeTests(unittest.TestCase):
    def test_scopes_modes_and_repeat(self):
        with tempfile.TemporaryDirectory() as directory:
            practice = Practice(Path(directory) / "words.json")
            practice.save_word("cat", "/kæt/", meaning="猫", grade=1, unit="Unit 1")
            practice.save_word("dog", "/dɒɡ/", meaning="狗", grade=1, unit="Unit 2")
            practice.save_word("I like apples.", "/aɪ laɪk ˈæpəlz/", meaning="我喜欢苹果", grade=2, unit="Unit 1")
            q = practice.next_question(grade=1, unit="Unit 1", mode="chinese_word")
            self.assertEqual(q["prompt"], "猫")
            self.assertNotIn("ipa", q)
            sentence = practice.next_question(grade=2, unit="Unit 1", mode="translation")
            self.assertEqual(sentence["prompt"], "我喜欢苹果")
            self.assertTrue(practice.check(sentence["id"], "I like apples"))
            first = practice.next_question(grade=1, mode="ipa")
            second = practice.next_question(grade=1, mode="ipa", previous=first["id"])
            self.assertNotEqual(practice.pronunciation(first["id"]), practice.pronunciation(second["id"]))
            with self.assertRaises(ValueError):
                practice.next_question(grade=1, mode="translation")
            with self.assertRaises(ValueError):
                practice.next_question(mode="invalid")
