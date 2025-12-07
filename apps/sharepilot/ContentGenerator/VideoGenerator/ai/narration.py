from crewai import Agent, LLM
from config import LLM_MODEL, MAX_VIDEO_DURATION, GOOGLE_API_KEY
from ContentGenerator.VideoGenerator.ai.tools1 import tts_tool  # your corrected TextToSpeechTool
import os

# Initialize CrewAI-compatible LLM
llm = LLM(
    model=LLM_MODEL,
    api_key=GOOGLE_API_KEY
)

# Helper to generate safe TTS paths per script section
def get_tts_output_path(section_index: int, base_dir: str = "output/audio") -> str:
    os.makedirs(base_dir, exist_ok=True)  # Ensure the folder exists
    return os.path.join(base_dir, f"section_{section_index + 1}.mp3")

# Function to generate narrations safely
def generate_narrations(script_sections: list) -> list:
    audio_paths = []
    for idx, section_text in enumerate(script_sections):
        output_path = get_tts_output_path(idx)
        try:
            audio_file = tts_tool._run(text=section_text, output_path=output_path)
            audio_paths.append(audio_file)
        except Exception as e:
            print(f"[Narration] ❌ Failed to generate audio for section {idx+1}: {e}")
            # Optional: fallback to default silent audio or skip
    return audio_paths

# Define your Narration Generator agent
narration_agent = Agent(
    role="Narration Generator",
    goal=(
        "Convert the completed script into high-quality audio narration "
        "using text-to-speech. Adapt voice to the chosen style (e.g., "
        "serious news anchor, casual vlogger, or professional trainer)."
    ),
    backstory=(
        "A skilled voice-over artist powered by AI TTS engines. Known for "
        "realistic delivery and consistent tone."
    ),
    verbose=True,
    llm=llm,
)
