import sys
import os
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from agent.sub_agents.scanner_agent import run_scanner
from agent.sub_agents.duplicate_agent import run_duplicate_detector
from agent.sub_agents.classifier_agent import run_classifier
from agent.sub_agents.planner_agent import run_planner
from db.session import create_db_and_tables

def run_pipeline(scan_id: int, root_dir: str):
    """Runs the first two agents sequentially."""
    create_db_and_tables() # Ensure DB is initialized
    
    print(f"Running Scanner Agent on {root_dir}...")
    scan_result = run_scanner(scan_id, root_dir)
    print(f"Scanner result: {scan_result}")
    
    print("Running Duplicate Detector Agent...")
    dup_result = run_duplicate_detector(scan_id)
    print(f"Duplicate detector result: {dup_result}")
    
    print("Running Classifier Agent...")
    class_result = run_classifier(scan_id)
    print(f"Classifier result: {class_result}")
    
    print("Running Planner Agent...")
    plan_result = run_planner(scan_id)
    print(f"Planner result: {plan_result}")
    
    return {"scan": scan_result, "duplicate": dup_result, "classifier": class_result, "planner": plan_result}
