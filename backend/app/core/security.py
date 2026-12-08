"""Security utilities: upload validation, sanitization, rate limiting, and headers."""

from collections import defaultdict, deque
from pathlib import Path
import re
import time
import uuid
from typing import Dict, Set, Tuple

from fastapi import HTTPException, Request, UploadFile, status
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

from app.core.config import get_settings

ALLOWED_IMAGE_MIMES: Set[str] = {"image/jpeg", "image/png", "image/webp", "image/gif"}
ALLOWED_AUDIO_MIMES: Set[str] = {
    "audio/webm",
    "audio/wav",
    "audio/x-wav",
    "audio/mpeg",
    "audio/mp3",
    "audio/ogg",
    "audio/mp4",
    "audio/aac",
}
ALLOWED_DOC_MIMES: Set[str] = {"application/pdf", "text/plain"}

ALLOWED_EXTENSIONS: Dict[str, str] = {
    ".jpg": "image",
    ".jpeg": "image",
    ".png": "image",
    ".webp": "image",
    ".gif": "image",
    ".webm": "voice",
    ".wav": "voice",
    ".mp3": "voice",
    ".ogg": "voice",
    ".m4a": "voice",
    ".pdf": "document",
    ".txt": "document",
}

CONTROL_CHARS_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def sanitize_text(value: str | None, max_len: int = 8000) -> str:
    """Strip unsafe control characters and bound string length."""
    if not value:
        return ""
    cleaned = CONTROL_CHARS_RE.sub("", value).strip()
    return cleaned[:max_len]


def _check_magic_bytes(data: bytes, ext: str) -> bool:
    """Lightweight magic-byte verification for common uploaded formats."""
    if len(data) < 4:
        return ext == ".txt"
    if ext in (".jpg", ".jpeg"):
        return data[:3] == b"\xff\xd8\xff"
    if ext == ".png":
        return data[:8] == b"\x89PNG\r\n\x1a\n"
    if ext == ".gif":
        return data[:6] in (b"GIF87a", b"GIF89a")
    if ext == ".webp":
        return data[:4] == b"RIFF" and data[8:12] == b"WEBP"
    if ext == ".pdf":
        return data[:4] == b"%PDF"
    if ext == ".wav":
        return data[:4] == b"RIFF"
    if ext == ".ogg":
        return data[:4] == b"OggS"
    # mp3 / webm / m4a / txt may vary in container headers; allow after mime+ext check
    return True


async def validate_and_read_upload(
    upload: UploadFile, expected_kind: str | None = None
) -> Tuple[bytes, str, str, str]:
    """Validate uploaded file extension, MIME type, magic bytes, and size limit.

    Returns (raw_bytes, safe_filename, content_type, inferred_kind).
    """
    settings = get_settings()
    orig_name = Path(upload.filename or "upload.bin").name
    ext = Path(orig_name).suffix.lower()

    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported file extension '{ext}'. Allowed: {', '.join(sorted(ALLOWED_EXTENSIONS))}",
        )

    inferred_kind = ALLOWED_EXTENSIONS[ext]
    if expected_kind and inferred_kind != expected_kind:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"File '{orig_name}' does not match expected input type '{expected_kind}'.",
        )

    content_type = (upload.content_type or "application/octet-stream").split(";")[0].strip().lower()
    allowed_mimes = ALLOWED_IMAGE_MIMES | ALLOWED_AUDIO_MIMES | ALLOWED_DOC_MIMES
    if content_type != "application/octet-stream" and content_type not in allowed_mimes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported MIME type '{content_type}' for '{orig_name}'.",
        )

    raw = await upload.read()
    if not raw:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Uploaded file '{orig_name}' is empty.",
        )

    if len(raw) > settings.max_upload_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File '{orig_name}' exceeds maximum size of {settings.max_upload_mb} MB.",
        )

    if not _check_magic_bytes(raw, ext):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"File '{orig_name}' failed binary signature validation.",
        )

    safe_filename = f"{uuid.uuid4().hex}{ext}"
    return raw, safe_filename, content_type, inferred_kind


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """Attach standard HTTP security headers to all API responses."""

    async def dispatch(self, request: Request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "geolocation=(self), microphone=(self)"
        response.headers["Cache-Control"] = "no-store"
        return response


class InMemoryRateLimitMiddleware(BaseHTTPMiddleware):
    """Simple sliding-window per-IP rate limiter to protect AI/file endpoints."""

    def __init__(self, app, requests_per_minute: int = 120):
        super().__init__(app)
        self.limit = requests_per_minute
        self._hits: Dict[str, deque] = defaultdict(deque)

    async def dispatch(self, request: Request, call_next):
        if request.url.path in ("/api/health", "/docs", "/openapi.json"):
            return await call_next(request)
        client_ip = request.client.host if request.client else "unknown"
        now = time.monotonic()
        bucket = self._hits[client_ip]
        while bucket and now - bucket[0] > 60.0:
            bucket.popleft()
        if len(bucket) >= self.limit:
            return JSONResponse(
                status_code=429,
                content={"detail": "Rate limit exceeded. Please wait briefly before retrying."},
            )
        bucket.append(now)
        return await call_next(request)
