import os
import logging
import threading
import uuid
import time
from typing import Optional, Dict, Any, List
from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.responses import HTMLResponse, JSONResponse
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Import internal modules
from app.core.agents import CodingCrew
from app.core.project_manager import ProjectManager
from app.core.deployment import DeploymentManager
from app.models.schemas import (
    RunRequest, 
    ProjectRequest, 
    DeploymentRequest,
    JobStatus
)
from app.utils.logger import setup_logging
from app.services.llm_service import LLMService

# Setup logging
logger = setup_logging()

app = FastAPI(
    title="Autonomous AI Coder",
    description="Professional autonomous coding system with full project lifecycle management",
    version="2.0.0"
)

# Mount static files and templates
app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")

# Global instances
project_manager = ProjectManager()
deployment_manager = DeploymentManager()
llm_service = LLMService()

# In-memory job store (in production, use Redis or database)
jobs: Dict[str, Dict[str, Any]] = {}
jobs_lock = threading.Lock()

@app.post("/api/run", response_model=Dict[str, Any], status_code=202)
async def submit_coding_job(request: RunRequest, background_tasks: BackgroundTasks):
    """
    Submit a new coding job to the autonomous AI crew
    """
    try:
        if not request.user_request or not request.user_request.strip():
            raise HTTPException(status_code=400, detail="User request is required")

        job_id = str(uuid.uuid4())
        
        # Create job entry
        with jobs_lock:
            jobs[job_id] = {
                "id": job_id,
                "status": JobStatus.QUEUED,
                "created_at": time.time(),
                "user_request": request.user_request,
                "provider": request.provider or os.getenv("LLM_PROVIDER", "openai"),
                "model": request.model or os.getenv("LLM_MODEL", "gpt-4"),
                "project_id": None,
                "result": None,
                "error": None,
                "started_at": None,
                "finished_at": None
            }

        # Start background task
        background_tasks.add_task(
            execute_coding_job,
            job_id,
            request.user_request,
            request.provider,
            request.model
        )

        return {
            "job_id": job_id,
            "status": JobStatus.QUEUED,
            "message": "Job submitted successfully"
        }

    except Exception as e:
        logger.error(f"Error submitting job: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")

@app.post("/api/projects/create", response_model=Dict[str, Any])
async def create_project(request: ProjectRequest):
    """
    Create a new project with structured organization
    """
    try:
        project = project_manager.create_project(
            name=request.name,
            description=request.description,
            requirements=request.requirements
        )
        
        return {
            "project_id": project.project_id,
            "name": project.name,
            "status": project.status,
            "created_at": project.created_at,
            "message": "Project created successfully"
        }
        
    except Exception as e:
        logger.error(f"Error creating project: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Project creation failed: {str(e)}")

@app.post("/api/deploy", response_model=Dict[str, Any])
async def deploy_project(request: DeploymentRequest):
    """
    Deploy project to remote server via FTP
    """
    try:
        result = deployment_manager.deploy_project(
            project_id=request.project_id,
            ftp_config=request.ftp_config
        )
        
        return {
            "deployment_id": result.deployment_id,
            "status": result.status,
            "message": result.message,
            "logs": result.logs
        }
        
    except Exception as e:
        logger.error(f"Deployment failed: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Deployment failed: {str(e)}")

@app.get("/api/status/{job_id}", response_model=Dict[str, Any])
async def get_job_status(job_id: str):
    """
    Get status of a specific job
    """
    with jobs_lock:
        job = jobs.get(job_id)
        
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    
    return {
        "job_id": job_id,
        "status": job.get("status"),
        "created_at": job.get("created_at"),
        "started_at": job.get("started_at"),
        "finished_at": job.get("finished_at"),
        "project_id": job.get("project_id"),
        "error": job.get("error")
    }

@app.get("/api/result/{job_id}", response_model=Dict[str, Any])
async def get_job_result(job_id: str):
    """
    Get result of a completed job
    """
    with jobs_lock:
        job = jobs.get(job_id)
        
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    
    status = job.get("status")
    if status == JobStatus.COMPLETED:
        return {
            "job_id": job_id,
            "status": status,
            "result": job.get("result"),
            "project_id": job.get("project_id")
        }
    elif status == JobStatus.ERROR:
        return {
            "job_id": job_id,
            "status": status,
            "error": job.get("error")
        }
    else:
        return {
            "job_id": job_id,
            "status": status,
            "message": "Job still in progress"
        }

@app.get("/api/projects", response_model=Dict[str, Any])
async def list_projects():
    """
    List all projects
    """
    try:
        projects = project_manager.list_projects()
        return {
            "projects": [project.dict() for project in projects],
            "count": len(projects)
        }
    except Exception as e:
        logger.error(f"Error listing projects: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to list projects")

@app.get("/api/health")
async def health_check():
    """
    Comprehensive health check
    """
    dependencies_status = llm_service.check_dependencies()
    
    health_status = "healthy" if dependencies_status.get("all_available", False) else "unhealthy"
    
    return {
        "status": health_status,
        "timestamp": time.time(),
        "dependencies": dependencies_status,
        "active_jobs": len([job for job in jobs.values() if job.get("status") in [JobStatus.RUNNING, JobStatus.QUEUED]]),
        "total_projects": len(project_manager.list_projects())
    }

@app.get("/", response_class=HTMLResponse)
async def serve_dashboard():
    """Serve the main dashboard"""
    return templates.TemplateResponse("index.html", {"request": {}})

@app.get("/dashboard", response_class=HTMLResponse)
async def serve_dashboard_alt():
    """Alternative route to dashboard"""
    return templates.TemplateResponse("index.html", {"request": {}})

async def execute_coding_job(job_id: str, user_request: str, provider: str, model: str):
    """
    Execute coding job in background
    """
    logger.info(f"Starting job {job_id}")
    
    try:
        # Update job status
        with jobs_lock:
            jobs[job_id]["status"] = JobStatus.RUNNING
            jobs[job_id]["started_at"] = time.time()

        # Initialize coding crew
        crew = CodingCrew(
            user_request=user_request,
            provider=provider,
            model=model
        )
        
        # Execute the crew workflow
        result = await crew.execute()
        
        # Create project structure
        project = project_manager.create_project_from_result(
            name=f"project_{job_id[:8]}",
            description=user_request,
            result=result
        )
        
        # Update job with results
        with jobs_lock:
            jobs[job_id]["status"] = JobStatus.COMPLETED
            jobs[job_id]["result"] = result
            jobs[job_id]["project_id"] = project.project_id
            jobs[job_id]["finished_at"] = time.time()
            
        logger.info(f"Job {job_id} completed successfully")

    except Exception as e:
        logger.error(f"Job {job_id} failed: {str(e)}")
        with jobs_lock:
            jobs[job_id]["status"] = JobStatus.ERROR
            jobs[job_id]["error"] = str(e)
            jobs[job_id]["finished_at"] = time.time()

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=8000,
        reload=True
    )