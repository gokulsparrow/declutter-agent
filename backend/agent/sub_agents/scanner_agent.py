import sys
import os
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))
from agent.tools.fs_tools import list_files, get_metadata
from db.models import FileInventory
from db.session import get_session

def run_scanner(scan_id: int, root_dir: str):
    """Scans root_dir and saves metadata to file_inventory."""
    files = list_files(root_dir)
    db_generator = get_session()
    db = next(db_generator)
    
    for path in files:
        meta = get_metadata(path)
        if not meta:
            continue
        item = FileInventory(
            scan_id=scan_id,
            path=meta["path"],
            size=meta["size_bytes"],
            mime_type=meta["mime_type"],
            created_at=meta["created_at"],
            modified_at=meta["modified_at"],
            accessed_at=meta["accessed_at"]
        )
        db.add(item)
    db.commit()
    db_generator.close()
    return {"status": "success", "files_scanned": len(files)}
