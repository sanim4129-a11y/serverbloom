# crewai_project/agents.py
"""
Agent registry for CrewAI production pipeline (v2.0.0)
All agents and their associated tools are initialized and linked here.
"""

import logging

# Import agent instances
from planner import planner_agent
from script_writer import script_writer_agent
from media_research import media_research_agent
from media_collector import media_collector_agent
from narration import narration_agent
from video_assembly import video_assembly_agent

# Import tool instances
from ContentGenerator.VideoGenerator.ai.tools1 import media_tools, tts_tool, video_tool, media_asset_collector_tool

# ---------------------------------------------------------------------------
# Logging Setup
# ---------------------------------------------------------------------------
logger = logging.getLogger("crewai.agents")
if not logger.handlers:
    handler = logging.StreamHandler()
    formatter = logging.Formatter("[%(levelname)s] %(name)s: %(message)s")
    handler.setFormatter(formatter)
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)

# ---------------------------------------------------------------------------
# Safe Tool Assignment Helper
# ---------------------------------------------------------------------------

def safe_assign_tools(agent, tools, agent_name: str):
    """
    Assigns tools safely, logging any issues to help debugging CrewAI pipelines.
    """
    try:
        if not tools:
            logger.warning(f"{agent_name} has no tools assigned.")
        else:
            agent.tools = tools
            logger.info(f"{agent_name} assigned {len(tools)} tool(s): {[t.name for t in tools]}")
    except Exception as e:
        logger.error(f"Failed to assign tools to {agent_name}: {e}")
        agent.tools = []


# ---------------------------------------------------------------------------
# Tool Assignments per Agent
# ---------------------------------------------------------------------------

# 🧩 1. Planner Agent
# No external tools needed; relies purely on LLM reasoning.
safe_assign_tools(planner_agent, [], "Planner Agent")

# 🧠 2. Script Writer Agent
# May use language or formatting utilities (optional placeholder for future tools)
safe_assign_tools(script_writer_agent, [], "Script Writer Agent")

# 🔍 3. Media Research Agent
# Uses media search and retrieval utilities (handles inconsistent JSON gracefully)
safe_assign_tools(media_research_agent, media_tools, "Media Research Agent")


# 🔍 3. Media Research Agent
# Uses media search and retrieval utilities (handles inconsistent JSON gracefully)
safe_assign_tools(media_collector_agent, [media_asset_collector_tool], "Media Collector Agent")

# 🎙️ 4. Narration Agent
# Uses Text-to-Speech (TTS) tool for generating narration audio clips
safe_assign_tools(narration_agent, [tts_tool], "Narration Agent")

# 🎬 5. Video Assembly Agent
# Uses API-based VideoAssemblyTool (non-blocking, email-notified)
safe_assign_tools(video_assembly_agent, video_tool, "Video Assembly Agent")

# ---------------------------------------------------------------------------
# Agent Registry Export
# ---------------------------------------------------------------------------

__all__ = [
    "planner_agent",
    "script_writer_agent",
    "media_research_agent",
    "media_collector_agent",
    "narration_agent",
    "video_assembly_agent",
]
