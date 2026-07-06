import os
from dotenv import load_dotenv
from google import genai

# Force override to ensure we read the right .env
env_path = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '.env'))
load_dotenv(dotenv_path=env_path, override=True)

key = os.environ.get("GOOGLE_API_KEY")
print(f"Loaded Key: {key}")

client = genai.Client(api_key=key)
try:
    response = client.models.generate_content(
        model="gemini-2.5-flash",
        contents="Say hello"
    )
    print("Response:", response.text)
except Exception as e:
    print("Error:", str(e))
