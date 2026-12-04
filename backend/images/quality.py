"""Decode JPEG/PNG safely and assess pixel quality before vision inference."""

import io
from dataclasses import dataclass

import numpy as np
from PIL import Image, ImageOps, UnidentifiedImageError

from backend.images.errors import ImageError
from backend.images.models import Quality


@dataclass(frozen=True)
class ValidatedImage:
    jpeg: bytes
    quality: Quality


def validate_image(raw: bytes, *, max_bytes: int, max_pixels: int, min_side: int) -> ValidatedImage:
    if not raw:
        raise ImageError(422, "empty_image", "Choose a JPEG or PNG image.")
    if len(raw) > max_bytes:
        raise ImageError(413, "image_too_large", "The image exceeds the upload limit.")
    if not raw.startswith((b"\xff\xd8\xff", b"\x89PNG\r\n\x1a\n")):
        raise ImageError(415, "unsupported_image", "Choose a JPEG or PNG image.")
    try:
        with Image.open(io.BytesIO(raw), formats=("JPEG", "PNG")) as source:
            width, height = source.size
            if width * height > max_pixels:
                raise ImageError(413, "image_dimensions", "The image has too many pixels.")
            if getattr(source, "n_frames", 1) != 1:
                raise ImageError(415, "animated_image", "Choose a single still image.")
            source.verify()
        with Image.open(io.BytesIO(raw), formats=("JPEG", "PNG")) as source:
            image = ImageOps.exif_transpose(source).convert("RGB")
    except Image.DecompressionBombError:
        raise ImageError(413, "image_dimensions", "The image has too many pixels.") from None
    except (UnidentifiedImageError, OSError, ValueError, SyntaxError):
        raise ImageError(422, "corrupted_image", "The image could not be decoded. Try a new photo.") from None

    width, height = image.size
    sample = image.copy()
    sample.thumbnail((384, 384), Image.Resampling.LANCZOS)
    rgb = np.asarray(sample, dtype=np.float32)
    gray = np.asarray(sample.convert("L"), dtype=np.float32)
    issues = []
    if min(width, height) < min_side:
        issues.append("low_resolution")
    if gray.mean() < 52 or (gray < 30).mean() > 0.75:
        issues.append("too_dark")
    if gray.mean() > 230 or (gray > 245).mean() > 0.75:
        issues.append("overexposed")
    if min(gray.shape) >= 3:
        laplacian = (gray[:-2, 1:-1] + gray[2:, 1:-1] + gray[1:-1, :-2]
                     + gray[1:-1, 2:] - 4 * gray[1:-1, 1:-1])
        if laplacian.var() < 12 and not any(issue in issues for issue in ("too_dark", "overexposed")):
            issues.append("blurry")
    center = rgb[gray.shape[0] // 4: max(1, 3 * gray.shape[0] // 4),
                 gray.shape[1] // 4: max(1, 3 * gray.shape[1] // 4)]
    if center.size and (np.ptp(center, axis=2) > 18).mean() < 0.065:
        issues.append("plant_not_visible")
    quality = Quality(width=width, height=height, issues=issues, status="retake" if issues else "pass")

    # Encode a fresh pixel-only image to drop EXIF, filenames and embedded metadata.
    image.thumbnail((1600, 1600), Image.Resampling.LANCZOS)
    clean = Image.frombytes("RGB", image.size, image.tobytes())
    output = io.BytesIO()
    clean.save(output, format="JPEG", quality=88)
    return ValidatedImage(output.getvalue(), quality)
