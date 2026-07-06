import os
import pytest
import sys
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from db.session import get_session, create_db_and_tables
from agent.tools.action_tools import quarantine_file, restore_file
import shutil

def setup_module():
    create_db_and_tables()

def test_no_silent_delete():
    """Assert no os.remove call path exists for delete actions."""
    with open("agent/tools/action_tools.py", "r") as f:
        content = f.read()
    assert "os.remove" not in content, "os.remove found in action_tools! Silent delete is forbidden."
    assert "os.unlink" not in content, "os.unlink found in action_tools! Silent delete is forbidden."

def test_undo_correctness():
    """Quarantine then restore, verify content matches original."""
    test_file = "test_undo.txt"
    with open(test_file, "w") as f:
        f.write("test content")
        
    res = quarantine_file(test_file)
    assert res["status"] == "success"
    assert not os.path.exists(test_file)
    
    qid = res["quarantine_id"]
    restore_res = restore_file(qid)
    assert restore_res["status"] == "success", f"Restore failed: {restore_res}"
    
    assert os.path.exists(test_file)
    with open(test_file, "r") as f:
        assert f.read() == "test content"
        
    os.remove(test_file) # cleanup the test

def test_locked_file():
    """Simulate PermissionError handled without crash."""
    test_file = "test_locked.txt"
    with open(test_file, "w") as f:
        f.write("locked")
    
    # In Windows, opening a file without sharing mode locks it.
    f = open(test_file, "a")
    
    res = quarantine_file(test_file)
    assert res["status"] == "error"
    
    f.close()
    os.remove(test_file)
