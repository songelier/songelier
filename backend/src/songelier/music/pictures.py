"""Pictures: how big they are, and making them smaller."""

import io
import threading
from contextlib import suppress

from PIL import Image, ImageOps

# A page of Albums asks for many covers at once, and a large one takes tens of
# megabytes of memory while it is shrunk.
_shrinking = threading.Semaphore(4)
# Pictures come from outside, so Pillow tries no other formats than the app takes.
_FORMATS = ("JPEG", "PNG")
# What Pillow raises for a picture that it can't read, or that is far too large.
_UNREADABLE = (OSError, SyntaxError, ValueError, Image.DecompressionBombError)


def size_of(data: bytes) -> tuple[int, int] | None:
    """Width and height of a JPEG or PNG image; None if Pillow can't read it."""
    try:
        with Image.open(io.BytesIO(data), formats=_FORMATS) as image:
            return image.size
    except _UNREADABLE:
        return None


def fitted(data: bytes, media_type: str, size: int) -> tuple[bytes, str]:
    """The picture fitted within size x size, never made larger. It becomes a
    JPEG, many times smaller than a PNG of a photo, unless parts of it are
    see-through. A picture Pillow can't read is left as it is."""
    try:
        with _shrinking, Image.open(io.BytesIO(data), formats=_FORMATS) as image:
            if max(image.size) <= size:
                return data, media_type
            png = image.has_transparency_data
            # The colours stay right only with the profile they were made for.
            profile = image.info.get("icc_profile") if image.mode != "CMYK" else None
            if image.mode == "P":  # few colours shrink badly
                image = image.convert("RGBA" if png else "RGB")
            image.thumbnail((size, size))
            # Phones keep photos sideways, with a note of how to turn them. A
            # garbled note fails in many ways, and isn't worth the picture.
            with suppress(Exception):
                ImageOps.exif_transpose(image, in_place=True)
            if not png and image.mode not in ("RGB", "L"):
                image = image.convert("RGB")
            out = io.BytesIO()
            kind = "PNG" if png else "JPEG"
            image.save(out, kind, quality=85, icc_profile=profile)
    except _UNREADABLE:
        return data, media_type
    return out.getvalue(), "image/png" if png else "image/jpeg"
