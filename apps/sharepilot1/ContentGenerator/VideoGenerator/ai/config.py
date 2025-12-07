# crewai_project/config.py
import os
from dotenv import load_dotenv

# Load environment variables from .env
load_dotenv()

# Default LLM model
# Use "gemini/gemini-1.5-pro-latest" for LiteLLM compatibility
LLM_MODEL = "gemini/gemini-2.5-flash"


# Video config
MAX_VIDEO_DURATION = 45 * 60  # seconds

# API keys
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
ELEVENLABS_API_KEY = os.getenv("ELEVENLABS_API_KEY")
GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY")

# Safety check
if not GOOGLE_API_KEY:
    raise ValueError("❌ GOOGLE_API_KEY is missing. Add it to your .env file.")
