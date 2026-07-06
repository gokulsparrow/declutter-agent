import sys
import os
import json
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))
from db.models import ActionPlan, FileInventory, AgentAction
from db.session import get_session
from agent.tools.action_tools import quarantine_file, move_file
from agent.tools.compress_tools import compress_image
from sqlmodel import select
from datetime import datetime

def run_executor(scan_id: int):
    """Executes an approved ActionPlan."""
    db_generator = get_session()
    db = next(db_generator)
    
    # Check if there is an approved plan for this scan
    plan = db.exec(
        select(ActionPlan).where(
            ActionPlan.scan_id == scan_id, 
            ActionPlan.status == "approved"
        )
    ).first()
    
    if not plan:
        db_generator.close()
        return {"status": "error", "message": "No approved plan found for this scan."}
    
    plan_data = json.loads(plan.plan_json)
    results = []
    
    # 1. Execute deletions -> quarantine
    for item in plan_data.get("delete_candidates", []):
        file_id = item["file_id"]
        f = db.get(FileInventory, file_id)
        if not f:
            continue
            
        try:
            res = quarantine_file(f.path)
            if res["status"] == "success":
                action = AgentAction(
                    action_type="quarantine",
                    file_id=file_id,
                    before_state=f.path,
                    after_state=res["quarantine_path"],
                    timestamp=datetime.utcnow(),
                    undoable=True
                )
                db.add(action)
                results.append({"file_id": file_id, "action": "quarantine", "status": "success"})
            else:
                results.append({"file_id": file_id, "action": "quarantine", "status": "error", "message": res.get("message")})
        except Exception as e:
            results.append({"file_id": file_id, "action": "quarantine", "status": "error", "message": str(e)})

    # 2. Execute compressions
    for item in plan_data.get("compress_candidates", []):
        file_id = item["file_id"]
        f = db.get(FileInventory, file_id)
        if not f:
            continue
            
        try:
            if f.mime_type and f.mime_type.startswith('image/'):
                res = compress_image(f.path)
            else:
                res = {"status": "error", "message": "Unsupported file type for compression"}
                
            if res["status"] == "success":
                action = AgentAction(
                    action_type="compress",
                    file_id=file_id,
                    before_state=str(res["original_size"]),
                    after_state=str(res["new_size"]),
                    timestamp=datetime.utcnow(),
                    undoable=False # Lossy compression isn't easily undoable
                )
                db.add(action)
                results.append({"file_id": file_id, "action": "compress", "status": "success"})
            else:
                results.append({"file_id": file_id, "action": "compress", "status": "error", "message": res.get("message")})
        except Exception as e:
             results.append({"file_id": file_id, "action": "compress", "status": "error", "message": str(e)})
             
    # Update plan status to executed
    plan.status = "executed"
    db.add(plan)
    db.commit()
    db_generator.close()
    
    return {"status": "success", "executed_actions": results}
