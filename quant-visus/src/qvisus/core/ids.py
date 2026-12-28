from __future__ import annotations

import re
from uuid import uuid4


_NON_ID_CHARS = re.compile(r"[^a-z0-9]+")


def slugify(value: str) -> str:
    text = value.strip().lower()
    text = _NON_ID_CHARS.sub("-", text)
    text = text.strip("-")
    return text or "item"


def new_id(prefix: str) -> str:
    return f"{slugify(prefix)}-{uuid4().hex[:12]}"

