import sys
import os
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))
from agent.tools.hash_tools import hash_exact, hash_perceptual
from db.models import FileInventory, DuplicateGroup
from db.session import get_session
from sqlmodel import select
import json
import imagehash

def run_duplicate_detector(scan_id: int, perceptual_threshold: int = 5):
    """Finds exact and near duplicates for a given scan_id and saves them."""
    db_generator = get_session()
    db = next(db_generator)
    
    # Fetch all files for this scan
    files = db.exec(select(FileInventory).where(FileInventory.scan_id == scan_id)).all()
    
    # 1. Compute exact hashes
    hash_map = {}
    for f in files:
        h = hash_exact(f.path)
        f.sha256 = h
        if not h:
            continue
        if h not in hash_map:
            hash_map[h] = []
        hash_map[h].append(f)
    db.commit()
    
    # Create exact duplicate groups
    for h, group in hash_map.items():
        if len(group) > 1:
            savings = sum(f.size for f in group[1:])
            dup_group = DuplicateGroup(
                scan_id=scan_id,
                group_type="exact",
                file_ids=json.dumps([f.id for f in group]),
                est_savings_bytes=savings
            )
            db.add(dup_group)
            
    # 2. Compute perceptual hashes for images
    images = [f for f in files if f.mime_type and f.mime_type.startswith('image/')]
    for img in images:
        img.phash = hash_perceptual(img.path)
    db.commit()
    
    # Create near-duplicate groups
    processed_ids = set()
    for i, img1 in enumerate(images):
        if img1.id in processed_ids or not img1.phash:
            continue
        group = [img1]
        for img2 in images[i+1:]:
            if img2.id in processed_ids or not img2.phash:
                continue
            try:
                h1 = imagehash.hex_to_hash(img1.phash)
                h2 = imagehash.hex_to_hash(img2.phash)
                if h1 - h2 <= perceptual_threshold:
                    group.append(img2)
            except Exception:
                pass
        
        if len(group) > 1:
            for g in group:
                processed_ids.add(g.id)
            savings = sum(f.size for f in group[1:])
            dup_group = DuplicateGroup(
                scan_id=scan_id,
                group_type="near",
                file_ids=json.dumps([f.id for f in group]),
                est_savings_bytes=savings
            )
            db.add(dup_group)
    
    db.commit()
    db_generator.close()
    return {"status": "success"}
