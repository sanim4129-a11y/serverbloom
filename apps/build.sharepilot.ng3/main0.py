import os
import logging
import threading
import uuid
import time
import json
import zipfile
from typing import Optional, Dict, Any, List
from pathlib import Path
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from dotenv import load_dotenv
from fastapi.templating import Jinja2Templates
from fastapi.responses import HTMLResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware

# Load env file
load_dotenv()

# Enhanced logging
LOG_LEVEL = logging.INFO if os.getenv("VERBOSE", "false").lower() in ("true", "1", "yes") else logging.WARNING
logging.basicConfig(level=LOG_LEVEL, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger(__name__)

# Import CrewAI
try:
    from crewai import Agent, Task, Crew, Process
    CREWAI_AVAILABLE = True
except ImportError as e:
    logger.error(f"CrewAI import failed: {e}")
    CREWAI_AVAILABLE = False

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
    project_name: str = "my_app"

app = FastAPI(title="Enhanced Autonomous Coding Crew API", version="2.0.0")

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Enhanced in-memory job store
jobs: Dict[str, Dict[str, Any]] = {}
jobs_lock = threading.Lock()

# Project storage directory
PROJECTS_DIR = Path("/app/generated_projects")
PROJECTS_DIR.mkdir(exist_ok=True)

# Mount static files and templates
app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")

# Enhanced LLM provider support
def load_llm(provider: str, model: str):
    """Create a CrewAI-compatible LLM instance with verified working models."""
    if not CREWAI_AVAILABLE:
        raise ImportError("CrewAI is not available. Check dependencies.")
        
    provider = (provider or "openai").lower()
    
    from crewai.llm import LLM
    
    # VERIFIED WORKING MODELS ONLY
    verified_models = {
        "openai": {
            "model": "gpt-4",
            "prefix": "openai",
            "api_key": os.getenv("OPENAI_API_KEY")
        },
        "google": {
            "model": "gemini-2.5-flash",  # VERIFIED WORKING
            "prefix": "gemini", 
            "api_key": os.getenv("GOOGLE_API_KEY")
        },
        "anthropic": {
            "model": "claude-3-sonnet",
            "prefix": "anthropic",
            "api_key": os.getenv("ANTHROPIC_API_KEY")
        }
    }
    
    # Force OpenAI if provider not supported or no API key
    if provider not in verified_models or not verified_models[provider]["api_key"]:
        logger.warning(f"Provider {provider} not available, using OpenAI")
        provider = "openai"
    
    config = verified_models[provider]
    full_model = f"{config['prefix']}/{config['model']}"
    
    logger.info(f"Loading verified LLM: {full_model}")
    
    return LLM(
        model=full_model,
        temperature=0.2,
        api_key=config["api_key"]
    )

# Enhanced agent system
def build_web_development_crew(llm, user_request: str, project_type: str = "web_app"):
    """Build enhanced Crew with specialized agents."""
    if not CREWAI_AVAILABLE:
        raise ImportError("CrewAI is not available. Check dependencies.")
        
    verbose_flag = os.getenv("VERBOSE", "false").lower() in ("true", "1", "yes")

    # Enhanced agents for web development
    architect = Agent(
        role="Full Stack System Architect",
        goal="Design complete web application architecture including frontend, backend, database, and deployment",
        backstory="""Expert in designing scalable web applications with modern frameworks. 
        Creates comprehensive system designs including API structure, database schema, 
        frontend components, and deployment configuration.""",
        llm=llm,
        allow_delegation=False,
        verbose=verbose_flag,
        max_iter=3,
    )

    backend_developer = Agent(
        role="Senior Backend Developer",
        goal="Implement robust backend APIs and business logic with proper error handling",
        backstory="""Specializes in creating production-ready backend systems with proper 
        error handling, authentication, database integration, and API documentation.""",
        llm=llm,
        allow_delegation=False,
        verbose=verbose_flag,
        max_iter=6,
    )

    frontend_developer = Agent(
        role="Senior Frontend Developer",
        goal="Create modern, responsive user interfaces with excellent user experience",
        backstory="""Expert in building interactive web interfaces with modern frameworks 
        like React, Vue, or vanilla JavaScript. Focuses on user experience, responsive 
        design, and component architecture.""",
        llm=llm,
        allow_delegation=False,
        verbose=verbose_flag,
        max_iter=6,
    )

    qa_engineer = Agent(
        role="Senior QA Engineer",
        goal="Create comprehensive test suites and validate entire application functionality",
        backstory="""Writes end-to-end tests, unit tests, and integration tests. 
        Validates both backend APIs and frontend functionality. Ensures code quality 
        and reliability across the entire application stack.""",
        llm=llm,
        allow_delegation=False,
        verbose=verbose_flag,
        max_iter=4,
    )

    # Enhanced tasks for web application development
    task_architecture = Task(
        description=f"""Design a complete {project_type} based on: '{user_request}'. 
        Create comprehensive architecture including:
        - Backend API design with endpoints
        - Database schema and models
        - Frontend component structure
        - File organization and project structure
        - Deployment and infrastructure strategy
        Provide a detailed technical specification.""",
        agent=architect,
        expected_output="Complete system architecture document in markdown format with technical specifications",
    )

    task_backend = Task(
        description="""Implement the complete backend system based on the architecture design.
        Create:
        - Main application file with all API endpoints
        - Database models and connection setup
        - Business logic and service layers
        - Comprehensive error handling
        - API documentation and validation
        Ensure the code is production-ready and follows best practices.""",
        agent=backend_developer,
        context=[task_architecture],
        expected_output="Complete backend implementation with multiple Python files and proper structure",
    )

    task_frontend = Task(
        description="""Create the complete frontend application based on the architecture.
        Build:
        - Main application component and routing
        - API integration and data fetching
        - User interface components and layouts
        - Responsive design and styling
        - Client-side state management
        Ensure excellent user experience and modern design principles.""",
        agent=frontend_developer,
        context=[task_architecture, task_backend],
        expected_output="Complete frontend implementation with HTML, CSS, and JavaScript components",
    )

    task_qa = Task(
        description="""Create comprehensive test suite and validate the entire application:
        - Backend API tests with various scenarios
        - Frontend component tests and user flows
        - Integration tests between frontend and backend
        - Performance and security validation
        - Run all tests and provide validation report
        Ensure the application works correctly end-to-end.""",
        agent=qa_engineer,
        context=[task_backend, task_frontend],
        expected_output="Comprehensive test suite and validation report with test results",
    )

    crew = Crew(
        agents=[architect, backend_developer, frontend_developer, qa_engineer],
        tasks=[task_architecture, task_backend, task_frontend, task_qa],
        process=Process.sequential,
        verbose=verbose_flag,
    )
    return crew

# Original crew (preserved for backward compatibility)
def build_coding_crew(llm, user_request: str):
    """Original coding crew implementation."""
    if not CREWAI_AVAILABLE:
        raise ImportError("CrewAI is not available. Check dependencies.")
        
    verbose_flag = os.getenv("VERBOSE", "false").lower() in ("true", "1", "yes")

    architect = Agent(
        role="Software Architect",
        goal="Design a robust, efficient, and scalable solution.",
        backstory="Experienced architect who writes clear implementation plans.",
        llm=llm,
        allow_delegation=False,
        verbose=verbose_flag,
        max_iter=3,
    )

    developer = Agent(
        role="Senior Python Developer",
        goal="Implement the plan in clean, tested Python code.",
        backstory="Writes production-quality Python code with proper documentation.",
        llm=llm,
        allow_delegation=False,
        verbose=verbose_flag,
        max_iter=8,
    )

    qa = Agent(
        role="QA Engineer",
        goal="Generate and run tests, validate behavior and code quality.",
        backstory="Writes comprehensive unit tests and validation scripts.",
        llm=llm,
        allow_delegation=False,
        verbose=verbose_flag,
        max_iter=4,
    )

    task_plan = Task(
        description=f"Analyze the request: '{user_request}'. Produce a detailed Design and Implementation Plan with clear steps.",
        agent=architect,
        expected_output="Detailed markdown implementation plan",
    )

    task_develop = Task(
        description="Based on the Plan, write clean, well-documented Python code with the full implementation.",
        agent=developer,
        context=[task_plan],
        expected_output="Complete Python code implementation",
    )

    task_verify = Task(
        description="Run and validate the Python code. Create and run comprehensive unit tests to ensure functionality.",
        agent=qa,
        context=[task_develop],
        expected_output="Test results and validation report",
    )

    crew = Crew(
        agents=[architect, developer, qa],
        tasks=[task_plan, task_develop, task_verify],
        process=Process.sequential,
        verbose=verbose_flag,
    )
    return crew

# Project file management functions
def save_project_files(job_id: str, result: str, project_type: str):
    """Extract and save project files from crew output."""
    project_dir = PROJECTS_DIR / job_id
    project_dir.mkdir(exist_ok=True)
    
    # Parse the result to extract files
    files = extract_files_from_result(result, project_type)
    
    # Save each file
    for filepath, content in files.items():
        full_path = project_dir / filepath
        full_path.parent.mkdir(parents=True, exist_ok=True)
        full_path.write_text(content, encoding='utf-8')
    
    # Create project info
    project_info = {
        "id": job_id,
        "created_at": time.time(),
        "project_type": project_type,
        "files": list(files.keys()),
        "main_file": get_main_file(files, project_type)
    }
    
    (project_dir / "project_info.json").write_text(json.dumps(project_info, indent=2))
    
    return project_info

def extract_files_from_result(result: str, project_type: str) -> Dict[str, str]:
    """Extract individual files from crew output."""
    files = {}
    lines = result.split('\n')
    current_file = None
    current_content = []
    in_code_block = False
    
    for line in lines:
        # Detect code blocks
        if line.strip().startswith('```'):
            if in_code_block and current_file:
                # End of code block - save the file
                files[current_file] = '\n'.join(current_content).strip()
                current_file = None
                current_content = []
            in_code_block = not in_code_block
            continue
        
        if in_code_block:
            # Look for file declarations
            if line.strip().startswith('# File:') or line.strip().startswith('// File:') or 'filename:' in line.lower():
                if current_file and current_content:
                    files[current_file] = '\n'.join(current_content).strip()
                
                # Extract filename
                if '# File:' in line:
                    current_file = line.split('# File:')[1].strip()
                elif '// File:' in line:
                    current_file = line.split('// File:')[1].strip()
                elif 'filename:' in line.lower():
                    current_file = line.split(':')[1].strip()
                
                current_content = []
            else:
                current_content.append(line)
        else:
            # Try to detect file patterns in non-code text
            if any(pattern in line.lower() for pattern in ['created file', 'writing to', 'saving to']):
                for ext in ['.py', '.js', '.html', '.css', '.json', '.md', '.txt']:
                    if ext in line:
                        # Extract potential filename
                        parts = line.split(ext)
                        if len(parts) > 1:
                            potential_file = parts[0] + ext
                            if '/' in potential_file or '\\' in potential_file:
                                current_file = potential_file.strip()
                                current_content = []
    
    # Don't forget the last file
    if current_file and current_content:
        files[current_file] = '\n'.join(current_content).strip()
    
    # If no files detected, save the entire result as main file
    if not files:
        main_ext = get_main_extension(project_type)
        files[f"main{main_ext}"] = result
    
    return files

def get_main_extension(project_type: str) -> str:
    """Get the main file extension based on project type."""
    extensions = {
        "web_app": ".py",
        "api": ".py", 
        "frontend": ".html",
        "library": ".py",
        "cli": ".py"
    }
    return extensions.get(project_type, ".py")

def get_main_file(files: Dict[str, str], project_type: str) -> str:
    """Determine the main file from generated files."""
    # Look for common main files
    main_patterns = [
        "main.py", "app.py", "server.py", "index.html", 
        "index.js", "app.js", "main.js"
    ]
    
    for pattern in main_patterns:
        if pattern in files:
            return pattern
    
    # Return first file if no main file found
    return next(iter(files.keys())) if files else "main.py"

def list_files_in_project(job_id: str) -> List[Dict[str, str]]:
    """List all files in a project with their sizes."""
    project_dir = PROJECTS_DIR / job_id
    files = []
    
    for file_path in project_dir.rglob('*'):
        if file_path.is_file():
            relative_path = file_path.relative_to(project_dir)
            files.append({
                "path": str(relative_path),
                "size": file_path.stat().st_size,
                "type": file_path.suffix
            })
    
    return files

def run_enhanced_crew_job(job_id: str, user_request: str, provider: str, model: str, project_type: str):
    """Run enhanced crew job for web application development."""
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
        
        # Save project files
        project_info = save_project_files(job_id, str(result), project_type)
        
        with jobs_lock:
            jobs[job_id]["status"] = "completed"
            jobs[job_id]["result"] = str(result)
            jobs[job_id]["project_info"] = project_info
            jobs[job_id]["files_count"] = len(project_info.get("files", []))
            jobs[job_id]["main_file"] = project_info.get("main_file")
            jobs[job_id]["finished_at"] = time.time()
            
        logger.info(f"Job {job_id} completed with {len(project_info.get('files', []))} files")

    except Exception as e:
        logger.exception(f"Job {job_id} failed")
        with jobs_lock:
            jobs[job_id]["status"] = "error"
            jobs[job_id]["error"] = f"Error: {str(e)}"
            jobs[job_id]["finished_at"] = time.time()

# API Endpoints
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

@app.post("/generate-webapp", status_code=202)
def generate_web_application(req: WebAppRequest):
    """Generate a complete web application with specified stack."""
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
                "files_count": job.get("files_count", 0),
                "main_file": job.get("main_file")
            }
        if job.get("status") == "error":
            return {"job_id": job_id, "error": job.get("error")}
        return {"job_id": job_id, "status": job.get("status")}

