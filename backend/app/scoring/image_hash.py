"""EXIF-safe perceptual image hashing (pHash) for detecting recycled damage photos."""

import base64
from io import BytesIO

import imagehash
from PIL import Image, ImageOps


def normalize_image_for_hash(image_bytes: bytes) -> Image.Image:
    """Apply EXIF orientation and composite RGBA/transparency onto white background."""
    with Image.open(BytesIO(image_bytes)) as img:
        transposed = ImageOps.exif_transpose(img)
        if transposed.mode in ("RGBA", "LA") or (
            transposed.mode == "P" and "transparency" in transposed.info
        ):
            rgba = transposed.convert("RGBA")
            white_bg = Image.new("RGBA", rgba.size, (255, 255, 255, 255))
            composited = Image.alpha_composite(white_bg, rgba)
            return composited.convert("RGB")
        return transposed.convert("RGB")


def compute_phash_from_bytes(image_bytes: bytes) -> str:
    """Compute 64-bit ImageHash pHash hex string from raw image bytes."""
    rgb = normalize_image_for_hash(image_bytes)
    return str(imagehash.phash(rgb))


def compute_phash_from_base64(data_url_or_b64: str) -> str:
    """Decode base64 (or data URL) image and return its pHash hex string."""
    raw_b64 = data_url_or_b64.split(",", 1)[-1].strip()
    image_bytes = base64.b64decode(raw_b64)
    return compute_phash_from_bytes(image_bytes)


def phash_hamming_distance(hash_a: str, hash_b: str) -> int:
    """Return Hamming distance between two ImageHash hex strings."""
    return int(imagehash.hex_to_hash(hash_a.strip()) - imagehash.hex_to_hash(hash_b.strip()))
