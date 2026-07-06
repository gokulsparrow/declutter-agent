import os
import shutil
from datetime import datetime, timedelta
import time
from db.models import Quarantine, AgentAction
from db.session import get_session
import uuid

QUARANTINE_DIR = ".declutter_trash"

def quarantine_file(path: str) -> dict:
    """Moves a file to quarantine for 30 days instead of deleting it."""
    try:
        if not os.path.exists(path):
            return {"status": "error", "message": "File not found"}
            
        os.makedirs(QUARANTINE_DIR, exist_ok=True)
        timestamp_dir = os.path.join(QUARANTINE_DIR, str(int(time.time())) + "_" + str(uuid.uuid4())[:8])
        os.makedirs(timestamp_dir, exist_ok=True)
        
        filename = os.path.basename(path)
        quarantine_path = os.path.join(timestamp_dir, filename)
        
        # Move the file
        shutil.move(path, quarantine_path)
        
        # Log to db
        db_generator = get_session()
        db = next(db_generator)
        now = datetime.utcnow()
        purge_at = now + timedelta(days=30)
        
        q_record = Quarantine(
            original_path=path,
            quarantine_path=quarantine_path,
            quarantined_at=now,
            purge_at=purge_at
        )
        db.add(q_record)
        db.commit()
        db.refresh(q_record)
        db_generator.close()
        
        return {"status": "success", "quarantine_path": quarantine_path, "quarantine_id": q_record.id}
    except Exception as e:
        return {"status": "error", "message": str(e)}

def move_file(src: str, dst: str, file_id: int) -> dict:
    """Moves a file for reorganization."""
    try:
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.move(src, dst)
        
        db_generator = get_session()
        db = next(db_generator)
        action = AgentAction(
            action_type="move",
            file_id=file_id,
            before_state=src,
            after_state=dst,
            timestamp=datetime.utcnow(),
            undoable=True
        )
        db.add(action)
        db.commit()
        db_generator.close()
        return {"status": "success", "dst": dst}
    except Exception as e:
        return {"status": "error", "message": str(e)}

def restore_file(quarantine_id: int) -> dict:
    """Restores a file from quarantine back to its original location."""
    db_generator = get_session()
    db = next(db_generator)
    
    q_record = db.get(Quarantine, quarantine_id)
    if not q_record:
        db_generator.close()
        return {"status": "error", "message": "Quarantine record not found"}
        
    try:
        dir_path = os.path.dirname(q_record.original_path)
        if dir_path:
            os.makedirs(dir_path, exist_ok=True)
        shutil.move(q_record.quarantine_path, q_record.original_path)
        db.delete(q_record)
        db.commit()
        return {"status": "success"}
    except Exception as e:
        return {"status": "error", "message": str(e)}
    finally:
        db_generator.close()
