"""Unit tests for upload validation and Rekognition image preparation."""

import asyncio
from io import BytesIO

import pytest
from PIL import Image

from app.core.image_prep import REKOGNITION_MAX_BYTES, prepare_for_rekognition
from app.core.validation import (
    UploadValidationError,
    read_limited_bytes,
    sanitize_filename,
    validate_image_bytes,
)


def _make_image_bytes(fmt: str, size: tuple[int, int] = (64, 64), color: str = "navy") -> bytes:
    buf = BytesIO()
    img = Image.new("RGB", size, color=color)
    img.save(buf, format=fmt)
    return buf.getvalue()


class _FakeUploadFile:
    def __init__(
        self, payload: bytes, filename: str = "photo.jpg", content_type: str = "image/jpeg"
    ):
        self._buf = BytesIO(payload)
        self.filename = filename
        self.content_type = content_type

    async def read(self, size: int = -1) -> bytes:
        return self._buf.read(size)


@pytest.mark.parametrize(
    ("fmt", "filename", "mime", "expected_ext"),
    [
        ("JPEG", "photo.jpg", "image/jpeg", "jpg"),
        ("JPEG", "photo.jpeg", "image/jpeg", "jpg"),
        ("PNG", "diagram.png", "image/png", "png"),
        ("WEBP", "banner.webp", "image/webp", "webp"),
    ],
)
def test_validate_valid_images(fmt: str, filename: str, mime: str, expected_ext: str) -> None:
    data = _make_image_bytes(fmt)
    validated = validate_image_bytes(filename, mime, data, max_bytes=10 * 1024 * 1024)
    assert validated.ext == expected_ext
    assert validated.content_type == mime
    assert validated.size_bytes == len(data)


def test_validate_rejects_fake_extension() -> None:
    png_bytes = _make_image_bytes("PNG")
    with pytest.raises(UploadValidationError, match="magic signature"):
        validate_image_bytes("spoofed.jpg", "image/jpeg", png_bytes, max_bytes=1024 * 1024)


def test_validate_rejects_text_masquerading_as_image() -> None:
    with pytest.raises(UploadValidationError):
        validate_image_bytes("evil.png", "image/png", b"not actually a png", max_bytes=1024 * 1024)


def test_validate_rejects_corrupt_jpeg() -> None:
    bad_jpeg = b"\xff\xd8\xff\xe0" + b"corrupted-garbage-bytes" * 4
    with pytest.raises(UploadValidationError, match="Invalid or corrupted"):
        validate_image_bytes("broken.jpg", "image/jpeg", bad_jpeg, max_bytes=1024 * 1024)


def test_validate_rejects_mime_mismatch() -> None:
    jpg_bytes = _make_image_bytes("JPEG")
    with pytest.raises(UploadValidationError, match="MIME type"):
        validate_image_bytes("photo.jpg", "image/png", jpg_bytes, max_bytes=1024 * 1024)


def test_validate_rejects_oversize_bytes() -> None:
    jpg_bytes = _make_image_bytes("JPEG")
    with pytest.raises(UploadValidationError, match="maximum allowed size"):
        validate_image_bytes("big.jpg", "image/jpeg", jpg_bytes, max_bytes=10)


def test_read_limited_bytes_enforces_cap() -> None:
    upload = _FakeUploadFile(b"x" * 2048)
    with pytest.raises(UploadValidationError):
        asyncio.run(read_limited_bytes(upload, max_bytes=1024))


def test_sanitize_filename_strips_traversal() -> None:
    assert sanitize_filename("../../etc/passwd.jpg") == "passwd.jpg"
    assert sanitize_filename(r"C:\fakepath\my photo (1).png") == "my_photo_1_.png"
    assert sanitize_filename("...") == "upload.jpg"


def test_prepare_for_rekognition_converts_webp_to_jpeg() -> None:
    webp_bytes = _make_image_bytes("WEBP", size=(120, 80))
    rek_bytes, w, h = prepare_for_rekognition(webp_bytes, "image/webp")
    assert (w, h) == (120, 80)
    with Image.open(BytesIO(rek_bytes)) as converted:
        assert converted.format == "JPEG"


def test_prepare_for_rekognition_downscales_over_5mb() -> None:
    # Uncompressed noisy PNG easily exceeds 5 MB when large enough
    import os

    raw = os.urandom(2400 * 2400 * 3)
    img = Image.frombytes("RGB", (2400, 2400), raw)
    buf = BytesIO()
    img.save(buf, format="PNG")
    big_png = buf.getvalue()
    assert len(big_png) > REKOGNITION_MAX_BYTES

    rek_bytes, w, h = prepare_for_rekognition(big_png, "image/png")
    assert (w, h) == (2400, 2400)
    assert len(rek_bytes) <= REKOGNITION_MAX_BYTES