# Project management endpoints
@app.get("/projects")
def list_projects():
    """List all generated projects with details"""
    with jobs_lock:
        project_list = []
        for job_id, job in jobs.items():
            if job.get("project_type") in ["web_app", "api", "frontend"]:
                project_info = {
                    "id": job_id,
                    "status": job.get("status"),
                    "project_type": job.get("project_type"),
                    "created_at": job.get("created_at"),
                    "user_request": job.get("user_request"),
                    "files_count": job.get("files_count", 0),
                    "main_file": job.get("main_file"),
                    "has_files": False
                }
                
                # Check if project files exist
                project_dir = PROJECTS_DIR / job_id
                if project_dir.exists():
                    project_info["has_files"] = True
                    project_info["file_list"] = list_files_in_project(job_id)
                
                project_list.append(project_info)
        
        # Sort by creation time (newest first)
        project_list.sort(key=lambda x: x.get("created_at", 0), reverse=True)
        
    return {"projects": project_list}

@app.get("/projects/{job_id}/files")
def get_project_files(job_id: str):
    """Get list of files in a project"""
    project_dir = PROJECTS_DIR / job_id
    if not project_dir.exists():
        raise HTTPException(status_code=404, detail="Project not found")
    
    return {
        "job_id": job_id,
        "files": list_files_in_project(job_id)
    }

