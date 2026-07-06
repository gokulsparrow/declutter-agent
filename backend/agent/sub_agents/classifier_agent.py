import sys
import os
import time
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))
from db.models import FileInventory, DuplicateGroup, Classification, UserPreference
from db.session import get_session
from agent.prompts.classifier_prompt import CLASSIFIER_SYSTEM_PROMPT
from sqlmodel import select
import requests
import json

def classify_with_backoff(prompt: str, retries: int = 5):
    url = "http://localhost:11434/api/generate"
    payload = {
        "model": "phi3:mini",
        "system": CLASSIFIER_SYSTEM_PROMPT,
        "prompt": prompt,
        "format": "json",
        "stream": False
    }
    
    backoff = 2
    for attempt in range(retries):
        try:
            response = requests.post(url, json=payload, timeout=120)
            response.raise_for_status()
            result = response.json()
            return json.loads(result["response"])
        except Exception as e:
            err_str = str(e)
            if attempt < retries - 1:
                print(f"Ollama unavailable or error: {err_str[:30]}. Retrying in {backoff} seconds...")
                time.sleep(backoff)
                backoff *= 2
            else:
                raise e

def run_classifier(scan_id: int, progress_callback=None):
    """Classifies each file in the inventory using heuristics and AI."""
    db_generator = get_session()
    db = next(db_generator)
    
    files = db.exec(select(FileInventory).where(FileInventory.scan_id == scan_id)).all()
    duplicates = db.exec(select(DuplicateGroup).where(DuplicateGroup.scan_id == scan_id)).all()
    preferences = db.exec(select(UserPreference)).all()
    
    pref_text = "No user preferences learned yet."
    if preferences:
        pref_rules = [p.pattern for p in preferences]
        pref_text = "USER PREFERENCES (CRITICAL - YOU MUST FOLLOW THESE RULES):\n- " + "\n- ".join(pref_rules)
    
    dup_map = {}
    for dup in duplicates:
        file_ids = json.loads(dup.file_ids)
        for fid in file_ids:
            dup_map[fid] = dup
    
    # Process files with heuristics first
    ai_queue = []
    
    for f in files:
        ext = os.path.splitext(f.path)[1].lower()
        
        # If it's a duplicate, ALWAYS send to AI
        if f.id in dup_map:
            ai_queue.append(f)
            continue
            
        # Delete heuristics (Expanded)
        if ext in ['.tmp', '.bak', '.log', '.old', '.crash', '.swp', '.temp'] or 'node_modules' in f.path or '__pycache__' in f.path or '.DS_Store' in f.path:
            classification = Classification(
                file_id=f.id, verdict="delete", rationale="Heuristic: Junk or temporary file", confidence=0.9
            )
            db.add(classification)
            
        # Keep heuristics (Expanded: < 2MB, Media files, System files)
        elif ext in ['.exe', '.dll', '.sys', '.ini', '.msi', '.cab', '.pdf', '.jpg', '.jpeg', '.png', '.mp4', '.wav', '.mp3', '.gif', '.zip', '.rar'] or f.size < 2 * 1024 * 1024:
            classification = Classification(
                file_id=f.id, verdict="keep", rationale="Heuristic: Common media/system file or under 2MB", confidence=0.9
            )
            db.add(classification)
            
        else:
            ai_queue.append(f)
            
    db.commit()

    # Process remaining files with AI in batches of 10
    BATCH_SIZE = 10
    total_ai = len(ai_queue)
    
    for i in range(0, total_ai, BATCH_SIZE):
        if progress_callback:
            progress_callback(f"Classifying files with AI ({i}/{total_ai})...")
            
        batch = ai_queue[i:i + BATCH_SIZE]
        
        prompt_data = []
        for f in batch:
            dup_info = "None"
            if f.id in dup_map:
                dup = dup_map[f.id]
                file_ids = json.loads(dup.file_ids)
                is_primary = f.id == file_ids[0]
                dup_info = f"Part of {dup.group_type} duplicate group. Is Primary: {is_primary}. Group Size: {len(file_ids)}"
            
            prompt_data.append({
                "file_id": f.id,
                "path": f.path,
                "size": f.size,
                "mime": f.mime_type,
                "created": str(f.created_at),
                "duplicate_info": dup_info
            })
            
        prompt = f"Here is a batch of files:\n{json.dumps(prompt_data, indent=2)}\n\n{pref_text}\n\nClassify these files."
        print(f"Classifying AI batch {i//BATCH_SIZE + 1}/{(total_ai + BATCH_SIZE - 1)//BATCH_SIZE}...")
        
        try:
            result = classify_with_backoff(prompt)
            
            for res_item in result.get("results", []):
                classification = Classification(
                    file_id=res_item.get("file_id"),
                    verdict=res_item.get("verdict", "review"),
                    rationale=res_item.get("rationale", "No rationale provided"),
                    confidence=res_item.get("confidence", 0.5)
                )
                db.add(classification)
            db.commit()
            
        except Exception as e:
            err_msg = str(e)
            print(f"Failed to classify batch starting at file {batch[0].id}: {err_msg[:100]}...")
            
            # Fallback for the batch
            for f in batch:
                classification = Classification(
                    file_id=f.id,
                    verdict="review",
                    rationale="Error during batch classification",
                    confidence=0.0
                )
                db.add(classification)
            db.commit()
            
            if "ConnectionRefused" in err_msg or "Failed to establish a new connection" in err_msg:
                print("Ollama is not running. Aborting classification for remaining files.")
                break
    db_generator.close()
    return {"status": "success"}
