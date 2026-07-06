import sys
import os
import json
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))
from db.models import FileInventory, UserPreference, ActionPlan
from db.session import get_session
from sqlmodel import select
import requests

PREFERENCE_SYSTEM_PROMPT = """You are an AI Preference Learning Agent.
The user has rejected the deletion of specific files that were proposed for deletion.
Your job is to analyze the rejected files and extract a concise, generalized rule describing what the user wants to keep.
For example, if they rejected deleting '.psd' files, your rule might be: "Never suggest deleting .psd files."
If they rejected deleting files in a 'taxes' folder, your rule might be: "Do not delete files in any 'taxes' folder."
Return a JSON object with a single string 'pattern' describing the rule.
"""

def learn_preferences(scan_id: int, rejected_file_ids: list[int]):
    """Analyzes rejected files and extracts a UserPreference rule."""
    if not rejected_file_ids:
        return

    db_generator = get_session()
    db = next(db_generator)
    
    try:
        # Get metadata for rejected files
        rejected_files = db.exec(
            select(FileInventory).where(FileInventory.id.in_(rejected_file_ids))
        ).all()
        
        if not rejected_files:
            db_generator.close()
            return
            
        file_data = []
        for f in rejected_files:
            file_data.append({
                "path": f.path,
                "size": f.size,
                "mime_type": f.mime_type
            })
            
        prompt = f"The user rejected deleting these files:\n{json.dumps(file_data, indent=2)}\n\nExtract a generalized preference rule."
        
        url = "http://localhost:11434/api/generate"
        payload = {
            "model": "phi3:mini",
            "system": PREFERENCE_SYSTEM_PROMPT,
            "prompt": prompt,
            "format": "json",
            "stream": False
        }
        response = requests.post(url, json=payload, timeout=60)
        response.raise_for_status()
        
        result = json.loads(response.json()["response"])
        pattern = result.get("pattern")
        
        if pattern:
            pref = UserPreference(
                pattern=pattern,
                decision="keep",
                learned_from_scan_id=scan_id
            )
            db.add(pref)
            db.commit()
            print(f"Learned new user preference: {pattern}")
            
    except Exception as e:
        print(f"Failed to learn preference: {e}")
    finally:
        db_generator.close()
