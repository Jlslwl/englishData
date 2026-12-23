"""Optional Azure Speech REST synthesis with a local WAV cache."""
import hashlib
import os
import re
import tempfile
import urllib.error
import urllib.request
from pathlib import Path
from xml.sax.saxutils import escape, quoteattr


def synthesize_azure(word, ipa):
    key = os.environ.get("AZURE_SPEECH_KEY", "")
    region = os.environ.get("AZURE_SPEECH_REGION", "")
    voice = os.environ.get("AZURE_SPEECH_VOICE", "en-GB-SoniaNeural")
    lang = os.environ.get("AZURE_SPEECH_LANG", "en-GB")
    if not key or not re.fullmatch(r"[a-z0-9-]+", region):
        raise RuntimeError("请配置 Azure Speech 密钥和区域")
    ssml = (
        '<speak version="1.0" xmlns="http://www.w3.org/2001/10/synthesis" '
        f'xml:lang={quoteattr(lang)}><voice name={quoteattr(voice)}>'
        f'<phoneme alphabet="ipa" ph={quoteattr(ipa)}>{escape(word)}</phoneme>'
        '</voice></speak>'
    )
    output_format = "riff-24khz-16bit-mono-pcm"
    digest = hashlib.sha256((region + "\n" + output_format + "\n" + ssml).encode()).hexdigest()
    cache = Path(__file__).resolve().parent / "data" / "audio_cache"
    target = cache / (digest + ".wav")
    if target.exists():
        return target.read_bytes()
    request = urllib.request.Request(
        f"https://{region}.tts.speech.microsoft.com/cognitiveservices/v1",
        data=ssml.encode("utf-8"),
        headers={"Ocp-Apim-Subscription-Key": key, "Content-Type": "application/ssml+xml",
                 "X-Microsoft-OutputFormat": output_format, "User-Agent": "EnglishData"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            audio = response.read()
    except urllib.error.HTTPError as error:
        raise RuntimeError(f"Azure Speech 返回 HTTP {error.code}") from None
    except urllib.error.URLError:
        raise RuntimeError("无法连接 Azure Speech") from None
    if not audio.startswith(b"RIFF") or audio[8:12] != b"WAVE":
        raise RuntimeError("Azure Speech 未返回 WAV 音频")
    cache.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=cache, delete=False) as temp:
        temp.write(audio)
        name = temp.name
    try:
        os.replace(name, target)
    finally:
        Path(name).unlink(missing_ok=True)
    return audio
