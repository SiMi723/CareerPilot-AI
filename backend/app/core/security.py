"""Security, input sanitization, and URL validation helpers."""

from __future__ import annotations

import re
from typing import Iterable
from urllib.parse import urlparse


CONTROL_CHAR_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
WHITESPACE_RE = re.compile(r"\s+")

ALLOWED_RESUME_EXTENSIONS = {".pdf", ".docx"}
ALLOWED_RESUME_MIME_TYPES = {
    "application/pdf",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "application/octet-stream",  # Some browsers send generic octet-stream for docx
}


def sanitize_text(text: str | None, max_length: int = 50000) -> str:
    """Strip control characters and normalize whitespace on untrusted input."""
    if not text:
        return ""
    cleaned = CONTROL_CHAR_RE.sub(" ", text)
    cleaned = cleaned.replace("\r\n", "\n").replace("\r", "\n")
    # Preserve newlines for readability while collapsing runs of spaces/tabs
    lines = [re.sub(r"[ \t]+", " ", line).strip() for line in cleaned.split("\n")]
    normalized = "\n".join(line for line in lines if line)
    if len(normalized) > max_length:
        normalized = normalized[:max_length]
    return normalized


def sanitize_single_line(text: str | None, max_length: int = 500) -> str:
    """Collapse all whitespace to single spaces for short fields."""
    if not text:
        return ""
    cleaned = CONTROL_CHAR_RE.sub(" ", text)
    cleaned = WHITESPACE_RE.sub(" ", cleaned).strip()
    return cleaned[:max_length]


def sanitize_string_list(items: Iterable[str] | None, max_items: int = 100) -> list[str]:
    """Deduplicate and sanitize a list of strings while preserving order."""
    if not items:
        return []
    seen: set[str] = set()
    result: list[str] = []
    for raw in items:
        cleaned = sanitize_single_line(str(raw), max_length=120)
        if not cleaned:
            continue
        key = cleaned.lower()
        if key not in seen:
            seen.add(key)
            result.append(cleaned)
        if len(result) >= max_items:
            break
    return result


def validate_external_url(url: str | None) -> str | None:
    """Allow only http/https external URLs to prevent javascript:/data: injection."""
    if not url:
        return None
    candidate = url.strip()
    parsed = urlparse(candidate)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        return None
    return candidate
