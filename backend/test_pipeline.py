import os
from agent.root_agent import run_pipeline
from db.session import get_session
from db.models import DuplicateGroup, FileInventory, ActionPlan
from sqlmodel import select

if __name__ == "__main__":
    # create a dummy test folder
    os.makedirs("test_data", exist_ok=True)
    with open("test_data/file1.txt", "w") as f: f.write("hello")
    with open("test_data/file2.txt", "w") as f: f.write("hello")
    with open("test_data/file3.txt", "w") as f: f.write("world")
    
    result = run_pipeline(1, os.path.abspath("test_data"))
    print("Pipeline Result:")
    import pprint
    pprint.pprint(result)

    db = next(get_session())
    plan = db.exec(select(ActionPlan)).first()
    if plan:
        print("\nGenerated Action Plan JSON:")
        print(plan.plan_json)
