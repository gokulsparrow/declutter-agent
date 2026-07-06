import sys
import os
import json
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))
from db.models import ActionPlan, AgentAction
from db.session import get_session
from agent.prompts.reporter_prompt import REPORTER_SYSTEM_PROMPT
from sqlmodel import select
from sqlmodel import select
import requests

def run_reporter(scan_id: int):
    """Generates a summary of the executed plan."""
    db_generator = get_session()
    db = next(db_generator)
    
    # Get the executed plan
    plan = db.exec(select(ActionPlan).where(ActionPlan.scan_id == scan_id)).first()
    if not plan or plan.status != "executed":
        db_generator.close()
        return {"status": "error", "message": "No executed plan found for this scan."}
    
    # We would normally query AgentAction to see what actually succeeded,
    # but for simplicity we'll just base it on the plan's estimated savings
    # and the fact that it was executed.
    
    prompt = f"""
Scan ID: {scan_id}
Total estimated savings bytes: {plan.total_est_savings_bytes}
Status: Executed

Please write the summary report.
"""
    try:
        url = "http://localhost:11434/api/generate"
        payload = {
            "model": "phi3:mini",
            "system": REPORTER_SYSTEM_PROMPT,
            "prompt": prompt,
            "format": "json",
            "stream": False
        }
        response = requests.post(url, json=payload, timeout=60)
        response.raise_for_status()
        report_data = json.loads(response.json()["response"])
        db_generator.close()
        return {"status": "success", "summary": report_data.get("summary")}
    except Exception as e:
        db_generator.close()
        return {"status": "error", "message": str(e)}
