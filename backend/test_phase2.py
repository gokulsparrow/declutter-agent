import os
from agent.root_agent import run_pipeline_phase2
from db.session import get_session
from db.models import DuplicateGroup, FileInventory
from sqlmodel import select

if __name__ == "__main__":
    # create a dummy test folder
    os.makedirs("test_data", exist_ok=True)
    with open("test_data/file1.txt", "w") as f: f.write("hello")
    with open("test_data/file2.txt", "w") as f: f.write("hello")
    with open("test_data/file3.txt", "w") as f: f.write("world")
    
    result = run_pipeline_phase2(1, os.path.abspath("test_data"))
    print(result)

    # query DB to check if exact duplicate was found
    db = next(get_session())
    dups = db.exec(select(DuplicateGroup)).all()
    print("Duplicate Groups:", dups)
