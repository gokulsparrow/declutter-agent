import hashlib
from PIL import Image
import imagehash
import mimetypes

def hash_exact(path: str) -> str:
    """Calculates the exact SHA-256 hash of a file, streamed for large files."""
    sha256_hash = hashlib.sha256()
    try:
        with open(path, "rb") as f:
            for byte_block in iter(lambda: f.read(4096), b""):
                sha256_hash.update(byte_block)
        return sha256_hash.hexdigest()
    except Exception as e:
        print(f"Warning: Could not hash {path} - {e}")
        return ""

def hash_perceptual(path: str) -> str:
    """Calculates the perceptual hash (phash) for image files. Returns empty string for non-images."""
    mime_type, _ = mimetypes.guess_type(path)
    if mime_type and mime_type.startswith('image/'):
        try:
            img = Image.open(path)
            return str(imagehash.phash(img))
        except Exception:
            pass
    return ""
