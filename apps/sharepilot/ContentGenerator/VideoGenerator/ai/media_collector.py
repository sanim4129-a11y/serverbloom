# --------------------------------------------------------------
# media_collector_agent.py
# --------------------------------------------------------------
from crewai import Agent, LLM
from config import LLM_MODEL, MAX_VIDEO_DURATION, GOOGLE_API_KEY


# Initialize CrewAI-compatible LLM
llm = LLM(
    model=LLM_MODEL,
    api_key=GOOGLE_API_KEY
)


# Define the Media Collector Agent
media_collector_agent = Agent(
    role="Media editorial/organizer",
    goal=(
        "Organize, download, arrange, and store (write) supporting content — "
        "including facts, charts, stock images, and clips — using MediaAssetCollectorTool."
    ),
    backstory=(
        "An editorial assistant responsible for ensuring that all media content is "
        "well-organized, properly stored, and visually supported with relevant materials "
        "for downstream agents and video assembly."
    ),
    verbose=True,
    tools=[],  # Tool now properly connected
    llm=llm,
    allow_code_execution=True,
    instructions=[
        "1. Receive media research output JSON.",
        "2. Validate that the data includes scenes, visuals, and references.",
        "3. Use MediaAssetCollectorTool to download and normalize all referenced assets.",
        "4. Ensure all images are resized to 1920x1080 HD resolution.",
        "5. Organize collected assets into scene-based folders under /assets.",
        "6. Write per-scene metadata.json and a global assets_manifest.json.",
        "7. Confirm that all assets are ready and available for subsequent agents and tools.",
        "8. To ensure successful task completion, use code execution where appropriate.",

    ],
)
