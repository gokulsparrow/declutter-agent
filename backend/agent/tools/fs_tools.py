import os
import mimetypes

def list_files(root_dir: str) -> list[str]:
    """Lists all files in a directory recursively, returning absolute paths."""
    files = []
    for root, _, filenames in os.walk(root_dir):
        for filename in filenames:
            files.append(os.path.abspath(os.path.join(root, filename)))
    return files

def get_metadata(path: str) -> dict:
    """Returns size, mime type, and created/modified/accessed timestamps for a file."""
    try:
        stat = os.stat(path)
        mime_type, _ = mimetypes.guess_type(path)
        return {
            "path": path,
            "size_bytes": stat.st_size,
            "mime_type": mime_type or "application/octet-stream",
            "created_at": stat.st_ctime,
            "modified_at": stat.st_mtime,
            "accessed_at": stat.st_atime
        }
    except Exception as e:
        print(f"Skipping file {path} due to error: {e}")
        return None
