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
from fastapi.middleware.cors import CORSMiddleware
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
    version="2.1.0",
    docs_url="/api/docs",
    redoc_url="/api/redoc"
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, specify your frontend domains
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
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

        # Validate provider configuration
        provider = request.provider or os.getenv("LLM_PROVIDER", "openai")
        model = request.model or os.getenv("LLM_MODEL", "gpt-4")
        
        provider_validation = llm_service.validate_provider_config(provider)
        if not provider_validation["available"]:
            raise HTTPException(
                status_code=400, 
                detail=f"Provider {provider} is not available: {provider_validation.get('error', 'Unknown error')}"
            )

        job_id = str(uuid.uuid4())
        
        # Create job entry
        with jobs_lock:
            jobs[job_id] = {
                "id": job_id,
                "status": JobStatus.QUEUED,
                "created_at": time.time(),
                "user_request": request.user_request,
                "provider": provider,
                "model": model,
                "project_id": None,
                "result": None,
                "error": None,
                "started_at": None,
                "finished_at": None,
                "progress": 0
            }

        # Start background task
        background_tasks.add_task(
            execute_coding_job,
            job_id,
            request.user_request,
            provider,
            model
        )

        return {
            "job_id": job_id,
            "status": JobStatus.QUEUED,
            "message": "Job submitted successfully",
            "provider": provider,
            "model": model
        }

    except HTTPException:
        raise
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
        "error": job.get("error"),
        "progress": job.get("progress", 0),
        "provider": job.get("provider"),
        "model": job.get("model")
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
            "project_id": job.get("project_id"),
            "provider": job.get("provider"),
            "model": job.get("model")
        }
    elif status == JobStatus.ERROR:
        return {
            "job_id": job_id,
            "status": status,
            "error": job.get("error"),
            "provider": job.get("provider"),
            "model": job.get("model")
        }
    else:
        return {
            "job_id": job_id,
            "status": status,
            "message": "Job still in progress",
            "progress": job.get("progress", 0)
        }

@app.get("/api/projects", response_model=Dict[str, Any])
async def list_projects():
    """
    List all projects
    """
    try:
        projects = project_manager.list_projects()
        return {
            "projects": [project.to_dict() for project in projects],  # FIXED: Use to_dict() instead of .dict()
            "count": len(projects)
        }
    except Exception as e:
        logger.error(f"Error listing projects: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to list projects")

