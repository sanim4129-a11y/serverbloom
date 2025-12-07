import os
import uuid
import json
import logging
from typing import Optional
from fastapi import FastAPI, BackgroundTasks
from pydantic import BaseModel

# -----------------------------------------------------
# Logging
# -----------------------------------------------------
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("app.main")

# -----------------------------------------------------
# Paths
# -----------------------------------------------------
BASE_PROJECT_DIR = "/app/generated_projects"

# -----------------------------------------------------
# CrewAI Imports
# -----------------------------------------------------
try:
    from crewai import Agent, Task, Crew, Process
    from crewai.tools import BaseTool
    CREWAI_AVAILABLE = True
except ImportError as e:
    logger.error(f"CrewAI import failed: {e}")
    CREWAI_AVAILABLE = False


# -----------------------------------------------------
# Custom Tools
# -----------------------------------------------------
class DirectoryCreateTool(BaseTool):
    name: str = "DirectoryCreateTool"
    description: str = "Create project directories"

    def _run(self, path: str) -> str:
        os.makedirs(path, exist_ok=True)
        return f"Directory created: {path}"


class SafeFileWriteTool(BaseTool):
    name: str = "SafeFileWriteTool"
    description: str = "Safely write files to disk"

    def __init__(self, base_dir: str):
        super().__init__()
        self.base_dir = base_dir

    def _sanitize_path(self, relative_path: str) -> str:
        clean = os.path.normpath(relative_path).lstrip("/\\")
        full = os.path.abspath(os.path.join(self.base_dir, clean))

        if not full.startswith(os.path.abspath(self.base_dir)):
            raise ValueError("Unsafe path detected")

        return full

    def _run(self, file_path: str, content: str) -> str:
        full_path = self._sanitize_path(file_path)

        os.makedirs(os.path.dirname(full_path), exist_ok=True)
        with open(full_path, "w", encoding="utf-8") as f:
            f.write(content)

        return f"File written: {full_path}"


# -----------------------------------------------------
# FastAPI App
# -----------------------------------------------------
app = FastAPI()


class RunRequest(BaseModel):
    request: str
    project_type: Optional[str] = "web_app"


# -----------------------------------------------------
# Crew Builder
# -----------------------------------------------------
def build_web_development_crew(llm, user_request: str, project_type: str):
    dir_tool = DirectoryCreateTool()
    file_tool = SafeFileWriteTool(base_dir=BASE_PROJECT_DIR)

    architect = Agent(
        role="Software Architect",
        goal="Design the project structure and files",
        backstory="You design clean, scalable web projects.",
        tools=[dir_tool, file_tool],
        llm=llm,
        verbose=True
    )

    task = Task(
        description=f"""
Create a {project_type} project based on this request:

{user_request}

You MUST:
1. Create folder structure
2. Create real files
""",
        expected_output="A working project scaffold with real files"
    )

    crew = Crew(
        agents=[architect],
        tasks=[task],
        process=Process.sequential
    )

    return crew


# -----------------------------------------------------
# LLM (Gemini example)
# -----------------------------------------------------
def get_llm():
    from langchain_google_genai import ChatGoogleGenerativeAI

    return ChatGoogleGenerativeAI(
        model="gemini-1.5-flash",
        temperature=0.2
    )


# -----------------------------------------------------
# Job Runner
# -----------------------------------------------------
def run_enhanced_crew_job(job_id: str, user_request: str, project_type: str):
    logger.info(f"Job {job_id} starting: {project_type}")

    try:
        llm = get_llm()
        crew = build_web_development_crew(llm, user_request, project_type)
        result = crew.kickoff()

        result_path = os.path.join(BASE_PROJECT_DIR, f"{job_id}_result.txt")
        with open(result_path, "w", encoding="utf-8") as f:
            f.write(str(result))

        logger.info(f"Job {job_id} completed")

    except Exception as e:
        logger.exception(f"Job {job_id} failed: {e}")


# -----------------------------------------------------
# API Routes
# -----------------------------------------------------
@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/run")
def run(request: RunRequest, background_tasks: BackgroundTasks):
    if not CREWAI_AVAILABLE:
        return {"error": "CrewAI not available"}

    job_id = str(uuid.uuid4())

    background_tasks.add_task(
        run_enhanced_crew_job,
        job_id,
        request.request,
        request.project_type
    )

    return {"job_id": job_id, "status": "started"}