@app.get("/projects/{job_id}/files/{file_path:path}")
def get_project_file(job_id: str, file_path: str):
    """Get content of a specific project file"""
    full_path = PROJECTS_DIR / job_id / file_path
    if not full_path.exists() or not full_path.is_file():
        raise HTTPException(status_code=404, detail="File not found")
    
    return {
        "job_id": job_id,
        "file_path": file_path,
        "content": full_path.read_text(encoding='utf-8')
    }

@app.get("/projects/{job_id}/download")
def download_project(job_id: str):
    """Download project as zip file"""
    project_dir = PROJECTS_DIR / job_id
    if not project_dir.exists():
        raise HTTPException(status_code=404, detail="Project not found")
    
    zip_path = PROJECTS_DIR / f"{job_id}.zip"
    
    # Create zip file
    with zipfile.ZipFile(zip_path, 'w') as zipf:
        for root, dirs, files in os.walk(project_dir):
            for file in files:
                file_path = Path(root) / file
                arcname = file_path.relative_to(project_dir)
                zipf.write(file_path, arcname)
    
    return FileResponse(
        path=zip_path,
        filename=f"project_{job_id}.zip",
        media_type='application/zip'
    )

# Original endpoints preserved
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
            "projects": "GET /projects to list generated applications",
            "download": "GET /projects/{id}/download to download projects"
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
    
    for dep in dependencies:
        try:
            __import__(dep.replace('-', '_'))
            dependencies[dep] = True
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