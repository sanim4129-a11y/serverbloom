import os
import logging
import threading
import uuid
import time
import json
import asyncio
from typing import Optional, Dict, Any, List
from fastapi import FastAPI, HTTPException, BackgroundTasks
from pydantic import BaseModel
from dotenv import load_dotenv
from fastapi.templating import Jinja2Templates
from fastapi.responses import HTMLResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
import subprocess
import shutil
from pathlib import Path

# Load env file
load_dotenv()

# Enhanced logging
LOG_LEVEL = logging.INFO if os.getenv("VERBOSE", "false").lower() in ("true", "1", "yes") else logging.WARNING
logging.basicConfig(level=LOG_LEVEL, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger(__name__)

# Import CrewAI and additional dependencies
try:
    from crewai import Agent, Task, Crew, Process
    CREWAI_AVAILABLE = True
except ImportError as e:
    logger.error(f"CrewAI import failed: {e}")
    CREWAI_AVAILABLE = False

# Enhanced request schemas
class RunRequest(BaseModel):
    user_request: str
    provider: Optional[str] = None
    model: Optional[str] = None
    project_type: Optional[str] = "web_app"  # web_app, api, cli, library
    framework: Optional[str] = "fastapi"  # fastapi, flask, django, react, vue

class WebAppRequest(BaseModel):
    app_description: str
    frontend_framework: str = "react"
    backend_framework: str = "fastapi"
    database: str = "sqlite"
    features: List[str] = []
    project_name: str = "my_app"

class ProjectStructure(BaseModel):
    project_name: str
    files: Dict[str, str]
    dependencies: Dict[str, List[str]]
    setup_commands: List[str]

app = FastAPI(title="Enhanced Autonomous Coding Crew API", version="2.0.0")

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Enhanced in-memory job store with project support
jobs: Dict[str, Dict[str, Any]] = {}
projects: Dict[str, Dict[str, Any]] = {}
jobs_lock = threading.Lock()

# Mount static files
app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")

# Enhanced LLM provider support
def load_llm(provider: str, model: str):
    """
    Create a LangChain-compatible LLM instance with enhanced provider support.
    """
    if not CREWAI_AVAILABLE:
        raise ImportError("CrewAI is not available. Check dependencies.")
        
    provider = (provider or "").lower()
    
    if provider == "openai":
        from langchain_openai import ChatOpenAI
        return ChatOpenAI(model=model, temperature=0.2)
    elif provider == "google" or provider == "gemini":
        from langchain_google_genai import ChatGoogleGenerativeAI
        return ChatGoogleGenerativeAI(model=model, temperature=0.2)
    elif provider == "anthropic" or provider == "claude":
        from langchain_anthropic import ChatAnthropic
        return ChatAnthropic(model=model, temperature=0.2)
    elif provider == "deepseek":
        from langchain_openai import ChatOpenAI
        return ChatOpenAI(
            model=model,
            base_url=os.getenv("DEEPSEEK_API_BASE"),
            api_key=os.getenv("DEEPSEEK_API_KEY")
        )
    else:
        # Fallback to OpenAI
        logger.warning(f"Provider {provider} not fully supported, using OpenAI")
        from langchain_openai import ChatOpenAI
        return ChatOpenAI(model=model or "gpt-4", temperature=0.2)

# Enhanced agent system with web development specialists
def build_web_development_crew(llm, user_request: str, project_type: str = "web_app"):
    """
    Build enhanced Crew with specialized agents for web application development.
    """
    if not CREWAI_AVAILABLE:
        raise ImportError("CrewAI is not available. Check dependencies.")
        
    verbose_flag = os.getenv("VERBOSE", "false").lower() in ("true", "1", "yes")

    # System Architect - Enhanced for web applications
    architect = Agent(
        role="Full Stack System Architect",
        goal="Design complete web application architecture including frontend, backend, database, and deployment",
        backstory="""Expert in designing scalable web applications with modern frameworks. 
        Creates comprehensive system designs including API structure, database schema, 
        frontend components, and deployment configuration.""",
        llm=llm,
        allow_code_execution=False,
        verbose=verbose_flag,
        max_iter=5,
    )

    # Backend Developer - Enhanced
    backend_developer = Agent(
        role="Senior Backend Developer",
        goal="Implement robust backend APIs and business logic",
        backstory="""Specializes in creating production-ready backend systems with proper 
        error handling, authentication, database integration, and API documentation.""",
        llm=llm,
        allow_code_execution=True,
        verbose=verbose_flag,
        max_iter=10,
    )

    # Frontend Developer - New agent
    frontend_developer = Agent(
        role="Senior Frontend Developer",
        goal="Create modern, responsive user interfaces",
        backstory="""Expert in building interactive web interfaces with modern frameworks 
        like React, Vue, or vanilla JavaScript. Focuses on user experience, responsive 
        design, and component architecture.""",
        llm=llm,
        allow_code_execution=True,
        verbose=verbose_flag,
        max_iter=8,
    )

    # DevOps Engineer - New agent
    devops_engineer = Agent(
        role="DevOps Engineer",
        goal="Setup deployment, containerization, and CI/CD configurations",
        backstory="""Specializes in Docker, deployment scripts, environment configuration, 
        and ensuring applications are production-ready with proper infrastructure.""",
        llm=llm,
        allow_code_execution=True,
        verbose=verbose_flag,
        max_iter=4,
    )

    # QA Engineer - Enhanced
    qa_engineer = Agent(
        role="Senior QA Engineer",
        goal="Create comprehensive test suites and validate entire application",
        backstory="""Writes end-to-end tests, unit tests, and integration tests. 
        Validates both backend APIs and frontend functionality. Ensures code quality 
        and reliability.""",
        llm=llm,
        allow_code_execution=True,
        verbose=verbose_flag,
        max_iter=6,
    )

    # Enhanced tasks for web application development
    task_architecture = Task(
        description=f"""Design a complete web application based on: '{user_request}'. 
        Create comprehensive architecture including:
        - Backend API design with endpoints
        - Database schema
        - Frontend component structure
        - File organization
        - Deployment strategy
        Project type: {project_type}""",
        agent=architect,
        expected_output="Complete system architecture document in markdown",
    )

    task_backend = Task(
        description="""Implement the backend system based on the architecture design.
        Create:
        - Main application file with all endpoints
        - Database models and connection
        - Business logic
        - Error handling
        - API documentation
        Use appropriate framework based on the architecture.""",
        agent=backend_developer,
        context=[task_architecture],
        expected_output="Complete backend code with multiple files",
    )

    task_frontend = Task(
        description="""Create the frontend application based on the architecture.
        Build:
        - Main application component
        - API integration
        - User interface components
        - Responsive design
        - Client-side routing if needed""",
        agent=frontend_developer,
        context=[task_architecture, task_backend],
        expected_output="Complete frontend code with HTML/CSS/JS components",
    )

    task_devops = Task(
        description="""Create deployment and infrastructure configuration:
        - Dockerfile for containerization
        - Docker-compose if needed
        - Environment configuration
        - Deployment scripts
        - CI/CD pipeline configuration""",
        agent=devops_engineer,
        context=[task_architecture, task_backend, task_frontend],
        expected_output="Complete deployment configuration files",
    )

    task_qa = Task(
        description="""Create comprehensive test suite and validate the entire application:
        - Backend API tests
        - Frontend component tests
        - Integration tests
        - Run all tests and validate functionality
        - Performance and security checks""",
        agent=qa_engineer,
        context=[task_backend, task_frontend, task_devops],
        expected_output="Test suite and validation report",
    )

    crew = Crew(
        agents=[architect, backend_developer, frontend_developer, devops_engineer, qa_engineer],
        tasks=[task_architecture, task_backend, task_frontend, task_devops, task_qa],
        process=Process.sequential,
        verbose=verbose_flag,
    )
    return crew

# Original coding crew (preserved for backward compatibility)
def build_coding_crew(llm, user_request: str):
    """
    Original coding crew implementation - preserved for backward compatibility.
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

def run_enhanced_crew_job(job_id: str, user_request: str, provider: str, model: str, project_type: str):
    """
    Run enhanced crew job for web application development.
    """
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
        llm = load_llm(provider, model)
        
        # Use enhanced crew for web applications, original for simple code
        if project_type == "web_app":
            crew = build_web_development_crew(llm, user_request, project_type)
        else:
            crew = build_coding_crew(llm, user_request)
            
        result = crew.kickoff()
        
        # Enhanced result processing for web applications
        if project_type == "web_app":
            result_data = {
                "raw_output": str(result),
                "project_structure": extract_project_structure(str(result)),
                "files": extract_code_files(str(result)),
                "timestamp": time.time()
            }
            with jobs_lock:
                jobs[job_id]["status"] = "completed"
                jobs[job_id]["result"] = result_data
                jobs[job_id]["project_type"] = project_type
        else:
            with jobs_lock:
                jobs[job_id]["status"] = "completed"
                jobs[job_id]["result"] = str(result)
                
        jobs[job_id]["finished_at"] = time.time()
        logger.info(f"Job {job_id} completed")

    except Exception as e:
        logger.exception(f"Job {job_id} failed")
        with jobs_lock:
            jobs[job_id]["status"] = "error"
            jobs[job_id]["error"] = f"Error: {str(e)}"
            jobs[job_id]["finished_at"] = time.time()

def extract_project_structure(output: str) -> Dict[str, Any]:
    """
    Extract project structure from crew output.
    """
    # This is a simplified implementation - you can enhance this with more sophisticated parsing
    structure = {
        "backend_files": [],
        "frontend_files": [],
        "configuration_files": [],
        "dependencies": {
            "backend": [],
            "frontend": []
        }
    }
    
    # Basic parsing logic - enhance based on your crew's output format
    lines = output.split('\n')
    current_section = None
    
    for line in lines:
        if "backend" in line.lower() or "server" in line.lower():
            current_section = "backend"
        elif "frontend" in line.lower() or "client" in line.lower():
            current_section = "frontend"
        elif "config" in line.lower():
            current_section = "configuration"
        elif line.strip().endswith(('.py', '.js', '.html', '.css', '.json', '.yml', '.yaml')):
            if current_section == "backend":
                structure["backend_files"].append(line.strip())
            elif current_section == "frontend":
                structure["frontend_files"].append(line.strip())
            elif current_section == "configuration":
                structure["configuration_files"].append(line.strip())
    
    return structure

def extract_code_files(output: str) -> Dict[str, str]:
    """
    Extract individual code files from crew output.
    """
    files = {}
    
    # Simple pattern matching for code blocks
    lines = output.split('\n')
    current_file = None
    current_content = []
    
    for line in lines:
        if line.strip().startswith('```') and current_file is None:
            # Start of code block - next line might indicate file type
            pass
        elif line.strip().startswith('```') and current_file is not None:
            # End of code block
            if current_file and current_content:
                files[current_file] = '\n'.join(current_content)
            current_file = None
            current_content = []
        elif current_file is not None:
            current_content.append(line)
        elif 'file:' in line.lower() or 'filename:' in line.lower():
            # Extract filename
            parts = line.split(':')
            if len(parts) > 1:
                current_file = parts[1].strip()
                current_content = []
    
    return files

# Enhanced API endpoints
@app.post("/run", status_code=202)
def submit_job(req: RunRequest):
    if not CREWAI_AVAILABLE:
        raise HTTPException(status_code=500, detail="CrewAI not available. Check dependencies.")
        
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

# New endpoint for web application generation
@app.post("/generate-webapp", status_code=202)
def generate_web_application(req: WebAppRequest):
    """
    Generate a complete web application with specified stack.
    """
    if not CREWAI_AVAILABLE:
        raise HTTPException(status_code=500, detail="CrewAI not available. Check dependencies.")
        
    job_id = str(uuid.uuid4())
    user_request = f"""
    Create a complete {req.frontend_framework} frontend and {req.backend_framework} backend application.
    
    Application Description: {req.app_description}
    Frontend Framework: {req.frontend_framework}
    Backend Framework: {req.backend_framework}
    Database: {req.database}
    Features: {', '.join(req.features)}
    Project Name: {req.project_name}
    
    Create a fully functional, production-ready web application with:
    - Complete backend API with all necessary endpoints
    - Frontend components with modern UI
    - Database models and migrations
    - Authentication if needed
    - Deployment configuration
    - Documentation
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

# Enhanced status endpoint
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

# Enhanced result endpoint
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
                "project_type": job.get("project_type")
            }
        if job.get("status") == "error":
            return {"job_id": job_id, "error": job.get("error")}
        return {"job_id": job_id, "status": job.get("status")}

