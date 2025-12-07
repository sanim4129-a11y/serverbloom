import os
import logging
import threading
import uuid
import time
from typing import Optional, Dict, Any, List
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from dotenv import load_dotenv
from fastapi.templating import Jinja2Templates
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from crewai_tools import FileWriteTool, BaseTool


# Load environment variables
load_dotenv()

# Logging configuration
LOG_LEVEL = logging.INFO if os.getenv("VERBOSE", "false").lower() in ("true", "1", "yes") else logging.WARNING
logging.basicConfig(level=LOG_LEVEL, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger(__name__)

# Import CrewAI
try:
    from crewai import Agent, Task, Crew, Process
    from crewai_tools import FileWriterTool
    CREWAI_AVAILABLE = True
except ImportError as e:
    logger.error(f"CrewAI import failed: {e}")
    CREWAI_AVAILABLE = False

# Base project directory
BASE_PROJECT_DIR = os.path.abspath("generated_projects")
os.makedirs(BASE_PROJECT_DIR, exist_ok=True)

# ---------------------
# Tools
# ---------------------

class SafeFileWriteTool(FileWriterTool):
    """Write files safely inside a base directory"""
    def __init__(self, base_dir: str):
        super().__init__()
        self._base_dir = os.path.abspath(base_dir)

    def _sanitize_path(self, relative_path: str) -> str:
        safe_path = os.path.normpath(relative_path).lstrip("/\\")
        full_path = os.path.join(self._base_dir, safe_path)
        if not full_path.startswith(self._base_dir):
            raise ValueError("Unsafe file path detected")
        return full_path

    def run(self, file_path: str, content: str) -> str:
        full_path = self._sanitize_path(file_path)
        os.makedirs(os.path.dirname(full_path), exist_ok=True)
        with open(full_path, "w", encoding="utf-8") as f:
            f.write(content)
        return f"File written: {full_path}"

class DirectoryCreateTool(BaseTool):
    name = "DirectoryCreateTool"
    description = "Create directories for project structure"

    def run(self, path: str) -> str:
        os.makedirs(path, exist_ok=True)
        return f"Directory created: {path}"

# ---------------------
# Request Schemas
# ---------------------

class RunRequest(BaseModel):
    user_request: str
    provider: Optional[str] = None
    model: Optional[str] = None
    project_type: Optional[str] = "web_app"

class WebAppRequest(BaseModel):
    app_description: str
    frontend_framework: str = "react"
    backend_framework: str = "fastapi"
    database: str = "sqlite"
    features: List[str] = []
    project_name: str = "my_app"

# ---------------------
# FastAPI App
# ---------------------

app = FastAPI(title="Enhanced Autonomous Coding Crew API", version="2.0.0")

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# In-memory job store
jobs: Dict[str, Dict[str, Any]] = {}
jobs_lock = threading.Lock()

# Templates and static files
app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")

# ---------------------
# LLM Loader
# ---------------------

def load_llm(provider: str, model: str):
    if not CREWAI_AVAILABLE:
        raise ImportError("CrewAI is not available. Check dependencies.")

    provider = (provider or "").lower()
    model = model or "gpt-4"

    from crewai.llm import LLM

    if provider == "openai":
        return LLM(model="openai/" + model, temperature=0.2, api_key=os.getenv("OPENAI_API_KEY"))
    elif provider in ("google", "gemini"):
        return LLM(model="gemini/" + model, temperature=0.2, api_key=os.getenv("GOOGLE_API_KEY"))
    elif provider in ("anthropic", "claude"):
        return LLM(model="anthropic/" + model, temperature=0.2, api_key=os.getenv("ANTHROPIC_API_KEY"))
    else:
        logger.warning(f"Provider {provider} not fully supported, using OpenAI")
        return LLM(model="openai/gpt-4", temperature=0.2, api_key=os.getenv("OPENAI_API_KEY"))

# ---------------------
# Crew Builders
# ---------------------

def build_web_development_crew(llm, user_request: str, project_type: str = "web_app"):
    if not CREWAI_AVAILABLE:
        raise ImportError("CrewAI is not available. Check dependencies.")

    verbose_flag = os.getenv("VERBOSE", "false").lower() in ("true", "1", "yes")
    dir_tool = DirectoryCreateTool()
    file_tool = SafeFileWriteTool(base_dir=BASE_PROJECT_DIR)

    # Agents
    architect = Agent(
        role="Full Stack System Architect",
        goal="Design complete web application architecture",
        backstory="Expert in scalable modern web applications",
        llm=llm,
        tools=[dir_tool, file_tool],
        allow_delegation=False,
        verbose=verbose_flag,
        max_iter=3,
    )

    backend_developer = Agent(
        role="Senior Backend Developer",
        goal="Implement robust backend APIs and business logic",
        backstory="Specializes in production-ready backends",
        llm=llm,
        tools=[dir_tool, file_tool],
        allow_delegation=False,
        verbose=verbose_flag,
        max_iter=6,
    )

    frontend_developer = Agent(
        role="Senior Frontend Developer",
        goal="Create modern responsive UIs",
        backstory="Expert in React/Vue/JS, responsive design",
        llm=llm,
        tools=[dir_tool, file_tool],
        allow_delegation=False,
        verbose=verbose_flag,
        max_iter=6,
    )

    qa_engineer = Agent(
        role="Senior QA Engineer",
        goal="Create comprehensive test suites",
        backstory="Writes end-to-end tests, unit tests, integration tests",
        llm=llm,
        tools=[dir_tool, file_tool],
        allow_delegation=False,
        verbose=verbose_flag,
        max_iter=4,
    )

    # Tasks
    task_architecture = Task(
        description=f"Design complete {project_type} architecture based on '{user_request}'",
        agent=architect,
        expected_output="Complete system architecture document"
    )

    task_backend = Task(
        description=f"""
        Create REAL backend files on disk using tools.
        Project root: {BASE_PROJECT_DIR}
        Required: backend/main.py, backend/models.py, backend/routes.py, backend/database.py
        """,
        agent=backend_developer,
        context=[task_architecture],
        expected_output="Backend files written to disk"
    )

    task_frontend = Task(
        description=f"""
        Create REAL frontend files on disk using tools.
        Project root: {BASE_PROJECT_DIR}
        Required: frontend/index.html, frontend/app.js, frontend/style.css
        """,
        agent=frontend_developer,
        context=[task_architecture, task_backend],
        expected_output="Frontend files written to disk"
    )

    task_qa = Task(
        description=f"""
        Create REAL test files on disk using tools.
        Project root: {BASE_PROJECT_DIR}
        Required: tests/test_backend.py, tests/test_frontend.py
        """,
        agent=qa_engineer,
        context=[task_backend, task_frontend],
        expected_output="Test files written to disk"
    )

    crew = Crew(
        agents=[architect, backend_developer, frontend_developer, qa_engineer],
        tasks=[task_architecture, task_backend, task_frontend, task_qa],
        process=Process.sequential,
        verbose=verbose_flag,
    )
    return crew

def build_coding_crew(llm, user_request: str):
    if not CREWAI_AVAILABLE:
        raise ImportError("CrewAI is not available. Check dependencies.")

    verbose_flag = os.getenv("VERBOSE", "false").lower() in ("true", "1", "yes")

    architect = Agent(
        role="Software Architect",
        goal="Design a robust, efficient solution",
        backstory="Experienced architect",
        llm=llm,
        allow_delegation=False,
        verbose=verbose_flag,
        max_iter=3,
    )

    developer = Agent(
        role="Senior Python Developer",
        goal="Implement plan in clean Python code",
        backstory="Writes production-quality Python code",
        llm=llm,
        allow_delegation=False,
        verbose=verbose_flag,
        max_iter=8,
    )

    qa = Agent(
        role="QA Engineer",
        goal="Generate and run tests",
        backstory="Writes comprehensive unit tests",
        llm=llm,
        allow_delegation=False,
        verbose=verbose_flag,
        max_iter=4,
    )

    task_plan = Task(
        description=f"Analyze '{user_request}' and produce detailed implementation plan",
        agent=architect,
        expected_output="Markdown implementation plan"
    )

    task_develop = Task(
        description="Write clean Python code based on plan",
        agent=developer,
        context=[task_plan],
        expected_output="Python code implementation"
    )

    task_verify = Task(
        description="Run and validate Python code, generate test reports",
        agent=qa,
        context=[task_develop],
        expected_output="Test results and validation report"
    )

    crew = Crew(
        agents=[architect, developer, qa],
        tasks=[task_plan, task_develop, task_verify],
        process=Process.sequential,
        verbose=verbose_flag,
    )
    return crew

# ---------------------
# Job Runner
# ---------------------

def run_enhanced_crew_job(job_id: str, user_request: str, provider: str, model: str, project_type: str):
    if not CREWAI_AVAILABLE:
        with jobs_lock:
            jobs[job_id]["status"] = "error"
            jobs[job_id]["error"] = "CrewAI not available"
        return

    logger.info(f"Job {job_id} starting: {project_type}")
    with jobs_lock:
        jobs[job_id]["status"] = "running"
        jobs[job_id]["started_at"] = time.time()

    try:
        llm = load_llm(provider, model)
        project_root = os.path.join(BASE_PROJECT_DIR, f"project_{job_id}")
        os.makedirs(project_root, exist_ok=True)
        with jobs_lock:
            jobs[job_id]["project_path"] = project_root

        if project_type == "web_app":
            crew = build_web_development_crew(llm, user_request, project_type)
        else:
            crew = build_coding_crew(llm, user_request)

        result = crew.kickoff()

        with jobs_lock:
            jobs[job_id]["status"] = "completed"
            jobs[job_id]["result"] = str(result)
            jobs[job_id]["finished_at"] = time.time()
        logger.info(f"Job {job_id} completed")

    except Exception as e:
        logger.exception(f"Job {job_id} failed")
        with jobs_lock:
            jobs[job_id]["status"] = "error"
            jobs[job_id]["error"] = str(e)
            jobs[job_id]["finished_at"] = time.time()

# ---------------------
# API Endpoints
# ---------------------

@app.post("/run", status_code=202)
def submit_job(req: RunRequest):
    if not CREWAI_AVAILABLE:
        raise HTTPException(status_code=500, detail="CrewAI not available")
    if not req.user_request or not req.user_request.strip():
        raise HTTPException(status_code=400, detail="user_request is required")

    provider = (req.provider or os.getenv("LLM_PROVIDER", "openai")).lower()
    model = req.model or os.getenv("LLM_MODEL", "gpt-4")
    project_type = req.project_type or "web_app"

    job_id = str(uuid.uuid4())
    with jobs_lock:
        jobs[job_id] = {
            "id": job_id,
            "status": "queued",
            "created_at": time.time(),
            "user_request": req.user_request,
            "provider": provider,
            "model": model,
            "project_type": project_type,
        }

    thread = threading.Thread(
        target=run_enhanced_crew_job,
        args=(job_id, req.user_request, provider, model, project_type),
        daemon=True
    )
    thread.start()
    return {"job_id": job_id, "status": "queued", "project_type": project_type}

@app.post("/generate-webapp", status_code=202)
def generate_web_application(req: WebAppRequest):
    if not CREWAI_AVAILABLE:
        raise HTTPException(status_code=500, detail="CrewAI not available")

    job_id = str(uuid.uuid4())
    user_request = f"""
    Create a complete {req.frontend_framework} frontend and {req.backend_framework} backend application.
    Description: {req.app_description}
    Database: {req.database}, Features: {', '.join(req.features)}
    Project Name: {req.project_name}
    """

    with jobs_lock:
        jobs[job_id] = {
            "id": job_id,
            "status": "queued",
            "created_at": time.time(),
            "user_request": user_request,
            "provider": os.getenv("LLM_PROVIDER", "openai"),
            "model": os.getenv("LLM_MODEL", "gpt-4"),
            "project_type": "web_app",
            "webapp_request": req.dict()
        }

    thread = threading.Thread(
        target=run_enhanced_crew_job,
        args=(job_id, user_request, "openai", "gpt-4", "web_app"),
        daemon=True
    )
    thread.start()
    return {"job_id": job_id, "status": "queued", "project_name": req.project_name}

@app.get("/status/{job_id}")
def get_status(job_id: str):
    with jobs_lock:
        job = jobs.get(job_id)
        if not job:
            raise HTTPException(status_code=404, detail="job not found")
        return {
            "job_id": job_id,
            "status": job.get("status"),
            "project_type": job.get("project_type"),
            "created_at": job.get("created_at"),
            "started_at": job.get("started_at"),
            "finished_at": job.get("finished_at"),
            "error": job.get("error"),
        }

@app.get("/result/{job_id}")
def get_result(job_id: str):
    with jobs_lock:
        job = jobs.get(job_id)
        if not job:
            raise HTTPException(status_code=404, detail="job not found")
        if job.get("status") == "completed":
            return {
                "job_id": job_id,
                "result": job.get("result"),
                "project_type": job.get("project_type"),
                "project_path": job.get("project_path"),
            }
        if job.get("status") == "error":
            return {"job_id": job_id, "error": job.get("error")}
        return {"job_id": job_id, "status": job.get("status")}

@app.get("/projects")
def list_projects():
    with jobs_lock:
        project_list = [
            {"id": job["id"], "project_type": job.get("project_type"), "status": job["status"]}
            for job in jobs.values()
            if job.get("project_type") == "web_app"
        ]
    return {"projects": project_list}

@app.get("/")
def root():
    status = "ready" if CREWAI_AVAILABLE else "dependencies_missing"
    return {
        "status": status,
        "version": "2.0.0",
        "info": "Enhanced Autonomous Coding Crew API - Now with web application generation",
        "endpoints": {
            "original": "POST /run",
            "webapp": "POST /generate-webapp",
            "projects": "GET /projects"
        }
    }

@app.get("/dashboard", response_class=HTMLResponse)
async def serve_frontend():
    return templates.TemplateResponse("index.html", {"request": {}})

@app.get("/health")
def health_check():
    status = "healthy" if CREWAI_AVAILABLE else "unhealthy_dependencies"
    return {
        "status": status,
        "timestamp": time.time(),
        "crewai_available": CREWAI_AVAILABLE,
        "version": "2.0.0"
    }

@app.get("/dependencies")
def check_dependencies():
    dependencies = {
        "fastapi": False,
        "uvicorn": False,
        "crewai": False,
        "langchain_openai": False,
        "langchain_google_genai": False,
        "langchain_anthropic": False,
        "openai": False,
        "python_dotenv": False
    }

    for dep in dependencies:
        try:
            __import__(dep.replace('-', '_'))
            dependencies[dep] = True
        except ImportError:
            pass

    all_available = all(dependencies.values())
    return {"dependencies": dependencies, "all_available": all_available, "crewai_available": CREWAI_AVAILABLE}

# ---------------------
# Entry Point
# ---------------------

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=7000)
