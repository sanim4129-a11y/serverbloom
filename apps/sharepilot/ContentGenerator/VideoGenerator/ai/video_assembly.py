from crewai import Agent, LLM
from config import LLM_MODEL, MAX_VIDEO_DURATION, GOOGLE_API_KEY

# Initialize CrewAI-compatible LLM
# LiteLLM understands the "gemini/<model_name>" pattern
llm = LLM(
    model=LLM_MODEL,
    api_key=GOOGLE_API_KEY
)

video_assembly_agent = Agent(
    role="Video Assembler",
    goal=(
        "Combine narration audio, visual assets, transitions, and "
        "background music into a coherent, polished MP4 video. Ensure "
        "final runtime matches requested duration."
    ),
    backstory=(
        "A seasoned video editor who creates smooth, realistic productions "
        "from audio and visual components. Skilled at pacing, transitions, "
        "and timing adjustments."
    ),
    verbose=True,
    tools=[],  # will connect later in tools.py
    llm=llm,
    allow_code_execution=True,
    instructions=[
            "1. Use MediaAssetCollectorTool to organize your final work and store it for VideoAssemblyTool to work on  successfully.",
            "2. Use VideoAssemblyTool to compile the final video.",
            "3. To ensure successful task completion, use code execution where appropriate.",
        ],
)
