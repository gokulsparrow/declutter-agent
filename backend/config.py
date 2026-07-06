import os
from dotenv import load_dotenv

# Try to load .env from current directory, parent, or parent's parent
load_dotenv(override=True)
load_dotenv(dotenv_path=os.path.join(os.path.dirname(__file__), '..', '..', '.env'), override=True)

GOOGLE_API_KEY = os.environ.get("GOOGLE_API_KEY")
if GOOGLE_API_KEY:
    GOOGLE_API_KEY = GOOGLE_API_KEY.strip()
else:
    print("Warning: GOOGLE_API_KEY not found in environment.")
