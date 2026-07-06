import os
import shutil
import tempfile
import time
import json
from fastapi.testclient import TestClient
import pytest
import sys

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from main import app
from db.session import get_session
from db.models import ActionPlan

client = TestClient(app)

def test_full_pipeline():
    # 1. Setup temp directory
    test_dir = tempfile.mkdtemp()
    try:
        # Create an old large file (we use .log so heuristic deletes it or AI flags it)
        large_file = os.path.join(test_dir, "old_logs.log")
        with open(large_file, "wb") as f:
            f.write(os.urandom(1024 * 1024 * 5)) # 5MB
            
        # Create duplicates (e.g. .jpg so they are sent to AI despite fast heuristics)
        dup1 = os.path.join(test_dir, "photo1.jpg")
        dup2 = os.path.join(test_dir, "photo2.jpg")
        
        content = b"fake image content" * 100
        with open(dup1, "wb") as f:
            f.write(content)
        with open(dup2, "wb") as f:
            f.write(content)
            
        # 2. Run Scan
        res = client.post("/scan", json={"folder_path": test_dir})
        assert res.status_code == 200
        scan_id = res.json()["scan_id"]
        
        # TestClient runs background tasks synchronously, so it should be done now.
        status_res = client.get(f"/scan/{scan_id}/status")
        
        # 3. Get Plan
        plan_res = client.get(f"/plan/{scan_id}")
        assert plan_res.status_code == 200, plan_res.json()
        plan_data = plan_res.json()["plan"]
        
        # Verify plan has delete candidates
        print("PLAN DATA:", json.dumps(plan_data, indent=2))
        assert len(plan_data["delete_candidates"]) > 0
        
        # 4. Apply Plan (Approve only the duplicate deletion, reject others)
        dup2_id = None
        for c in plan_data["delete_candidates"]:
            if "photo2" in c["path"]:
                dup2_id = c["file_id"]
                break
                
        if not dup2_id:
            for c in plan_data["delete_candidates"]:
                if "photo1" in c["path"]:
                    dup2_id = c["file_id"]
                    break
        
        log_id = None
        for c in plan_data["delete_candidates"]:
            if "old_logs.log" in c["path"]:
                log_id = c["file_id"]
                break
                
        approved = []
        if dup2_id:
            approved.append(dup2_id)
        if log_id:
            approved.append(log_id)
            
        print("APPROVED IDS:", approved)
            
        apply_res = client.post(f"/apply/{scan_id}", json={
            "approved_file_ids": approved,
            "rejected_file_ids": []
        })
        assert apply_res.status_code == 200
        
        # 5. Get Report and assert
        report_res = client.get(f"/report/{scan_id}")
        assert report_res.status_code == 200
        report = report_res.json()
        
        # Assert actual savings vs reported
        assert report["stats"]["saved_bytes"] > 0
        assert report["stats"]["deleted_count"] == len(approved)
        
    finally:
        shutil.rmtree(test_dir)
