"""Prepare uploaded images for Amazon Rekognition (JPEG/PNG only, <= 5 MB)."""

from io import BytesIO

from PIL import Image

REKOGNITION_MAX_BYTES = 5 * 1024 * 1024


def prepare_for_rekognition(image_bytes: bytes, content_type: str) -> tuple[bytes, int, int]:
    """
    Ensure bytes passed to Rekognition are JPEG or PNG and <= 5 MB.
    - WEBP is converted to JPEG (Rekognition does not support WEBP).
    - Files > 5 MB are recompressed/downscaled for the API call only;
      the original file is always what gets stored in S3.
    Returns (rekognition_bytes, original_width, original_height).
    """
    with Image.open(BytesIO(image_bytes)) as img:
        orig_width, orig_height = img.size
        fmt = (img.format or "").upper()

        needs_conversion = (
            fmt == "WEBP" or content_type == "image/webp" or fmt not in {"JPEG", "PNG"}
        )
        if not needs_conversion and len(image_bytes) <= REKOGNITION_MAX_BYTES:
            return image_bytes, orig_width, orig_height

        # Convert alpha/palette images cleanly to RGB before JPEG encoding
        rgb_img = img.convert("RGB") if img.mode not in ("RGB", "L") else img.copy()

    quality = 90
    scale = 1.0
    working = rgb_img

    while True:
        buf = BytesIO()
        working.save(buf, format="JPEG", quality=quality, optimize=True)
        candidate = buf.getvalue()
        if len(candidate) <= REKOGNITION_MAX_BYTES:
            return candidate, orig_width, orig_height

        if quality > 55:
            quality -= 15
        else:
            scale *= 0.75
            new_w = max(1, int(rgb_img.width * scale))
            new_h = max(1, int(rgb_img.height * scale))
            if new_w < 64 or new_h < 64:
                return candidate, orig_width, orig_height
            working = rgb_img.resize((new_w, new_h), Image.Resampling.LANCZOS)
            quality = 80
