import os
import logging
import threading
import uuid
import time
import json
import shutil
from typing import Optional, Dict, Any, List
from pathlib import Path
from fastapi import FastAPI, HTTPException, BackgroundTasks
from pydantic import BaseModel, Field
from dotenv import load_dotenv
from fastapi.templating import Jinja2Templates
from fastapi.responses import HTMLResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
import zipfile

# Load env file
load_dotenv()

# Enhanced logging
LOG_LEVEL = logging.INFO if os.getenv("VERBOSE", "false").lower() in ("true", "1", "yes") else logging.WARNING
logging.basicConfig(level=LOG_LEVEL, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger(__name__)

# Import CrewAI
try:
    from crewai import Agent, Task, Crew, Process
    from crewai.tools import BaseTool
    CREWAI_AVAILABLE = True
except ImportError as e:
    logger.error(f"CrewAI import failed: {e}")
    CREWAI_AVAILABLE = False

# =========================
# RATE LIMITING CONFIGURATION
# =========================
class RateLimiter:
    def __init__(self):
        self.lock = threading.Lock()
        self.last_request_time = 0
        self.request_count = 0
        self.reset_time = time.time() + 60  # Start with 1 minute window
        
    def wait_if_needed(self, provider: str, model: str):
        """Wait if we're approaching rate limits, especially for Google Gemini free tier"""
        if provider.lower() not in ['google', 'gemini']:
            return  # Only apply strict rate limiting for Gemini free tier
            
        with self.lock:
            current_time = time.time()
            
            # Reset counter if we're in a new minute
            if current_time >= self.reset_time:
                self.request_count = 0
                self.reset_time = current_time + 60
                logger.info("Rate limit counter reset")
            
            # For Gemini free tier: max 10 requests per minute
            # With 12-second delays, we'll only make ~5 requests per minute (well under 10)
            if self.request_count >= 4:  # Slow down when approaching limit
                wait_time = self.reset_time - current_time
                if wait_time > 0:
                    logger.warning(f"Approaching Gemini rate limit. Waiting {wait_time:.2f}s")
                    time.sleep(wait_time + 5)  # Extra buffer
                    self.request_count = 0
                    self.reset_time = time.time() + 60
                else:
                    self.request_count = 0
                    self.reset_time = time.time() + 60
            
            # Add 12-second delay between requests to stay well within limits
            time_since_last = current_time - self.last_request_time
            min_delay = 12.0  # 12 seconds between requests = ~5 requests per minute
            
            if time_since_last < min_delay:
                sleep_time = min_delay - time_since_last
                logger.info(f"Rate limiting: waiting {sleep_time:.2f}s between requests (total delay: 12s)")
                time.sleep(sleep_time)
            
            self.last_request_time = time.time()
            self.request_count += 1
            logger.info(f"Request count this minute: {self.request_count}/10 (Gemini free tier limit)")

# Global rate limiter instance
rate_limiter = RateLimiter()

# Request schemas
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
    model: Optional[str] = "gemini-2.5-flash"
    provider: Optional[str] = "google"
    project_name: str = "my_app"

class ProjectDownloadRequest(BaseModel):
    job_id: str

app = FastAPI(title="Autonomous WebApp Development Platform", version="3.0.0")

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Project configuration
BASE_PROJECTS_DIR = Path("./generated_projects")
BASE_PROJECTS_DIR.mkdir(exist_ok=True)

# Enhanced in-memory job store
jobs: Dict[str, Dict[str, Any]] = {}
jobs_lock = threading.Lock()

# Mount static files and templates
app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")

# =========================
# FILE SYSTEM TOOLS
# =========================
class FileWriteTool(BaseTool):
    name: str = "FileWriteTool"
    description: str = "Write files to the project directory with proper content."
    job_id: str = Field(..., description="Job ID for file writes")

    def _run(self, file_path: str, content: str) -> str:
        """Write content to a file in the project directory"""
        try:
            project_dir = BASE_PROJECTS_DIR / self.job_id
            project_dir.mkdir(parents=True, exist_ok=True)
            
            full_path = project_dir / file_path
            full_path.parent.mkdir(parents=True, exist_ok=True)
            
            with open(full_path, "w", encoding="utf-8") as f:
                f.write(content)
            
            logger.info(f"Successfully wrote file: {file_path}")
            return f"Successfully created file: {file_path}"
        except Exception as e:
            logger.error(f"Error writing file {file_path}: {e}")
            return f"Error writing file {file_path}: {str(e)}"

class FolderCreateTool(BaseTool):
    name: str = "FolderCreateTool"
    description: str = "Create folders in the project directory."
    job_id: str = Field(..., description="Job ID for folder creation")

    def _run(self, folder_path: str) -> str:
        """Create folder structure in project directory"""
        try:
            project_dir = BASE_PROJECTS_DIR / self.job_id
            full_path = project_dir / folder_path
            full_path.mkdir(parents=True, exist_ok=True)
            
            logger.info(f"Successfully created folder: {folder_path}")
            return f"Successfully created folder: {folder_path}"
        except Exception as e:
            logger.error(f"Error creating folder {folder_path}: {e}")
            return f"Error creating folder {folder_path}: {str(e)}"

class ProjectStructureTool(BaseTool):
    name: str = "ProjectStructureTool"
    description: str = "Create standard project structure for web applications."
    job_id: str = Field(..., description="Job ID for project structure")

    def _run(self, project_type: str = "fullstack") -> str:
        """Create standard project structure"""
        try:
            folders = [
                "backend",
                "backend/routes",
                "backend/models",
                "backend/utils",
                "backend/config",
                "frontend",
                "frontend/src",
                "frontend/src/components",
                "frontend/src/pages",
                "frontend/src/styles",
                "frontend/public",
                "tests",
                "tests/backend",
                "tests/frontend",
                "docs",
                "config",
                "scripts",
                "static",
                "templates"
            ]
            
            folder_tool = FolderCreateTool(job_id=self.job_id)
            results = []
            for folder in folders:
                results.append(folder_tool._run(folder))
            
            # Create essential files
            file_tool = FileWriteTool(job_id=self.job_id)
            file_tool._run("README.md", "# Project README\n\nGenerated by Autonomous WebApp Platform")
            file_tool._run("requirements.txt", "# Python dependencies\nfastapi\nuvicorn\nsqlalchemy\n")
            file_tool._run(".gitignore", "__pycache__/\n*.pyc\n.env\n*.db\n")
            
            return "Project structure created successfully: " + ", ".join(results)
        except Exception as e:
            return f"Error creating project structure: {str(e)}"

# =========================
# LLM PROVIDER CONFIGURATION WITH RATE LIMITING
# =========================
def load_llm(provider: str, model: str):
    """Create a CrewAI-compatible LLM instance with rate limiting."""
    if not CREWAI_AVAILABLE:
        raise ImportError("CrewAI is not available. Check dependencies.")
        
    provider = (provider or "").lower()
    model = model or "gpt-4"
    
    from crewai.llm import LLM
    
    # Apply rate limiting before making any API calls
    rate_limiter.wait_if_needed(provider, model)
    
    if provider == "openai":
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key:
            raise ValueError("OPENAI_API_KEY environment variable is required")
        return LLM(
            model="openai/" + model,
            temperature=0.2,
            api_key=api_key
        )
    elif provider == "google" or provider == "gemini":
        api_key = os.getenv("GOOGLE_API_KEY")
        if not api_key:
            raise ValueError("GOOGLE_API_KEY environment variable is required")
        
        # Additional safety check for Gemini free tier
        if "gemini" in model.lower() and "flash" in model.lower():
            logger.warning("Using Gemini Flash model - applying strict rate limiting (12s delays)")
        
        return LLM(
            model="gemini/" + model,
            temperature=0.2,
            api_key=api_key
        )
    elif provider == "anthropic" or provider == "claude":
        api_key = os.getenv("ANTHROPIC_API_KEY")
        if not api_key:
            raise ValueError("ANTHROPIC_API_KEY environment variable is required")
        return LLM(
            model="anthropic/" + model,
            temperature=0.2,
            api_key=api_key
        )
    else:
        # Fallback to OpenAI
        logger.warning(f"Provider {provider} not fully supported, using OpenAI")
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key:
            raise ValueError("OPENAI_API_KEY environment variable is required for fallback")
        return LLM(
            model="openai/gpt-4",
            temperature=0.2,
            api_key=api_key
        )

# =========================
# ENHANCED CREW BUILDERS WITH BATCH PROCESSING
# =========================
def build_web_development_crew(llm, user_request: str, job_id: str, project_type: str = "web_app"):
    """Build enhanced Crew with specialized agents and file system tools."""
    if not CREWAI_AVAILABLE:
        raise ImportError("CrewAI is not available. Check dependencies.")
        
    verbose_flag = os.getenv("VERBOSE", "false").lower() in ("true", "1", "yes")

    # Initialize tools
    file_tool = FileWriteTool(job_id=job_id)
    folder_tool = FolderCreateTool(job_id=job_id)
    structure_tool = ProjectStructureTool(job_id=job_id)

    # Enhanced agents for web development with reduced iterations
    architect = Agent(
        role="Full Stack System Architect",
        goal="Design complete web application architecture and create project structure",
        backstory="""Expert in designing scalable web applications with modern frameworks. 
        Creates comprehensive system designs including API structure, database schema, 
        frontend components, and deployment configuration. Specializes in creating 
        production-ready project structures.""",
        llm=llm,
        tools=[folder_tool, structure_tool],
        allow_delegation=False,
        verbose=verbose_flag,
        max_iter=2,  # Reduced from 3 to minimize API calls
    )

    backend_developer = Agent(
        role="Senior Backend Developer",
        goal="Implement robust backend APIs and business logic with proper error handling",
        backstory="""Specializes in creating production-ready backend systems with proper 
        error handling, authentication, database integration, and API documentation.
        Writes clean, maintainable code following best practices.""",
        llm=llm,
        tools=[file_tool],
        allow_delegation=False,
        verbose=verbose_flag,
        max_iter=3,  # Reduced from 6 to minimize API calls
    )

    frontend_developer = Agent(
        role="Senior Frontend Developer",
        goal="Create modern, responsive user interfaces with excellent user experience",
        backstory="""Expert in building interactive web interfaces with modern frameworks 
        like React, Vue, or vanilla JavaScript. Focuses on user experience, responsive 
        design, and component architecture. Creates production-ready frontend code.""",
        llm=llm,
        tools=[file_tool],
        allow_delegation=False,
        verbose=verbose_flag,
        max_iter=3,  # Reduced from 6 to minimize API calls
    )

    qa_engineer = Agent(
        role="Senior QA Engineer",
        goal="Create comprehensive test suites and validate entire application functionality",
        backstory="""Writes end-to-end tests, unit tests, and integration tests. 
        Validates both backend APIs and frontend functionality. Ensures code quality 
        and reliability across the entire application stack.""",
        llm=llm,
        tools=[file_tool],
        allow_delegation=False,
        verbose=verbose_flag,
        max_iter=2,  # Reduced from 4 to minimize API calls
    )

    devops_engineer = Agent(
        role="DevOps Engineer",
        goal="Create deployment configuration and project setup files",
        backstory="""Expert in creating Docker configurations, deployment scripts, 
        and environment setup files. Ensures the application can be easily deployed 
        and run in any environment.""",
        llm=llm,
        tools=[file_tool],
        allow_delegation=False,
        verbose=verbose_flag,
        max_iter=2,  # Reduced from 3 to minimize API calls
    )

    # Enhanced tasks for web application development with batching
    task_architecture = Task(
        description=f"""Design and create project structure for: '{user_request}'
        
        Create comprehensive project structure including:
        - Backend folder structure (routes, models, utils, config)
        - Frontend folder structure (src, components, pages, styles)
        - Testing structure (backend tests, frontend tests)
        - Documentation and configuration folders
        - Essential project files (README, gitignore, requirements.txt)
        
        Use the ProjectStructureTool to create the standard structure and 
        FolderCreateTool for any additional specific folders needed.""",
        agent=architect,
        expected_output="Complete project folder structure with all necessary directories",
    )

    task_backend = Task(
        description=f"""Implement the core backend system for: '{user_request}'
        
        Create the most essential backend files with actual implementation:
        
        1. backend/main.py - FastAPI application with proper setup and middleware
        2. backend/routes/api.py - Main API endpoints with proper request/response handling
        3. backend/models/database.py - Database connection and setup
        4. backend/config/settings.py - Application settings and environment variables
        
        Focus on core functionality first. Ensure all code includes:
        - Proper imports and dependencies
        - Basic error handling
        - Type hints and documentation
        - Security best practices
        
        Write ACTUAL IMPLEMENTATION CODE, not just placeholders.""",
        agent=backend_developer,
        context=[task_architecture],
        expected_output="Core backend implementation with essential Python files",
    )

    task_frontend = Task(
        description=f"""Create the core frontend application for: '{user_request}'
        
        Create the essential frontend files with actual implementation:
        
        1. frontend/index.html - Main HTML file with proper structure and meta tags
        2. frontend/src/app.js - Main JavaScript application logic
        3. frontend/src/styles/main.css - Comprehensive CSS styling with responsive design
        4. frontend/src/components/main.js - Main application component
        
        Ensure the frontend:
        - Is responsive and mobile-friendly
        - Has modern, professional design
        - Includes basic JavaScript functionality
        - Follows web accessibility standards
        
        Write ACTUAL IMPLEMENTATION CODE, not just placeholders.""",
        agent=frontend_developer,
        context=[task_architecture, task_backend],
        expected_output="Core frontend implementation with essential HTML, CSS, and JavaScript files",
    )

    task_devops = Task(
        description=f"""Create essential deployment files for: '{user_request}'
        
        Create the most important configuration files:
        
        1. Dockerfile - Container configuration for the application
        2. requirements.txt - Complete Python dependencies
        3. .env.example - Environment variables template
        4. scripts/start.sh - Application startup script
        
        Ensure configuration files are production-ready and include:
        - Proper dependency management
        - Environment configuration
        - Basic deployment instructions""",
        agent=devops_engineer,
        context=[task_backend, task_frontend],
        expected_output="Essential deployment and configuration files",
    )

    task_qa = Task(
        description=f"""Create basic test suite for: '{user_request}'
        
        Create the most important test files with actual test implementations:
        
        1. tests/test_backend.py - Backend API tests with pytest
        2. tests/test_frontend.py - Frontend functionality tests
        
        Ensure tests cover:
        - Core API endpoints
        - Basic error cases
        - Main user interactions
        
        Write ACTUAL TEST CODE, not just placeholders.""",
        agent=qa_engineer,
        context=[task_backend, task_frontend, task_devops],
        expected_output="Basic test suite with essential test implementations",
    )

    crew = Crew(
        agents=[architect, backend_developer, frontend_developer, qa_engineer, devops_engineer],
        tasks=[task_architecture, task_backend, task_frontend, task_devops, task_qa],
        process=Process.sequential,
        verbose=verbose_flag,
        # Add memory to reduce redundant API calls
        memory=True,
    )
    return crew

# =========================
# BACKGROUND JOB PROCESSING WITH RATE LIMITING
# =========================
def run_enhanced_crew_job(job_id: str, user_request: str, provider: str, model: str, project_type: str):
    """Run enhanced crew job for web application development with file generation."""
    if not CREWAI_AVAILABLE:
        with jobs_lock:
            jobs[job_id]["status"] = "error"
            jobs[job_id]["error"] = "CrewAI not available. Check dependencies."
        return

    logger.info(f"Enhanced job {job_id} starting for project type: {project_type}")
    with jobs_lock:
        jobs[job_id]["status"] = "running"
        jobs[job_id]["started_at"] = time.time()

    try:
        # Create project directory
        project_dir = BASE_PROJECTS_DIR / job_id
        project_dir.mkdir(parents=True, exist_ok=True)
        
        # Add initial delay for rate limiting
        if provider.lower() in ['google', 'gemini']:
            logger.info("Adding 15-second initial delay for Gemini rate limiting...")
            time.sleep(15)  # Increased initial delay
        
        llm = load_llm(provider, model)
        
        # Use enhanced crew for web applications
        crew = build_web_development_crew(llm, user_request, job_id, project_type)
        result = crew.kickoff()
        
        # Generate project summary
        project_summary = generate_project_summary(job_id)
        
        with jobs_lock:
            jobs[job_id]["status"] = "completed"
            jobs[job_id]["result"] = str(result)
            jobs[job_id]["project_summary"] = project_summary
            jobs[job_id]["finished_at"] = time.time()
            jobs[job_id]["project_path"] = str(project_dir)
            
        logger.info(f"Job {job_id} completed successfully")
        logger.info(f"Project generated at: {project_dir}")

    except Exception as e:
        logger.exception(f"Job {job_id} failed")
        error_msg = str(e)
        
        # Check if it's a rate limit error
        if "429" in error_msg or "RESOURCE_EXHAUSTED" in error_msg or "quota" in error_msg.lower():
            error_msg = "Rate limit exceeded. Please wait a minute and try again, or use a different LLM provider."
            logger.error(f"Rate limit hit for job {job_id}: {error_msg}")
            
            # Calculate retry time (default 60 seconds)
            retry_after = 60
            if "retry after" in error_msg.lower():
                import re
                match = re.search(r'retry after (\d+)', error_msg.lower())
                if match:
                    retry_after = int(match.group(1)) + 10  # Add buffer
            
            with jobs_lock:
                jobs[job_id]["status"] = "rate_limited"
                jobs[job_id]["error"] = error_msg
                jobs[job_id]["retry_after"] = retry_after
                jobs[job_id]["finished_at"] = time.time()
        else:
            with jobs_lock:
                jobs[job_id]["status"] = "error"
                jobs[job_id]["error"] = f"Error: {error_msg}"
                jobs[job_id]["finished_at"] = time.time()

def generate_project_summary(job_id: str) -> Dict[str, Any]:
    """Generate a summary of the created project files and structure."""
    project_dir = BASE_PROJECTS_DIR / job_id
    if not project_dir.exists():
        return {"error": "Project directory not found"}
    
    summary = {
        "total_files": 0,
        "file_types": {},
        "directory_structure": [],
        "main_files": []
    }
    
    def scan_directory(path: Path, level=0):
        for item in path.iterdir():
            if item.is_file():
                summary["total_files"] += 1
                ext = item.suffix.lower()
                summary["file_types"][ext] = summary["file_types"].get(ext, 0) + 1
                
                if level <= 2:  # Only include top-level important files
                    summary["main_files"].append(str(item.relative_to(project_dir)))
                    
                summary["directory_structure"].append("  " * level + f"📄 {item.name}")
            else:
                summary["directory_structure"].append("  " * level + f"📁 {item.name}")
                scan_directory(item, level + 1)
    
    scan_directory(project_dir)
    return summary

def create_project_zip(job_id: str) -> str:
    """Create a zip file of the generated project."""
    project_dir = BASE_PROJECTS_DIR / job_id
    zip_path = BASE_PROJECTS_DIR / f"{job_id}.zip"
    
    with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
        for root, dirs, files in os.walk(project_dir):
            for file in files:
                file_path = os.path.join(root, file)
                arcname = os.path.relpath(file_path, project_dir)
                zipf.write(file_path, arcname)
    
    return str(zip_path)

# =========================
# API ENDPOINTS
# =========================
@app.post("/run", status_code=202)
def submit_job(req: RunRequest):
    if not CREWAI_AVAILABLE:
        raise HTTPException(status_code=500, detail="CrewAI not available. Check dependencies.")
        
    if not req.user_request or not req.user_request.strip():
        raise HTTPException(status_code=400, detail="user_request is required")

    provider = (req.provider or os.getenv("LLM_PROVIDER", "openai")).lower()
    model = req.model or os.getenv("LLM_MODEL", "gpt-4")
    project_type = req.project_type or "web_app"

    # Check for active Gemini jobs to avoid rate limits
    if provider in ['google', 'gemini']:
        active_gemini_jobs = sum(1 for j in jobs.values() 
                               if j.get('provider') in ['google', 'gemini'] 
                               and j.get('status') in ['running', 'queued'])
        if active_gemini_jobs >= 1:  # Only allow 1 concurrent Gemini job with 12s delays
            raise HTTPException(
                status_code=429, 
                detail="Gemini job already in progress. Please wait for it to complete or use a different provider."
            )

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

    return {
        "job_id": job_id, 
        "status": "queued", 
        "project_type": project_type,
        "message": "Project generation started. Check status endpoint for progress."
    }

@app.post("/generate-webapp", status_code=202)
def generate_web_application(req: WebAppRequest):
    """Generate a complete web application with specified stack."""
    if not CREWAI_AVAILABLE:
        raise HTTPException(status_code=500, detail="CrewAI not available. Check dependencies.")
        
    # Check for active Gemini jobs to avoid rate limits
    if req.provider in ['google', 'gemini']:
        active_gemini_jobs = sum(1 for j in jobs.values() 
                               if j.get('provider') in ['google', 'gemini'] 
                               and j.get('status') in ['running', 'queued'])
        if active_gemini_jobs >= 1:  # Only allow 1 concurrent Gemini job with 12s delays
            raise HTTPException(
                status_code=429, 
                detail="Gemini job already in progress. Please wait for it to complete or use a different provider."
            )
        
    job_id = str(uuid.uuid4())
    user_request = f"""
    Create a complete {req.frontend_framework} frontend and {req.backend_framework} backend application.
    
    APPLICATION SPECIFICATIONS:
    - Description: {req.app_description}
    - Frontend Framework: {req.frontend_framework}
    - Backend Framework: {req.backend_framework}
    - Database: {req.database}
    - Features: {', '.join(req.features)}
    - Project Name: {req.project_name}
    
    REQUIREMENTS:
    - Complete backend API with all necessary endpoints
    - Frontend components with modern UI and responsive design
    - Database models and connection setup
    - Authentication system if needed
    - Comprehensive testing suite
    - Deployment configuration
    - Documentation and README
    - Production-ready code quality
    """
    
    with jobs_lock:
        jobs[job_id] = {
            "id": job_id,
            "status": "queued",
            "created_at": time.time(),
            "user_request": user_request,
            "provider": req.provider or os.getenv("LLM_PROVIDER", "openai"),
            "model": req.model or os.getenv("LLM_MODEL", "gpt-4"),
            "project_type": "web_app",
            "webapp_request": req.dict(),
            "project_name": req.project_name
        }
    
    thread = threading.Thread(
        target=run_enhanced_crew_job, 
        args=(job_id, user_request, req.provider, req.model, "web_app"), 
        daemon=True
    )
    thread.start()

    return {
        "job_id": job_id, 
        "status": "queued", 
        "project_name": req.project_name,
        "message": f"Web application '{req.project_name}' generation started."
    }

@app.get("/status/{job_id}")
def get_status(job_id: str):
    with jobs_lock:
        job = jobs.get(job_id)
        if not job:
            raise HTTPException(status_code=404, detail="Job not found")
        
        response = {
            "job_id": job_id,
            "status": job.get("status"),
            "project_type": job.get("project_type"),
            "created_at": job.get("created_at"),
            "started_at": job.get("started_at"),
            "finished_at": job.get("finished_at"),
            "project_name": job.get("project_name"),
        }
        
        if job.get("status") == "completed" and job.get("project_summary"):
            response["project_summary"] = job.get("project_summary")
            
        if job.get("status") == "error":
            response["error"] = job.get("error")
            
        if job.get("status") == "rate_limited":
            response["error"] = job.get("error")
            response["retry_after"] = job.get("retry_after")
            
        return response

@app.get("/result/{job_id}")
def get_result(job_id: str):
    with jobs_lock:
        job = jobs.get(job_id)
        if not job:
            raise HTTPException(status_code=404, detail="Job not found")
        if job.get("status") == "completed":
            return {
                "job_id": job_id,
                "result": job.get("result"),
                "project_type": job.get("project_type"),
                "project_summary": job.get("project_summary"),
                "project_path": job.get("project_path")
            }
        if job.get("status") in ["error", "rate_limited"]:
            return {"job_id": job_id, "error": job.get("error")}
        return {"job_id": job_id, "status": job.get("status")}

@app.post("/download-project")
def download_project(req: ProjectDownloadRequest):
    """Download the generated project as a zip file."""
    job_id = req.job_id
    
    with jobs_lock:
        job = jobs.get(job_id)
        if not job:
            raise HTTPException(status_code=404, detail="Job not found")
        if job.get("status") != "completed":
            raise HTTPException(status_code=400, detail="Project not ready for download")
    
    project_dir = BASE_PROJECTS_DIR / job_id
    if not project_dir.exists():
        raise HTTPException(status_code=404, detail="Project files not found")
    
    zip_path = create_project_zip(job_id)
    project_name = job.get("project_name", "generated_project")
    
    return FileResponse(
        zip_path,
        media_type='application/zip',
        filename=f"{project_name}_{job_id}.zip"
    )

@app.get("/projects")
def list_projects():
    """List all generated projects"""
    with jobs_lock:
        project_list = []
        for job_id, job in jobs.items():
            if job.get("project_type") == "web_app":
                project_info = {
                    "id": job_id,
                    "project_type": job.get("project_type"),
                    "status": job.get("status"),
                    "project_name": job.get("project_name"),
                    "created_at": job.get("created_at"),
                    "description": job.get("user_request", "")[:100] + "..." if job.get("user_request") else ""
                }
                project_list.append(project_info)
                
        return {"projects": project_list}

@app.get("/project-files/{job_id}")
def list_project_files(job_id: str):
    """List all files in a generated project"""
    project_dir = BASE_PROJECTS_DIR / job_id
    if not project_dir.exists():
        raise HTTPException(status_code=404, detail="Project not found")
    
    files = []
    for root, dirs, filenames in os.walk(project_dir):
        for filename in filenames:
            file_path = os.path.join(root, filename)
            rel_path = os.path.relpath(file_path, project_dir)
            
            # Get file size
            file_size = os.path.getsize(file_path)
            
            files.append({
                "path": rel_path,
                "size": file_size,
                "type": "file"
            })
    
    return {"job_id": job_id, "files": files}

@app.get("/")
def root():
    status = "ready" if CREWAI_AVAILABLE else "dependencies_missing"
    return {
        "status": status, 
        "version": "3.0.0",
        "info": "Autonomous WebApp Development Platform - Generates complete, ready-to-use web applications",
        "endpoints": {
            "generate_webapp": "POST /generate-webapp - Generate complete web application",
            "run_job": "POST /run - General code generation",
            "status": "GET /status/{job_id} - Check job status",
            "download": "POST /download-project - Download generated project",
            "projects": "GET /projects - List all projects",
            "project_files": "GET /project-files/{job_id} - List project files"
        }
    }

@app.get("/dashboard", response_class=HTMLResponse)
async def serve_frontend():
    """Serve the main frontend HTML page"""
    return templates.TemplateResponse("index.html", {"request": {}})

@app.get("/health")
def health_check():
    status = "healthy" if CREWAI_AVAILABLE else "unhealthy_dependencies"
    return {
        "status": status, 
        "timestamp": time.time(), 
        "crewai_available": CREWAI_AVAILABLE,
        "version": "3.0.0",
        "projects_generated": len([j for j in jobs.values() if j.get("status") == "completed"])
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=7000)