@app.get("/api/projects/{project_id}", response_model=Dict[str, Any])
async def get_project_details(project_id: str):
    """
    Get detailed information about a specific project
    """
    try:
        project = project_manager.load_project(project_id)
        if not project:
            raise HTTPException(status_code=404, detail="Project not found")
        
        files = project_manager.get_project_files(project_id)
        
        return {
            "project": project.to_dict(),  # FIXED: Use to_dict() instead of .dict()
            "files": files,
            "file_count": len(files)
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting project details: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to get project details")

@app.post("/api/projects/{project_id}/build-docker")
async def build_docker_image(project_id: str, tag: str = None):
    """
    Build Docker image for a project
    """
    try:
        result = project_manager.build_docker_image(project_id, tag)
        return result
    except Exception as e:
        logger.error(f"Error building Docker image: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to build Docker image: {str(e)}")

@app.post("/api/projects/{project_id}/run-docker")
async def run_docker_container(
    project_id: str, 
    image_tag: str, 
    ports: Dict[str, str] = None
):
    """
    Run Docker container for a project
    """
    try:
        result = project_manager.run_docker_container(project_id, image_tag, ports or {})
        return result
    except Exception as e:
        logger.error(f"Error running Docker container: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to run Docker container: {str(e)}")

@app.get("/api/providers")
async def list_available_providers():
    """
    List all available LLM providers and their status
    """
    try:
        providers = ["openai", "anthropic", "google", "ollama"]
        
        provider_status = {}
        for provider in providers:
            provider_status[provider] = llm_service.validate_provider_config(provider)
        
        return {
            "providers": provider_status,
            "default_provider": os.getenv("LLM_PROVIDER", "openai"),
            "default_model": os.getenv("LLM_MODEL", "gpt-4")
        }
    except Exception as e:
        logger.error(f"Error listing providers: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to list providers")

@app.get("/api/providers/{provider_name}/models")
async def get_provider_models(provider_name: str):
    """
    Get available models for a specific provider
    """
    try:
        models = llm_service.get_available_models(provider_name)
        
        return {
            "provider": provider_name,
            "models": models,
            "available": provider_name in llm_service.available_providers
        }
    except Exception as e:
        logger.error(f"Error getting provider models: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to get provider models")

@app.post("/api/validate-provider")
async def validate_provider_config(provider: str):
    """
    Validate provider configuration and API keys
    """
    try:
        validation_result = llm_service.validate_provider_config(provider)
        return validation_result
    except Exception as e:
        logger.error(f"Error validating provider: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to validate provider")

@app.get("/api/jobs")
async def list_jobs(status: str = None, limit: int = 50):
    """
    List all jobs with optional filtering
    """
    try:
        with jobs_lock:
            job_list = list(jobs.values())
            
        if status:
            job_list = [job for job in job_list if job.get("status") == status]
            
        # Sort by creation time (newest first)
        job_list.sort(key=lambda x: x.get("created_at", 0), reverse=True)
        
        # Apply limit
        job_list = job_list[:limit]
        
        return {
            "jobs": job_list,
            "total": len(job_list),
            "filtered_by": status
        }
    except Exception as e:
        logger.error(f"Error listing jobs: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to list jobs")

@app.delete("/api/jobs/{job_id}")
async def delete_job(job_id: str):
    """
    Delete a specific job
    """
    try:
        with jobs_lock:
            if job_id in jobs:
                del jobs[job_id]
                return {"message": f"Job {job_id} deleted successfully"}
            else:
                raise HTTPException(status_code=404, detail="Job not found")
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error deleting job: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to delete job")

@app.get("/api/health")
async def health_check():
    """
    Comprehensive health check
    """
    try:
        dependencies_status = llm_service.check_dependencies()
        
        # Check if critical dependencies are available
        critical_deps = ["fastapi", "uvicorn", "crewai"]
        critical_available = all(dependencies_status["dependencies"].get(dep, False) for dep in critical_deps)
        
        health_status = "healthy" if critical_available else "unhealthy"
        
        # Check disk space for projects directory
        projects_path = "projects"
        try:
            disk_usage = os.statvfs(projects_path)
            free_space_gb = (disk_usage.f_bavail * disk_usage.f_frsize) / (1024 ** 3)
            disk_status = "healthy" if free_space_gb > 1 else "low_disk_space"  # 1GB threshold
        except:
            disk_status = "unknown"
        
        return {
            "status": health_status,
            "timestamp": time.time(),
            "version": "2.1.0",
            "dependencies": dependencies_status,
            "disk_status": disk_status,
            "active_jobs": len([job for job in jobs.values() if job.get("status") in [JobStatus.RUNNING, JobStatus.QUEUED]]),
            "total_projects": len(project_manager.list_projects()),
            "total_jobs": len(jobs)
        }
    except Exception as e:
        logger.error(f"Health check failed: {str(e)}")
        return {
            "status": "unhealthy",
            "timestamp": time.time(),
            "error": str(e)
        }

@app.get("/api/stats")
async def get_system_stats():
    """
    Get system statistics
    """
    try:
        projects = project_manager.list_projects()
        
        # Calculate various statistics
        job_stats = {}
        with jobs_lock:
            for status in [JobStatus.QUEUED, JobStatus.RUNNING, JobStatus.COMPLETED, JobStatus.ERROR]:
                job_stats[status] = len([job for job in jobs.values() if job.get("status") == status])
        
        provider_usage = {}
        with jobs_lock:
            for job in jobs.values():
                provider = job.get("provider", "unknown")
                provider_usage[provider] = provider_usage.get(provider, 0) + 1
        
        return {
            "jobs": job_stats,
            "projects": {
                "total": len(projects),
                "by_status": {}
            },
            "provider_usage": provider_usage,
            "uptime": time.time() - start_time
        }
    except Exception as e:
        logger.error(f"Error getting stats: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to get system stats")

@app.get("/", response_class=HTMLResponse)
async def serve_dashboard():
    """Serve the main dashboard"""
    return templates.TemplateResponse("index.html", {"request": {}})

@app.get("/dashboard", response_class=HTMLResponse)
async def serve_dashboard_alt():
    """Alternative route to dashboard"""
    return templates.TemplateResponse("index.html", {"request": {}})

@app.get("/api/")
async def api_root():
    """API root endpoint with links to available endpoints"""
    return {
        "message": "Autonomous AI Coder API",
        "version": "2.1.0",
        "endpoints": {
            "submit_job": "POST /api/run",
            "job_status": "GET /api/status/{job_id}",
            "job_result": "GET /api/result/{job_id}",
            "list_jobs": "GET /api/jobs",
            "create_project": "POST /api/projects/create",
            "list_projects": "GET /api/projects",
            "deploy_project": "POST /api/deploy",
            "list_providers": "GET /api/providers",
            "health_check": "GET /api/health",
            "system_stats": "GET /api/stats"
        },
        "documentation": "/api/docs"
    }

# Background task for executing coding jobs
async def execute_coding_job(job_id: str, user_request: str, provider: str, model: str):
    """
    Execute coding job in background
    """
    logger.info(f"Starting job {job_id} with provider {provider} and model {model}")
    
    try:
        # Update job status
        with jobs_lock:
            jobs[job_id]["status"] = JobStatus.RUNNING
            jobs[job_id]["started_at"] = time.time()
            jobs[job_id]["progress"] = 10

        # Initialize coding crew
        crew = CodingCrew(
            user_request=user_request,
            provider=provider,
            model=model
        )
        
        # Update progress
        with jobs_lock:
            jobs[job_id]["progress"] = 30
        
        # Execute the crew workflow
        result = await crew.execute()
        
        # Update progress
        with jobs_lock:
            jobs[job_id]["progress"] = 70
        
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
            jobs[job_id]["progress"] = 100
            
        logger.info(f"Job {job_id} completed successfully with provider {provider}")

    except Exception as e:
        logger.error(f"Job {job_id} failed: {str(e)}")
        with jobs_lock:
            jobs[job_id]["status"] = JobStatus.ERROR
            jobs[job_id]["error"] = str(e)
            jobs[job_id]["finished_at"] = time.time()
            jobs[job_id]["progress"] = 100

# Store application start time
start_time = time.time()

# Application startup event
@app.on_event("startup")
async def startup_event():
    """Initialize application on startup"""
    logger.info("Autonomous AI Coder API starting up...")
    logger.info(f"Available LLM providers: {llm_service.available_providers}")
    
    # Ensure required directories exist
    os.makedirs("projects", exist_ok=True)
    os.makedirs("logs", exist_ok=True)
    
    logger.info("Application startup completed")

@app.on_event("shutdown")
async def shutdown_event():
    """Cleanup on application shutdown"""
    logger.info("Autonomous AI Coder API shutting down...")
    
    # Any cleanup tasks can go here
    running_jobs = [job_id for job_id, job in jobs.items() if job.get("status") == JobStatus.RUNNING]
    if running_jobs:
        logger.warning(f"Shutting down with {len(running_jobs)} jobs still running")

if __name__ == "__main__":
    import uvicorn
    port = int(os.getenv("PORT", "7000"))
    debug = os.getenv("ENVIRONMENT") == "development"
    
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=port,
        reload=debug,
        log_level="info"
    )