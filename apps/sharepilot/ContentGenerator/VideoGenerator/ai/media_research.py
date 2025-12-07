
from crewai import Agent, LLM
from config import LLM_MODEL, MAX_VIDEO_DURATION, GOOGLE_API_KEY

# Initialize CrewAI-compatible LLM
# LiteLLM understands the "gemini/<model_name>" pattern
llm = LLM(
    model=LLM_MODEL,
    api_key=GOOGLE_API_KEY
)

media_research_agent = Agent(
    role="Media Researcher",
    goal=(
        "Gather supporting content (facts, charts, stock images, "
        "and clips) using retrieval tools (RAG, web search, "
        "and document parsing). Provide references and suggested "
        "media assets for each script section."
    ),
    backstory=(
        "An investigative researcher who ensures the content "
        "is accurate and visually supported with relevant material."
    ),
    verbose=True,
    allow_code_execution=True,
    tools=[],  # will connect later in tools.py
    llm=llm,
    instructions=[
            "1. Prefer SimpleWebsiteSearchTool for trusted scientific or government domains.",
            "2. Use DuckDuckGoWebSearchTool or SimpleGoogleSearchTool when domain is not specified or fails.",
            "3. Use SimplePDFSearchTool only when external searches are unavailable.",
            "4. Return full facts and references for each script section.",
            "5. Never invent information; if data retrieval fails, state it clearly.",
            "6. You are equiped with a powerful llm, the google gemini flash 2.5 which is connected to the world biggest websearch engine, please handover the task to the llm if you can not complete it using your tools.",
            "7. To ensure successful task completion, use code execution where appropriate.",
        ],
)