"""Pictures of own overlay layouts: what is accepted (pure).

A picture is known by the SHA-256 of its bytes, so the same file is stored
once, an address never changes its content (browsers may cache it for good)
and an import can check what it brings. No SVG: it may carry scripts.
"""

from __future__ import annotations

import hashlib
import re
from typing import Any

from nestris_ltm.core import screens

ID_RE = re.compile(r"[0-9a-f]{64}")
MAX_IMAGE_BYTES = 10 * 1024 * 1024
MAX_IMAGES = 200
MAX_NAME = 128
MEDIA_TYPES = {
    "png": "image/png",
    "jpg": "image/jpeg",
    "webp": "image/webp",
    "gif": "image/gif",
}


def image_type(data: bytes) -> str | None:
    """``png``/``jpg``/``webp``/``gif`` by the content, else None."""
    if data.startswith((b"GIF87a", b"GIF89a")):
        return "gif"
    return screens.image_type(data)


def image_id(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def clean_name(name: str) -> str:
    """The file name without a path or control characters."""
    base = re.split(r"[\\/]", name)[-1]
    printable = "".join(c for c in base if c.isprintable()).strip()
    return printable[:MAX_NAME] or "image"


def used_images(definition: Any) -> set[str]:
    """Ids of the pictures a (stored) layout definition shows."""
    elements = definition.get("elements") if isinstance(definition, dict) else None
    out: set[str] = set()
    for e in elements if isinstance(elements, list) else []:
        if not isinstance(e, dict) or e.get("type") != "image":
            continue
        image = (e.get("props") or {}).get("image")
        if isinstance(image, str):
            out.add(image)
    return out
