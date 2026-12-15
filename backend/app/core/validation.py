"""Server-side upload security validation (size, extension, MIME, magic bytes, Pillow)."""

import posixpath
import re
from dataclasses import dataclass
from io import BytesIO
from typing import Protocol

from PIL import Image, UnidentifiedImageError

ALLOWED_FORMATS: dict[str, dict[str, object]] = {
    "jpg": {"mime": "image/jpeg", "pil_formats": {"JPEG"}},
    "jpeg": {"mime": "image/jpeg", "pil_formats": {"JPEG"}},
    "png": {"mime": "image/png", "pil_formats": {"PNG"}},
    "webp": {"mime": "image/webp", "pil_formats": {"WEBP"}},
}

MIME_TO_EXT: dict[str, str] = {
    "image/jpeg": "jpg",
    "image/jpg": "jpg",
    "image/png": "png",
    "image/webp": "webp",
}

SAFE_FILENAME_RE = re.compile(r"[^A-Za-z0-9._-]+")


class UploadValidationError(ValueError):
    """Raised when an uploaded file fails security or format checks."""


class AsyncReadableUpload(Protocol):
    filename: str | None
    content_type: str | None

    async def read(self, size: int = -1) -> bytes: ...


@dataclass(frozen=True)
class ValidatedUpload:
    sanitized_filename: str
    ext: str
    content_type: str
    data: bytes
    size_bytes: int


def sanitize_filename(raw_name: str | None, fallback_ext: str = "jpg") -> str:
    """Strip directory traversal and unsafe characters from user-supplied filenames."""
    base = posixpath.basename((raw_name or "").replace("\\", "/")).strip()
    if not base:
        return f"upload.{fallback_ext}"
    cleaned = SAFE_FILENAME_RE.sub("_", base).strip("._")
    if not cleaned:
        return f"upload.{fallback_ext}"
    if len(cleaned) > 120:
        stem, dot, ext = cleaned.rpartition(".")
        if dot and len(ext) <= 5:
            cleaned = f"{stem[:110]}.{ext}"
        else:
            cleaned = cleaned[:120]
    return cleaned


def detect_magic_format(data: bytes) -> str | None:
    """Inspect leading magic bytes without trusting filename or Content-Type."""
    if len(data) < 12:
        return None
    if data.startswith(b"\xff\xd8\xff"):
        return "JPEG"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "PNG"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "WEBP"
    return None


async def read_limited_bytes(file: AsyncReadableUpload, max_bytes: int) -> bytes:
    """Read at most max_bytes + 1 so oversized payloads reject without full buffering."""
    chunks: list[bytes] = []
    total = 0
    limit = max_bytes + 1
    while total < limit:
        chunk = await file.read(min(65536, limit - total))
        if not chunk:
            break
        chunks.append(chunk)
        total += len(chunk)
        if total > max_bytes:
            raise UploadValidationError(
                f"File exceeds maximum allowed size of {max_bytes // (1024 * 1024)} MB."
            )
    data = b"".join(chunks)
    if not data:
        raise UploadValidationError("Uploaded file is empty.")
    return data


def validate_image_bytes(
    raw_filename: str | None,
    raw_content_type: str | None,
    data: bytes,
    max_bytes: int,
) -> ValidatedUpload:
    """Validate size, extension, MIME type, magic bytes, and Pillow decode integrity."""
    if not data:
        raise UploadValidationError("Uploaded file is empty.")
    if len(data) > max_bytes:
        raise UploadValidationError(
            f"File exceeds maximum allowed size of {max_bytes // (1024 * 1024)} MB."
        )

    sanitized = sanitize_filename(raw_filename)
    _, dot, ext_raw = sanitized.rpartition(".")
    ext = ext_raw.lower() if dot else ""
    if ext not in ALLOWED_FORMATS:
        raise UploadValidationError("Unsupported file extension. Allowed: JPG, PNG, WEBP.")

    claimed_mime = (raw_content_type or "").split(";")[0].strip().lower()
    expected_mime = str(ALLOWED_FORMATS[ext]["mime"])
    if claimed_mime not in {expected_mime, "image/jpg"} or (
        claimed_mime == "image/jpg" and ext not in {"jpg", "jpeg"}
    ):
        raise UploadValidationError(
            f"MIME type '{claimed_mime or 'unknown'}' does not match '.{ext}'."
        )

    magic_fmt = detect_magic_format(data)
    allowed_pil = ALLOWED_FORMATS[ext]["pil_formats"]
    if magic_fmt not in allowed_pil:  # type: ignore[operator]
        raise UploadValidationError(
            f"File contents do not match '.{ext}' magic signature (possible spoofed extension)."
        )

    try:
        with Image.open(BytesIO(data)) as img:
            if img.format not in allowed_pil:  # type: ignore[operator]
                raise UploadValidationError("Image header does not match file extension.")
            img.verify()
    except (UnidentifiedImageError, OSError, SyntaxError, ValueError) as exc:
        raise UploadValidationError(f"Invalid or corrupted image file: {exc}") from exc

    canonical_ext = "jpg" if ext == "jpeg" else ext
    return ValidatedUpload(
        sanitized_filename=sanitized,
        ext=canonical_ext,
        content_type=expected_mime,
        data=data,
        size_bytes=len(data),
    )
