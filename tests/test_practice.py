import unittest

from backend.practice import Practice


class PracticeTests(unittest.TestCase):
    def setUp(self):
        self.practice = Practice()

    def test_question_and_check(self):
        question = self.practice.next_question()
        self.assertNotIn("word", question)
        word = self.practice.pronunciation(question["id"])
        self.assertTrue(self.practice.check(question["id"], " " + word.upper() + " "))
        self.assertFalse(self.practice.check(question["id"], word + "x"))

    def test_unknown_question(self):
        with self.assertRaises(KeyError):
            self.practice.check("missing", "cat")


class WordManagementTests(unittest.TestCase):
    def test_crud_and_persistence(self):
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "words.json"
            path.write_text("[]", encoding="utf-8")
            practice = Practice(path)
            practice.save_word("Cat", "/kæt/")
            with self.assertRaises(ValueError):
                practice.save_word("cat", "/kæt/")
            practice.save_word("dog", "/dɒɡ/", original="Cat")
            self.assertEqual(Practice(path).list_words()[0]["word"], "dog")
            practice.delete_word("dog")
            self.assertEqual(Practice(path).list_words(), [])
            with self.assertRaises(ValueError):
                practice.next_question()


    def test_sentence_practice(self):
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "words.json"
            path.write_text("[]", encoding="utf-8")
            practice = Practice(path)
            practice.save_word("I like apples.", "/aɪ laɪk ˈæpəlz/", meaning="我喜欢苹果")
            question = practice.next_question()
            self.assertTrue(practice.check(question["id"], "  i  LIKE apples  "))
            self.assertFalse(practice.check(question["id"], "I like apple"))
            with self.assertRaises(ValueError):
                practice.save_word("i like apples!", "/test/")
            practice.save_word("Don't run!", "/dəʊnt rʌn/")
            with self.assertRaises(ValueError):
                practice.save_word("你好", "/test/")


if __name__ == "__main__":
    unittest.main()
