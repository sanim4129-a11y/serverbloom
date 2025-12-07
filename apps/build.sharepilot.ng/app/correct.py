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
    provider: Optional[str] = "google"
    model: Optional[str] = "gemini-2.5-flash"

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
# DUMMY LLM FALLBACK
# =========================
class DummyLLM:
    """Fallback LLM when no provider is configured"""
    def __init__(self):
        self.model = "dummy"
    
    def call(self, *args, **kwargs):
        return "Dummy LLM response - no actual LLM configured"
    
    def __getattr__(self, name):
        # Handle any missing methods
        return lambda *args, **kwargs: f"Dummy LLM: {name} called"

# =========================
# LLM PROVIDER CONFIGURATION
# =========================
def load_llm(provider: str, model: str):
    try:
        from crewai.llm import LLM
        CREWAI_AVAILABLE = True
    except ImportError:
        logger.warning("CrewAI not available, using DummyLLM")
        return DummyLLM()
    
    provider = (provider or "").lower().strip()
    model = model or "gpt-4"
    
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
    
    logger.warning(f"Unknown provider: {provider}, using DummyLLM")
    return DummyLLM()  # Fallback

# =========================
# CREW BUILDER
# =========================
def build_web_development_crew(user_request: str, job_id: str, provider: str, model: str) -> Crew:
    """Build web development crew with proper LLM configuration"""
    
    # Load LLM with provided parameters
    llm = load_llm(provider, model)
    
    tools = [
        FileWriteTool(job_id=job_id),
        FolderCreateTool(job_id=job_id)
    ]

    architect = Agent(
        role="Software Architect",
        goal="Design project folder structure and overall architecture",
        backstory="Expert system architect with 15 years experience designing scalable web applications",
        tools=tools,
        llm=llm,
        verbose=True
    )

    backend = Agent(
        role="Backend Developer",
        goal="Write clean, efficient backend code with proper error handling",
        backstory="Senior Python backend specialist with expertise in FastAPI, Django and database design",
        tools=tools,
        llm=llm,
        verbose=True
    )

    frontend = Agent(
        role="Frontend Developer",
        goal="Create responsive and modern frontend interfaces",
        backstory="Web UI specialist with expertise in HTML5, CSS3, JavaScript and modern frameworks",
        tools=tools,
        llm=llm,
        verbose=True
    )

    qa = Agent(
        role="QA Engineer",
        goal="Write comprehensive tests and ensure code quality",
        backstory="Automation testing specialist with focus on test-driven development and CI/CD",
        tools=tools,
        llm=llm,
        verbose=True
    )

    task_architecture = Task(
        description=f"""
Create project folder structure for: {user_request}

Required folders:
- backend/ (for server-side code)
- frontend/ (for client-side code)
- tests/ (for test files)
- docs/ (for documentation)
- config/ (for configuration files)

Use FolderCreateTool to create these directories.
Ensure the structure is organized and follows best practices.
""",
        agent=architect,
        expected_output="Complete project folder structure created with all necessary directories"
    )

    task_backend = Task(
        description=f"""
Write backend code for: {user_request}

Create the following files:
- backend/main.py (FastAPI application entry point)
- backend/routes.py (API routes and endpoints)
- backend/db.py (database connection and models)
- backend/config.py (configuration settings)
- requirements.txt (Python dependencies)

Ensure the code is:
- Well documented with docstrings
- Includes proper error handling
- Follows Python best practices
- Includes necessary imports

Use FileWriteTool to create these files.
""",
        agent=backend,
        context=[task_architecture],
        expected_output="Complete backend codebase with all necessary files and proper implementation"
    )

    task_frontend = Task(
        description=f"""
Write frontend files for: {user_request}

Create the following files:
- frontend/index.html (main HTML file with proper structure)
- frontend/app.js (JavaScript application logic)
- frontend/styles.css (CSS styling with responsive design)
- frontend/package.json (if needed for dependencies)

Ensure the frontend is:
- Responsive and mobile-friendly
- Clean and modern design
- Well structured and commented
- Accessible and follows web standards

Use FileWriteTool to create these files.
""",
        agent=frontend,
        context=[task_backend],
        expected_output="Complete frontend codebase with HTML, CSS, and JavaScript files"
    )

    task_qa = Task(
        description=f"""
Write test files for: {user_request}

Create the following test files:
- tests/test_backend.py (backend API tests)
- tests/test_frontend.py (frontend functionality tests)
- tests/conftest.py (test configuration if needed)
- tests/__init__.py (package initialization)

Ensure tests cover:
- API endpoints and responses
- Error cases and edge cases
- Database operations
- Frontend functionality

Use FileWriteTool to create these files.
""",
        agent=qa,
        context=[task_frontend],
        expected_output="Comprehensive test suite covering backend and frontend functionality"
    )

    return Crew(
        agents=[architect, backend, frontend, qa],
        tasks=[task_architecture, task_backend, task_frontend, task_qa],
        verbose=True
    )

# =========================
# BACKGROUND JOB
# =========================
def run_enhanced_crew_job(job_id: str, prompt: str, provider: str, model: str):
    try:
        logger.info(f"Starting job {job_id} with provider: {provider}, model: {model}")

        # Build crew with proper parameters
        crew = build_web_development_crew(prompt, job_id, provider, model)
        
        # Execute the crew
        result = crew.kickoff()

        with jobs_lock:
            jobs[job_id]["status"] = "completed"
            jobs[job_id]["result"] = str(result)

        logger.info(f"Job {job_id} completed successfully")

    except Exception as e:
        logger.exception(f"Job {job_id} failed with error: {str(e)}")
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
    provider = req.provider or "openai"
    model = req.model or "gpt-4"

    with jobs_lock:
        jobs[job_id] = {
            "id": job_id,
            "status": "running",
            "prompt": prompt,
            "provider": provider,
            "model": model
        }

    thread = threading.Thread(
        target=run_enhanced_crew_job,
        args=(job_id, prompt, provider, model),
        daemon=True
    )
    thread.start()

    return {
        "job_id": job_id, 
        "status": "running",
        "provider": provider,
        "model": model
    }

@app.get("/status/{job_id}")
def status(job_id: str):
    with jobs_lock:
        job = jobs.get(job_id, {"error": "job not found"})
        return job

@app.get("/jobs")
def list_jobs():
    with jobs_lock:
        return {
            "total_jobs": len(jobs),
            "jobs": list(jobs.keys())
        }

@app.get("/health")
def health():
    return {"status": "ok", "service": "enhanced_coding_crew"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=7000)