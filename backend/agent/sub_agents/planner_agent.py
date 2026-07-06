import sys
import os
import json
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))
from db.models import FileInventory, Classification, ActionPlan
from db.session import get_session
from agent.prompts.planner_prompt import PLANNER_SYSTEM_PROMPT
from sqlmodel import select
import requests
from typing import List

def run_planner(scan_id: int):
    """Synthesizes classifications into a structured ActionPlan."""
    
    db_generator = get_session()
    db = next(db_generator)
    
    files = db.exec(select(FileInventory).where(FileInventory.scan_id == scan_id)).all()
    
    # Get all classifications for files in this scan
    classifications = db.exec(
        select(Classification)
        .join(FileInventory, Classification.file_id == FileInventory.id)
        .where(FileInventory.scan_id == scan_id)
    ).all()
    
    # Prepare prompt data
    class_map = {c.file_id: c for c in classifications}
    prompt_data = []
    for f in files:
        c = class_map.get(f.id)
        if c and c.verdict in ['delete', 'compress', 'review']:
            prompt_data.append({
                "file_id": f.id,
                "path": f.path,
                "size": f.size,
                "verdict": c.verdict,
                "rationale": c.rationale
            })
            
    if not prompt_data:
        print("No files require planning. Bypassing LLM.")
        plan_data = {
            "delete_candidates": [],
            "compress_candidates": [],
            "proposed_taxonomy": "No reorganization needed. All scanned files were automatically kept.",
            "total_estimated_savings_bytes": 0
        }
        plan = ActionPlan(
            scan_id=scan_id,
            plan_json=json.dumps(plan_data),
            total_est_savings_bytes=0,
            status="approved"
        )
        db.add(plan)
        db.commit()
        db_generator.close()
        return {"status": "success", "plan": plan_data}
        
    prompt = f"Here are the classified files:\n{json.dumps(prompt_data, indent=2)}\n\nGenerate the ActionPlan."
    
    import time
    url = "http://localhost:11434/api/generate"
    payload = {
        "model": "phi3:mini",
        "system": PLANNER_SYSTEM_PROMPT,
        "prompt": prompt,
        "format": "json",
        "stream": False
    }
    
    backoff = 2
    for attempt in range(5):
        try:
            response = requests.post(url, json=payload, timeout=120)
            response.raise_for_status()
            result = response.json()
            plan_data = json.loads(result["response"])
            
            # Calculate individual and total space savings in Python (LLMs are bad at math!)
            total_savings = 0
            file_sizes = {f.id: f.size for f in files}
            
            for item in plan_data.get("delete_candidates", []):
                fid = item.get("file_id")
                if fid is not None:
                    fid = int(fid)
                size = file_sizes.get(fid, 0)
                item["estimated_savings_bytes"] = size
                item["file_id"] = fid  # Fix it in the JSON too
                total_savings += size
                
            for item in plan_data.get("compress_candidates", []):
                fid = item.get("file_id")
                if fid is not None:
                    fid = int(fid)
                size = file_sizes.get(fid, 0)
                savings = int(size * 0.5)  # Estimate 50% savings
                item["estimated_savings_bytes"] = savings
                item["file_id"] = fid
                total_savings += savings
                
            plan_data["total_estimated_savings_bytes"] = total_savings
            break
        except Exception as e:
            err_str = str(e)
            if attempt < 4:
                print(f"Ollama unavailable. Retrying in {backoff} seconds...")
                time.sleep(backoff)
                backoff *= 2
            else:
                print(f"Failed to generate ActionPlan: {e}")
                db_generator.close()
                return {"status": "error", "message": err_str}
        
    plan = ActionPlan(
        scan_id=scan_id,
        plan_json=json.dumps(plan_data),
        total_est_savings_bytes=plan_data.get("total_estimated_savings_bytes", 0),
        status="proposed"
    )
    db.add(plan)
    db.commit()
        
    db_generator.close()
    return {"status": "success", "plan": plan_data}
