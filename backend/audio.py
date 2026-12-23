"""Generate playable WAV audio with an installed system speech engine."""
import shutil
import re
import subprocess
import tempfile
import wave
from pathlib import Path


def ipa_variants(ipa):
    """Accept /a/ /b/, /a; b/, and semicolon-separated entries."""
    parts = re.split(r"[;；|\n]+|(?<=/)\s*(?=/)|,\s+", ipa.strip())
    return [part.strip().strip("/[]").strip() for part in parts
            if part.strip().strip("/[]").strip()]


# English IPA to the phoneme alphabet used by eSpeak's [[...]] input.
_PHONEMES = {
    "tʃ": "tS", "dʒ": "dZ", "aɪ": "aI", "aʊ": "aU", "ɔɪ": "OI",
    "əʊ": "oU", "eɪ": "eI", "ɪə": "I@", "eə": "e@", "ʊə": "U@",
    "ɜː": "3:", "ɑː": "A:", "ɔː": "O:", "iː": "i:", "uː": "u:",
    "ɑ": "A", "ɒ": "0", "æ": "a", "ɛ": "E", "e": "e", "ɪ": "I",
    "ʊ": "U", "ʌ": "V", "ə": "@", "ɜ": "3", "ɔ": "O", "ɐ": "V",
    "i": "i", "u": "u", "o": "oU", "p": "p", "b": "b", "t": "t",
    "d": "d", "k": "k", "ɡ": "g", "g": "g", "f": "f", "v": "v",
    "θ": "T", "ð": "D", "s": "s", "z": "z", "ʃ": "S", "ʒ": "Z",
    "h": "h", "m": "m", "n": "n", "ŋ": "N", "l": "l", "r": "r",
    "ɹ": "r", "j": "j", "w": "w", "ˈ": "'", "ˌ": ",", ".": "",
    " ": " ", "ɚ": "@r", "ɝ": "3:r", "ɾ": "t",
}
_KEYS = sorted(_PHONEMES, key=len, reverse=True)


def espeak_phonemes(ipa):
    output = []
    while ipa:
        key = next((key for key in _KEYS if ipa.startswith(key)), None)
        if key is None:
            raise ValueError("音标含有暂不支持的符号")
        output.append(_PHONEMES[key])
        ipa = ipa[len(key):]
    return "".join(output)


def synthesize_ipa(ipa):
    engine = shutil.which("espeak-ng") or shutil.which("espeak")
    if not engine:
        raise RuntimeError("请安装 espeak-ng")
    phonemes = espeak_phonemes(ipa)
    if not phonemes.strip():
        raise ValueError("音标为空")
    with tempfile.TemporaryDirectory() as directory:
        output = Path(directory) / "speech.wav"
        subprocess.run([engine, "-v", "en-gb", "-s", "140", "-w", str(output), "--stdin"],
                       input="[[" + phonemes + "]]", text=True, check=True,
                       timeout=45, capture_output=True)
        with wave.open(str(output), "rb") as wav:
            if wav.getnframes() == 0:
                raise RuntimeError("语音引擎未生成音频")
        return output.read_bytes()


def synthesize(word):
    with tempfile.TemporaryDirectory() as directory:
        output = Path(directory) / "speech.wav"
        if shutil.which("say"):
            command = ["say", "--file-format=WAVE", "--data-format=LEI16@22050",
                       "-r", "145", "-o", str(output)]
            voices = subprocess.run(["say", "-v", "?"], capture_output=True, text=True, timeout=10).stdout
            if "Daniel " in voices:
                command += ["-v", "Daniel"]
            source = Path(directory) / "text.txt"
            source.write_text(word, encoding="utf-8")
            subprocess.run(command + ["-f", str(source)], check=True, timeout=45, capture_output=True)
        elif shutil.which("espeak") or shutil.which("espeak-ng"):
            engine = shutil.which("espeak-ng") or shutil.which("espeak")
            subprocess.run([engine, "-v", "en-gb", "-s", "140", "-w", str(output), "--stdin"],
                           input=word, text=True, check=True, timeout=45, capture_output=True)
        else:
            raise RuntimeError("服务器未安装语音引擎")
        # Some system speech services return an empty WAV when voices are unavailable.
        with wave.open(str(output), "rb") as wav:
            if wav.getnframes() == 0:
                raise RuntimeError("系统语音引擎未生成音频")
        return output.read_bytes()
