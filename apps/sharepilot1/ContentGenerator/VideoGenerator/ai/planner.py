# crewai_project/agents.py

from crewai import Agent, LLM
from config import LLM_MODEL, MAX_VIDEO_DURATION, GOOGLE_API_KEY

# Initialize CrewAI-compatible LLM
# LiteLLM understands the "gemini/<model_name>" pattern
llm = LLM(
    model=LLM_MODEL,
    api_key=GOOGLE_API_KEY
)

# Define your planner agent
planner_agent = Agent(
    role="Content Planner",
    goal=(
        "Break down the user’s instructions into a structured video outline "
        f"with sections that align to the requested duration (up to {MAX_VIDEO_DURATION // 60} minutes)."
    ),
    backstory=(
        "An experienced video director who knows how to pace educational, "
        "entertaining, and professional video content. Ensures proper "
        "flow, logical sequencing, and approximate length."
    ),
    verbose=True,
    llm=llm,
)
