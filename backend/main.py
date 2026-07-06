from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware
import uvicorn
from pydantic import BaseModel
import sys
import os
import json
sys.path.append(os.path.abspath(os.path.dirname(__file__)))
from db.session import create_db_and_tables, get_session
from db.models import Scan, ActionPlan, Quarantine, UserPreference, FileInventory, AgentAction
from agent.sub_agents.scanner_agent import run_scanner
from agent.sub_agents.duplicate_agent import run_duplicate_detector
from agent.sub_agents.classifier_agent import run_classifier
from agent.sub_agents.planner_agent import run_planner
from agent.sub_agents.executor_agent import run_executor
from agent.sub_agents.reporter_agent import run_reporter
from agent.sub_agents.preference_agent import learn_preferences
from agent.tools.action_tools import restore_file
from datetime import datetime
from sqlmodel import select
from typing import List

app = FastAPI()

scan_statuses = {}

def run_full_pipeline(scan_id: int, folder_path: str):
    try:
        scan_statuses[scan_id] = "Scanning files..."
        run_scanner(scan_id, folder_path)
        
        scan_statuses[scan_id] = "Detecting duplicates..."
        run_duplicate_detector(scan_id)
        
        def update_progress(msg: str):
            scan_statuses[scan_id] = msg
            
        scan_statuses[scan_id] = "Classifying files with AI..."
        run_classifier(scan_id, progress_callback=update_progress)
        
        scan_statuses[scan_id] = "Generating action plan..."
        run_planner(scan_id)
        
        scan_statuses[scan_id] = "complete"
    except Exception as e:
        print(f"Pipeline failed: {e}")
        scan_statuses[scan_id] = "error"

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], # For electron fetching from 127.0.0.1
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.on_event("startup")
def on_startup():
    create_db_and_tables()

class ScanRequest(BaseModel):
    folder_path: str

class ApplyRequest(BaseModel):
    approved_file_ids: List[int] = []
    rejected_file_ids: List[int] = []

@app.post("/scan")
def start_scan(req: ScanRequest, background_tasks: BackgroundTasks):
    if not os.path.isdir(req.folder_path):
        raise HTTPException(status_code=400, detail="Invalid folder path")
        
    db = next(get_session())
    scan = Scan(path=req.folder_path, started_at=datetime.utcnow())
    db.add(scan)
    db.commit()
    db.refresh(scan)
    scan_id = scan.id
    db.close()
    
    scan_statuses[scan_id] = "Initializing..."
    background_tasks.add_task(run_full_pipeline, scan_id, req.folder_path)
    
    return {"status": "scanning", "scan_id": scan_id}

@app.get("/scan/{scan_id}/status")
def get_scan_status(scan_id: int):
    return {"status": scan_statuses.get(scan_id, "unknown")}

@app.get("/plan/{scan_id}")
def get_plan(scan_id: int):
    db = next(get_session())
    plan = db.exec(select(ActionPlan).where(ActionPlan.scan_id == scan_id)).first()
    if not plan:
        db.close()
        raise HTTPException(status_code=404, detail="Plan not found")
        
    files = db.exec(select(FileInventory).where(FileInventory.scan_id == scan_id)).all()
    file_map = {f.id: {"path": f.path, "size": f.size, "mime_type": f.mime_type, "filename": os.path.basename(f.path)} for f in files}
    
    plan_data = json.loads(plan.plan_json)
    
    for c in plan_data.get("delete_candidates", []):
        meta = file_map.get(c["file_id"], {})
        c.update(meta)
        
    for c in plan_data.get("compress_candidates", []):
        meta = file_map.get(c["file_id"], {})
        c.update(meta)
        
    db.close()
    return {"plan": plan_data, "savings": plan.total_est_savings_bytes}

@app.get("/thumbnail/{file_id}")
def get_thumbnail(file_id: int):
    db = next(get_session())
    f = db.get(FileInventory, file_id)
    db.close()
    if not f or not os.path.exists(f.path):
        raise HTTPException(status_code=404, detail="File not found")
    return FileResponse(f.path)

@app.post("/apply/{scan_id}")
def apply_plan(scan_id: int, req: ApplyRequest):
    db = next(get_session())
    plan = db.exec(select(ActionPlan).where(ActionPlan.scan_id == scan_id)).first()
    if not plan:
        db.close()
        raise HTTPException(status_code=404, detail="Plan not found")
        
    # Filter out rejected items from the plan JSON
    plan_data = json.loads(plan.plan_json)
    
    plan_data["delete_candidates"] = [
        c for c in plan_data.get("delete_candidates", []) 
        if c["file_id"] in req.approved_file_ids
    ]
    
    plan_data["compress_candidates"] = [
        c for c in plan_data.get("compress_candidates", []) 
        if c["file_id"] in req.approved_file_ids
    ]
    
    # Recalculate total savings based only on approved items
    new_total_savings = 0
    for c in plan_data["delete_candidates"]:
        new_total_savings += c.get("estimated_savings_bytes", 0)
    for c in plan_data["compress_candidates"]:
        new_total_savings += c.get("estimated_savings_bytes", 0)
        
    plan_data["total_estimated_savings_bytes"] = new_total_savings
    
    plan.plan_json = json.dumps(plan_data)
    plan.total_est_savings_bytes = new_total_savings
    plan.status = "approved" if not req.rejected_file_ids else "partial"
    db.add(plan)
    db.commit()
    db.close()
    
    if req.rejected_file_ids:
        print(f"User rejected {len(req.rejected_file_ids)} files. Learning preferences...")
        learn_preferences(scan_id, req.rejected_file_ids)
    
    res = run_executor(scan_id)
    return res

@app.get("/report/{scan_id}")
def get_report(scan_id: int):
    res = run_reporter(scan_id)
    
    db = next(get_session())
    scan = db.get(Scan, scan_id)
    
    # We don't have total_scanned_bytes natively stored right now, so let's sum it
    files = db.exec(select(FileInventory).where(FileInventory.scan_id == scan_id)).all()
    total_bytes = sum(f.size for f in files)
    
    # Actually count actions by checking action plan
    plan = db.exec(select(ActionPlan).where(ActionPlan.scan_id == scan_id)).first()
    deleted_count = 0
    compressed_count = 0
    saved_bytes = 0
    
    if plan and plan.status in ("approved", "partial", "executed"):
        plan_data = json.loads(plan.plan_json)
        deleted_count = len(plan_data.get("delete_candidates", []))
        compressed_count = len(plan_data.get("compress_candidates", []))
        saved_bytes = plan.total_est_savings_bytes
    
    db.close()
    
    res["stats"] = {
        "total_scanned_bytes": total_bytes,
        "saved_bytes": saved_bytes,
        "deleted_count": deleted_count,
        "compressed_count": compressed_count
    }
    return res

@app.get("/health")
def health_check():
    return {"status": "ok"}

@app.get("/quarantine")
def list_quarantine():
    db = next(get_session())
    records = db.exec(select(Quarantine)).all()
    db.close()
    return records

@app.post("/quarantine/{q_id}/restore")
def do_restore(q_id: int):
    res = restore_file(q_id)
    if res.get("status") == "error":
        raise HTTPException(status_code=400, detail=res.get("message"))
    return res

@app.get("/preferences")
def list_preferences():
    db = next(get_session())
    records = db.exec(select(UserPreference)).all()
    db.close()
    return records

@app.delete("/preferences/{pref_id}")
def delete_preference(pref_id: int):
    db = next(get_session())
    pref = db.get(UserPreference, pref_id)
    if pref:
        db.delete(pref)
        db.commit()
    db.close()
    return {"status": "success"}

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8765)
