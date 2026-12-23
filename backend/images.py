"""Validate and store optional local hint images."""
import base64
import binascii
import secrets
from pathlib import Path

UPLOADS = Path(__file__).resolve().parent.parent / "frontend" / "uploads"
MAX_BYTES = 2 * 1024 * 1024


def save_image(data):
    if not isinstance(data, str) or "," not in data:
        raise ValueError("图片格式错误")
    header, encoded = data.split(",", 1)
    try:
        content = base64.b64decode(encoded, validate=True)
    except (ValueError, binascii.Error) as error:
        raise ValueError("图片格式错误") from error
    if len(content) > MAX_BYTES:
        raise ValueError("图片不能超过 2 MB")
    formats = {
        "data:image/png;base64": ("png", content.startswith(b"\x89PNG\r\n\x1a\n")),
        "data:image/jpeg;base64": ("jpg", content.startswith(b"\xff\xd8\xff")),
        "data:image/webp;base64": ("webp", content.startswith(b"RIFF") and content[8:12] == b"WEBP"),
        "data:image/gif;base64": ("gif", content.startswith((b"GIF87a", b"GIF89a"))),
    }
    if header not in formats or not formats[header][1]:
        raise ValueError("仅支持 PNG、JPEG、WebP 和 GIF 图片")
    extension = formats[header][0]
    UPLOADS.mkdir(exist_ok=True)
    name = secrets.token_hex(16) + "." + extension
    (UPLOADS / name).write_bytes(content)
    return "/uploads/" + name