# New endpoint to download project as zip
@app.get("/download/{job_id}")
async def download_project(job_id: str):
    with jobs_lock:
        job = jobs.get(job_id)
        if not job:
            raise HTTPException(status_code=404, detail="job not found")
        if job.get("status") != "completed":
            raise HTTPException(status_code=400, detail="job not completed")
            
    # In a real implementation, you would create actual files and zip them
    # This is a simplified version
    return {"message": "Download functionality will be implemented", "job_id": job_id}

# Project management endpoints
@app.get("/projects")
def list_projects():
    """List all generated projects"""
    with jobs_lock:
        project_list = [
            {**job, "result": None}  # Don't include full result in list
            for job in jobs.values() 
            if job.get("project_type") == "web_app" and job.get("status") == "completed"
        ]
    return {"projects": project_list}

# Preserve all original endpoints for backward compatibility
@app.get("/")
def root():
    status = "ready" if CREWAI_AVAILABLE else "dependencies_missing"
    return {
        "status": status, 
        "version": "2.0.0",
        "info": "Enhanced Autonomous Coding Crew API - Now with web application generation",
        "endpoints": {
            "original": "POST /run with JSON {user_request, provider?, model?}",
            "webapp": "POST /generate-webapp for complete web applications",
            "projects": "GET /projects to list generated applications"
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
        "version": "2.0.0"
    }

@app.get("/dependencies")
def check_dependencies():
    """Check if all required dependencies are available"""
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
        import langchain_google_genai
        dependencies["langchain_google_genai"] = True
    except ImportError:
        pass
        
    try:
        import langchain_anthropic
        dependencies["langchain_anthropic"] = True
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

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=7000)