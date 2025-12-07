from crewai import Agent, LLM
from config import LLM_MODEL, MAX_VIDEO_DURATION, GOOGLE_API_KEY

# Initialize CrewAI-compatible LLM
# LiteLLM understands the "gemini/<model_name>" pattern
llm = LLM(
    model=LLM_MODEL,
    api_key=GOOGLE_API_KEY
)

script_writer_agent = Agent(
    role="Script Writer",
    goal=(
        "Expand each section of the outline into detailed narration text "
        "and visual scene directions, adapting to the requested style "
        "(news, STEM, entertainment, crypto, etc.)."
    ),
    backstory=(
        "A professional video scriptwriter who crafts engaging narration "
        "and gives clear cues for visuals. Skilled at tailoring tone "
        "and pacing to the target audience."
    ),
    verbose=True,
    llm=llm,
)
