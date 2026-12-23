import unittest
from unittest.mock import patch

from backend.audio import espeak_phonemes, ipa_variants, synthesize_ipa


class AudioTests(unittest.TestCase):
    def test_variants(self):
        self.assertEqual(ipa_variants("/ænd; ɛnd/"), ["ænd", "ɛnd"])
        self.assertEqual(ipa_variants("/riːd/ /red/"), ["riːd", "red"])
        self.assertEqual(ipa_variants("/kæt/"), ["kæt"])

    def test_phonemes(self):
        self.assertEqual(espeak_phonemes("ænd"), "and")
        self.assertEqual(espeak_phonemes("ɛnd"), "End")
        self.assertEqual(espeak_phonemes("ˈtʃɜːtʃ"), "'tS3:tS")
        with self.assertRaises(ValueError):
            espeak_phonemes("☃")

    def test_missing_engine(self):
        with patch("backend.audio.shutil.which", return_value=None):
            with self.assertRaises(RuntimeError):
                synthesize_ipa("ænd")
