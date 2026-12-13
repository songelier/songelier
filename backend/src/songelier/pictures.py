"""Making pictures smaller."""

import io
import threading

from PIL import Image

# A page of Albums asks for many covers at once, and a large one takes tens of
# megabytes of memory while it is shrunk.
_shrinking = threading.Semaphore(4)


def fitted(data: bytes, media_type: str, size: int) -> tuple[bytes, str]:
    """The picture fitted within size x size, never made larger. It becomes a
    JPEG, many times smaller than a PNG of a photo, unless parts of it are
    see-through. A picture Pillow can't read is left as it is."""
    try:
        with _shrinking, Image.open(io.BytesIO(data)) as image:
            if max(image.size) <= size:
                return data, media_type
            png = image.has_transparency_data
            # The colours stay right only with the profile they were made for.
            profile = image.info.get("icc_profile") if image.mode != "CMYK" else None
            if image.mode == "P":  # few colours shrink badly
                image = image.convert("RGBA" if png else "RGB")
            image.thumbnail((size, size))
            if not png and image.mode not in ("RGB", "L"):
                image = image.convert("RGB")
            out = io.BytesIO()
            kind = "PNG" if png else "JPEG"
            image.save(out, kind, quality=85, icc_profile=profile)
    except OSError, SyntaxError, ValueError, Image.DecompressionBombError:
        return data, media_type
    return out.getvalue(), "image/png" if png else "image/jpeg"
