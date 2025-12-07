# app/main.py
import os
import logging
import threading
import uuid
import time
from typing import Optional, Dict, Any
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from dotenv import load_dotenv

# Load env file
load_dotenv()

# Logging
LOG_LEVEL = logging.INFO if os.getenv("VERBOSE", "false").lower() in ("true", "1", "yes") else logging.WARNING
logging.basicConfig(level=LOG_LEVEL, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)

# Import CrewAI (will fail gracefully if not available)
try:
    from crewai import Agent, Task, Crew, Process
    CREWAI_AVAILABLE = True
except ImportError as e:
    logger.error(f"CrewAI import failed: {e}")
    CREWAI_AVAILABLE = False

# Request schema
class RunRequest(BaseModel):
    user_request: str
    provider: Optional[str] = None
    model: Optional[str] = None

app = FastAPI(title="Autonomous Coding Crew API")

# Simple in-memory job store
jobs: Dict[str, Dict[str, Any]] = {}
jobs_lock = threading.Lock()


def load_llm(provider: str, model: str):
    """
    Create a LangChain-compatible LLM instance.
    """
    if not CREWAI_AVAILABLE:
        raise ImportError("CrewAI is not available. Check dependencies.")
        
    provider = (provider or "").lower()
    
    if provider == "openai":
        from langchain_openai import ChatOpenAI
        return ChatOpenAI(model=model, temperature=0.2)
    
    # Fallback to OpenAI for any provider
    logger.warning(f"Provider {provider} not fully supported, using OpenAI")
    from langchain_openai import ChatOpenAI
    return ChatOpenAI(model=model or "gpt-4", temperature=0.2)


def build_coding_crew(llm, user_request: str):
    """
    Build Crew with three agents
    """
    if not CREWAI_AVAILABLE:
        raise ImportError("CrewAI is not available. Check dependencies.")
        
    verbose_flag = os.getenv("VERBOSE", "false").lower() in ("true", "1", "yes")

    architect = Agent(
        role="Software Architect",
        goal="Design a robust, efficient, and scalable solution.",
        backstory="Experienced architect who writes clear implementation plans.",
        llm=llm,
        allow_code_execution=False,
        verbose=verbose_flag,
        max_iter=3,
    )

    developer = Agent(
        role="Senior Python Developer",
        goal="Implement the plan in clean, tested Python.",
        backstory="Writes production-quality Python code.",
        llm=llm,
        allow_code_execution=True,
        verbose=verbose_flag,
        max_iter=8,
    )

    qa = Agent(
        role="QA Engineer",
        goal="Generate and run tests, validate behavior.",
        backstory="Writes comprehensive unit tests.",
        llm=llm,
        allow_code_execution=True,
        verbose=verbose_flag,
        max_iter=4,
    )

    task_plan = Task(
        description=f"Analyze: '{user_request}'. Produce a detailed Design and Implementation Plan.",
        agent=architect,
        expected_output="Markdown plan",
    )

    task_develop = Task(
        description="Based on the Plan, write a single Python file with full implementation.",
        agent=developer,
        context=[task_plan],
        expected_output="Python code block",
    )

    task_verify = Task(
        description="Run and validate the Python code. Create and run unit tests.",
        agent=qa,
        context=[task_develop],
        expected_output="Verified report",
    )

    crew = Crew(
        agents=[architect, developer, qa],
        tasks=[task_plan, task_develop, task_verify],
        process=Process.sequential,
        verbose=verbose_flag,
    )
    return crew


def run_crew_job(job_id: str, user_request: str, provider: str, model: str):
    """
    Run the crew job in background thread
    """
    if not CREWAI_AVAILABLE:
        with jobs_lock:
            jobs[job_id]["status"] = "error"
            jobs[job_id]["error"] = "CrewAI not available. Check dependencies."
        return

    logger.info("Job %s starting", job_id)
    with jobs_lock:
        jobs[job_id]["status"] = "running"
        jobs[job_id]["started_at"] = time.time()

    try:
        llm = load_llm(provider, model)
        crew = build_coding_crew(llm, user_request)
        result = crew.kickoff()
        out = str(result)
        with jobs_lock:
            jobs[job_id]["status"] = "completed"
            jobs[job_id]["result"] = out
            jobs[job_id]["finished_at"] = time.time()
        logger.info("Job %s completed", job_id)

    except Exception as e:
        logger.exception("Job %s failed", job_id)
        with jobs_lock:
            jobs[job_id]["status"] = "error"
            jobs[job_id]["error"] = f"Error: {str(e)}"
            jobs[job_id]["finished_at"] = time.time()


@app.post("/run", status_code=202)
def submit_job(req: RunRequest):
    if not CREWAI_AVAILABLE:
        raise HTTPException(status_code=500, detail="CrewAI not available. Check dependencies.")
        
    if not req.user_request or not req.user_request.strip():
        raise HTTPException(status_code=400, detail="user_request is required")

    provider = (req.provider or os.getenv("LLM_PROVIDER", "openai")).lower()
    model = req.model or os.getenv("LLM_MODEL", "gpt-4")

    job_id = str(uuid.uuid4())
    with jobs_lock:
        jobs[job_id] = {
            "id": job_id,
            "status": "queued",
            "created_at": time.time(),
            "user_request": req.user_request,
            "provider": provider,
            "model": model,
        }

    thread = threading.Thread(
        target=run_crew_job, 
        args=(job_id, req.user_request, provider, model), 
        daemon=True
    )
    thread.start()

    return {"job_id": job_id, "status": "queued"}


@app.get("/status/{job_id}")
def get_status(job_id: str):
    with jobs_lock:
        job = jobs.get(job_id)
        if not job:
            raise HTTPException(status_code=404, detail="job not found")
        return {
            "job_id": job_id,
            "status": job.get("status"),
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
            return {"job_id": job_id, "result": job.get("result")}
        if job.get("status") == "error":
            return {"job_id": job_id, "error": job.get("error")}
        return {"job_id": job_id, "status": job.get("status")}


@app.get("/")
def root():
    status = "ready" if CREWAI_AVAILABLE else "dependencies_missing"
    return {"status": status, "info": "POST /run with JSON {user_request, provider?, model?}"}


@app.get("/health")
def health_check():
    status = "healthy" if CREWAI_AVAILABLE else "unhealthy_dependencies"
    return {"status": status, "timestamp": time.time(), "crewai_available": CREWAI_AVAILABLE}


@app.get("/dependencies")
def check_dependencies():
    """Check if all required dependencies are available"""
    dependencies = {
        "fastapi": False,
        "uvicorn": False,
        "crewai": False,
        "langchain_openai": False,
        "openai": False,
        "python_dotenv": False
    }
    
    try:
        import fastapi
        dependencies["fastapi"] = True
    except ImportError:
        pass
        
    try:
        import uvicorn
        dependencies["uvicorn"] = True
    except ImportError:
        pass
        
    try:
        import crewai
        dependencies["crewai"] = True
    except ImportError:
        pass
        
    try:
        import langchain_openai
        dependencies["langchain_openai"] = True
    except ImportError:
        pass
        
    try:
        import openai
        dependencies["openai"] = True
    except ImportError:
        pass
        
    try:
        import dotenv
        dependencies["python_dotenv"] = True
    except ImportError:
        pass
    
    all_available = all(dependencies.values())
    return {
        "dependencies": dependencies,
        "all_available": all_available,
        "crewai_available": CREWAI_AVAILABLE
    }
