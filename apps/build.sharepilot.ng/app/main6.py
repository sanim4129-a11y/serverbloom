import os
import uuid
import logging
import threading
from pathlib import Path
from typing import Dict, Any, Optional, List

from fastapi import FastAPI
from pydantic import BaseModel, Field

from crewai import Agent, Task, Crew
from crewai.tools import BaseTool

# =========================
# LOGGING
# =========================
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("enhanced_coding_crew")

# =========================
# FASTAPI APP
# =========================
app = FastAPI()

# =========================
# GLOBAL STATE
# =========================
jobs: Dict[str, Dict[str, Any]] = {}
jobs_lock = threading.Lock()

BASE_PROJECT_DIR = Path("./generated_projects")
BASE_PROJECT_DIR.mkdir(exist_ok=True)

# =========================
# REQUEST MODEL
# =========================
class RunRequest(BaseModel):
    user_request: str
    provider: Optional[str] = None
    model: Optional[str] = None

# =========================
# FILE/FOLDER TOOLS
# =========================
class FileWriteTool(BaseTool):
    name: str = "FileWriteTool"
    description: str = "Write files to the project directory."
    job_id: str = Field(..., description="Job ID for file writes")

    def _run(self, path: str, content: str) -> str:
        base_dir = BASE_PROJECT_DIR / self.job_id
        base_dir.mkdir(parents=True, exist_ok=True)
        file_path = base_dir / path
        file_path.parent.mkdir(parents=True, exist_ok=True)
        with open(file_path, "w", encoding="utf-8") as f:
            f.write(content)
        return f"Wrote file: {file_path}"

class FolderCreateTool(BaseTool):
    name: str = "FolderCreateTool"
    description: str = "Create folders in the project directory."
    job_id: str = Field(..., description="Job ID for folder creation")

    def _run(self, path: str) -> str:
        base_dir = BASE_PROJECT_DIR / self.job_id
        folder_path = base_dir / path
        folder_path.mkdir(parents=True, exist_ok=True)
        return f"Created folder: {folder_path}"

# =========================
# CREW BUILDER
# =========================


# FIXED: Enhanced LLM provider support
def load_llm(provider: str, model: str):
    if not CREWAI_AVAILABLE:
        raise ImportError("CrewAI not available.")
    
    provider = (provider or "").lower()
    model = model or "gpt-4"
    
    from crewai.llm import LLM
    
    if provider in ("openai",):
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key:
            logger.warning("OPENAI_API_KEY not set, using DummyLLM")
            return DummyLLM()
        return LLM(model=f"openai/{model}", temperature=0.2, api_key=api_key)
    
    elif provider in ("google", "gemini"):
        api_key = os.getenv("GOOGLE_API_KEY")
        if not api_key:
            logger.warning("GOOGLE_API_KEY not set, using DummyLLM")
            return DummyLLM()
        return LLM(model=f"gemini/{model}", temperature=0.2, api_key=api_key)
    
    elif provider in ("anthropic", "claude"):
        api_key = os.getenv("ANTHROPIC_API_KEY")
        if not api_key:
            logger.warning("ANTHROPIC_API_KEY not set, using DummyLLM")
            return DummyLLM()
        return LLM(model=f"anthropic/{model}", temperature=0.2, api_key=api_key)
    
    return DummyLLM()  # Fallback




def build_web_development_crew(llm, user_request: str, job_id: str) -> Crew:
    llm = load_llm(provider, model)
    tools = [
        FileWriteTool(job_id=job_id),
        FolderCreateTool(job_id=job_id)
    ]

    architect = Agent(
        role="Software Architect",
        goal="Design project folder structure",
        backstory="Expert system architect",
        tools=tools,
        llm=llm
    )

    backend = Agent(
        role="Backend Developer",
        goal="Write backend code",
        backstory="Python backend specialist",
        tools=tools,
        llm=llm
    )

    frontend = Agent(
        role="Frontend Developer",
        goal="Write frontend code",
        backstory="Web UI specialist",
        tools=tools,
        llm=llm
    )

    qa = Agent(
        role="QA Engineer",
        goal="Write tests",
        backstory="Automation testing specialist",
        tools=tools,
        llm=llm
    )

    task_architecture = Task(
        description=f"""
Create project folders for:

{user_request}

Required folders:
- backend/
- frontend/
- tests/

Use FolderCreateTool.
""",
        agent=architect,
        expected_output="Project folders created"
    )

    task_backend = Task(
        description="""
Write backend code as files.

Create:
- backend/main.py
- backend/routes.py
- backend/db.py
- requirements.txt

Use FileWriteTool.
""",
        agent=backend,
        context=[task_architecture],
        expected_output="Backend files written"
    )

    task_frontend = Task(
        description="""
Write frontend files.

Create:
- frontend/index.html
- frontend/app.js
- frontend/styles.css

Use FileWriteTool.
""",
        agent=frontend,
        context=[task_backend],
        expected_output="Frontend files written"
    )

    task_qa = Task(
        description="""
Write test files.

Create:
- tests/test_backend.py

Use FileWriteTool.
""",
        agent=qa,
        context=[task_frontend],
        expected_output="Test files written"
    )

    return Crew(
        agents=[architect, backend, frontend, qa],
        tasks=[task_architecture, task_backend, task_frontend, task_qa]
    )

# =========================
# BACKGROUND JOB
# =========================
def run_enhanced_crew_job(job_id: str, prompt: str):
    try:
        logger.info(f"Starting job {job_id}")

        # Placeholder LLM
        llm = None

        crew = build_web_development_crew(llm, prompt, job_id)
        result = crew.kickoff()

        with jobs_lock:
            jobs[job_id]["status"] = "completed"
            jobs[job_id]["result"] = str(result)

        logger.info(f"Job {job_id} completed")

    except Exception as e:
        logger.exception("Job failed")
        with jobs_lock:
            jobs[job_id]["status"] = "failed"
            jobs[job_id]["error"] = str(e)

# =========================
# API ENDPOINTS
# =========================
@app.post("/run")
def run(req: RunRequest):
    job_id = str(uuid.uuid4())
    prompt = req.user_request

    with jobs_lock:
        jobs[job_id] = {
            "id": job_id,
            "status": "running",
            "prompt": prompt,
            "provider": req.provider,
            "model": req.model
        }

    thread = threading.Thread(
        target=run_enhanced_crew_job,
        args=(job_id, prompt),
        daemon=True
    )
    thread.start()

    return {"job_id": job_id, "status": "running"}

@app.get("/status/{job_id}")
def status(job_id: str):
    with jobs_lock:
        return jobs.get(job_id, {"error": "job not found"})

@app.get("/health")
def health():
    return {"status": "ok"}
