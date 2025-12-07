import os
import logging
import threading
import uuid
import time
import json
import zipfile
import subprocess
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
    from crewai.tools import BaseTool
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
            "model": "gemini-2.5-flash",  # Fixed model name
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

# File Creation Tools - FIXED: Convert to proper CrewAI tools
class FileCreationTool(BaseTool):
    """Tool for creating files with content."""
    name: str = "file_creation_tool"
    description: str = "Creates files with specified content in the project directory"
    
    def __init__(self, project_id: str):
        super().__init__()
        self.project_id = project_id
        self.base_path = PROJECTS_DIR / project_id
        self.base_path.mkdir(parents=True, exist_ok=True)
    
    def _run(self, file_path: str, content: str) -> str:
        """Create a file with the given content."""
        try:
            full_path = self.base_path / file_path
            full_path.parent.mkdir(parents=True, exist_ok=True)
            
            full_path.write_text(content, encoding='utf-8')
            logger.info(f"Created file: {file_path} in project {self.project_id}")
            return f"✅ Created file: {file_path} ({len(content)} characters)"
        except Exception as e:
            error_msg = f"❌ Error creating file {file_path}: {str(e)}"
            logger.error(error_msg)
            return error_msg

class DirectoryCreationTool(BaseTool):
    """Tool for creating directories."""
    name: str = "directory_creation_tool"
    description: str = "Creates directories in the project structure"
    
    def __init__(self, project_id: str):
        super().__init__()
        self.project_id = project_id
        self.base_path = PROJECTS_DIR / project_id
        self.base_path.mkdir(parents=True, exist_ok=True)
    
    def _run(self, dir_path: str) -> str:
        """Create a directory."""
        try:
            full_path = self.base_path / dir_path
            full_path.mkdir(parents=True, exist_ok=True)
            logger.info(f"Created directory: {dir_path} in project {self.project_id}")
            return f"✅ Created directory: {dir_path}"
        except Exception as e:
            error_msg = f"❌ Error creating directory {dir_path}: {str(e)}"
            logger.error(error_msg)
            return error_msg

class CodeExecutionTool(BaseTool):
    """Tool for executing code to verify it works."""
    name: str = "code_execution_tool"
    description: str = "Executes Python code to verify it works correctly"
    
    def __init__(self, project_id: str):
        super().__init__()
        self.project_id = project_id
        self.base_path = PROJECTS_DIR / project_id
        self.base_path.mkdir(parents=True, exist_ok=True)
    
    def _run(self, code: str) -> str:
        """Execute Python code to verify it works."""
        try:
            # Create a temporary file
            temp_file = self.base_path / "temp_test.py"
            temp_file.write_text(code, encoding='utf-8')
            
            # Try to execute it
            result = subprocess.run(
                ["python", str(temp_file)],
                capture_output=True,
                text=True,
                timeout=30
            )
            
            if result.returncode == 0:
                return f"✅ Code executed successfully!\nOutput: {result.stdout}"
            else:
                return f"❌ Code execution failed:\nError: {result.stderr}"
                
        except subprocess.TimeoutExpired:
            return "❌ Code execution timed out"
        except Exception as e:
            return f"❌ Error executing code: {str(e)}"

# Enhanced agent system with file creation capabilities - FIXED: Proper tool integration
def build_web_development_crew(llm, user_request: str, project_type: str = "web_app", job_id: str = None):
    """Build enhanced Crew with file creation capabilities."""
    if not CREWAI_AVAILABLE:
        raise ImportError("CrewAI is not available. Check dependencies.")
        
    verbose_flag = os.getenv("VERBOSE", "false").lower() in ("true", "1", "yes")

    # Initialize tools for this project - FIXED: Create proper tool instances
    file_tool = FileCreationTool(job_id) if job_id else None
    dir_tool = DirectoryCreationTool(job_id) if job_id else None
    code_tool = CodeExecutionTool(job_id) if job_id else None

    # Enhanced agents for web development with file creation focus - FIXED: Add tools
    architect = Agent(
        role="System Architect & File Structure Designer",
        goal="""Design the complete application architecture AND create the actual file structure.
        Plan the directory layout, file organization, and ensure all necessary files are created.""",
        backstory="""Expert in designing scalable applications and creating proper file structures.
        Creates actual files and directories using provided tools. Specializes in setting up 
        project structures that are maintainable and follow best practices.""",
        llm=llm,
        allow_delegation=False,
        verbose=verbose_flag,
        max_iter=5,
        tools=[file_tool, dir_tool] if file_tool and dir_tool else []  # FIXED: Add tools
    )

    backend_developer = Agent(
        role="Backend Developer & File Implementer",
        goal="Implement backend code AND create the actual Python files with proper structure.",
        backstory="""Specializes in creating production-ready backend systems and organizing code 
        into proper files and modules. Creates database models, API routes, services, 
        and configuration files with proper structure.""",
        llm=llm,
        allow_delegation=False,
        verbose=verbose_flag,
        max_iter=8,
        tools=[file_tool, dir_tool] if file_tool and dir_tool else []  # FIXED: Add tools
    )

    frontend_developer = Agent(
        role="Frontend Developer & UI File Creator", 
        goal="Create modern user interfaces AND generate the actual frontend files.",
        backstory="""Expert in building interactive web interfaces and organizing frontend code
        into proper component files. Creates React/Vue components, styling files, 
        and configuration files with modern best practices.""",
        llm=llm,
        allow_delegation=False,
        verbose=verbose_flag,
        max_iter=8,
        tools=[file_tool, dir_tool] if file_tool and dir_tool else []  # FIXED: Add tools
    )

    qa_engineer = Agent(
        role="QA Engineer & Test File Creator",
        goal="Create comprehensive test suites AND generate actual test files.",
        backstory="""Writes complete test suites and creates actual test files for unit tests, 
        integration tests, and end-to-end tests. Ensures code quality through automated testing.""",
        llm=llm,
        allow_delegation=False,
        verbose=verbose_flag,
        max_iter=6,
        tools=[file_tool, dir_tool, code_tool] if file_tool and dir_tool and code_tool else []  # FIXED: Add tools
    )

    # Enhanced tasks that explicitly create files - FIXED: More explicit instructions
    task_architecture = Task(
        description=f"""Design AND CREATE the file structure for: '{user_request}'
        
        **CRITICAL: You MUST use the file creation tools to create actual files and directories!**
        
        **Required Actions - USE TOOLS FOR EACH:**
        1. Design the complete application architecture for a {project_type}
        2. Use directory_creation_tool to create the actual directory structure (src/, tests/, config/, etc.)
        3. Use file_creation_tool to create essential starter files:
           - README.md with setup instructions
           - requirements.txt or package.json with dependencies
           - .gitignore file
           - Main application entry point (app.py or main.py)
        4. Create a comprehensive project structure
        5. Ensure the structure follows best practices for {project_type}
        
        **TOOL USAGE EXAMPLES:**
        - directory_creation_tool("src")
        - file_creation_tool("README.md", "# Project Title\\n\\nDescription...")
        - file_creation_tool("requirements.txt", "fastapi\\nuvicorn\\n")
        
        Project type: {project_type}
        
        Focus on creating a solid foundation that other agents can build upon!""",
        agent=architect,
        expected_output="Complete file structure with directories and initial files created using tools",
    )

    task_backend = Task(
        description=f"""Implement the backend system AND CREATE all necessary Python files.
        
        **CRITICAL: You MUST use file_creation_tool to create actual backend files!**
        
        **Required Actions - USE TOOLS FOR EACH:**
        1. Use file_creation_tool to create main application files (app.py, main.py, server.py)
        2. Use directory_creation_tool and file_creation_tool to create module structure:
           - models/ for database models
           - routes/ for API endpoints  
           - services/ for business logic
           - utils/ for helper functions
        3. Use file_creation_tool to create configuration files:
           - config.py for settings
           - .env.example for environment variables
        4. Use file_creation_tool to create requirements.txt with all dependencies
        5. Implement proper error handling and logging
        6. Create database models and connection setup
        
        **TOOL USAGE EXAMPLES:**
        - file_creation_tool("app.py", "from fastapi import FastAPI\\napp = FastAPI()...")
        - file_creation_tool("requirements.txt", "fastapi==0.104.1\\nuvicorn==0.24.0\\n")
        
        Ensure the backend is production-ready and follows Python best practices!""",
        agent=backend_developer,
        context=[task_architecture],
        expected_output="Complete backend implementation with all Python files created using tools",
    )

    task_frontend = Task(
        description=f"""Create the frontend application AND GENERATE all frontend files.
        
        **CRITICAL: You MUST use file_creation_tool to create actual frontend files!**
        
        **Required Actions - USE TOOLS FOR EACH:**
        1. Use file_creation_tool to create main application files (App.jsx, index.js, main.jsx)
        2. Use directory_creation_tool and file_creation_tool to create component structure:
           - components/ for reusable components
           - pages/ for route components
           - hooks/ for custom React hooks
           - styles/ for CSS/styling
        3. Use file_creation_tool to create package.json with all dependencies
        4. Use file_creation_tool to create HTML entry point (index.html)
        5. Implement responsive design and modern UI
        6. Create API integration for backend communication
        
        **TOOL USAGE EXAMPLES:**
        - file_creation_tool("package.json", '{{"name": "my-app", "dependencies": {{}}}}')
        - file_creation_tool("src/App.jsx", "import React from 'react'...")
        
        Ensure the frontend is modern, responsive, and follows React/Vue best practices!""",
        agent=frontend_developer,
        context=[task_architecture, task_backend],
        expected_output="Complete frontend implementation with all files created using tools",
    )

    task_qa = Task(
        description=f"""Create comprehensive test suites AND GENERATE actual test files.
        
        **CRITICAL: You MUST use file_creation_tool to create actual test files!**
        
        **Required Actions - USE TOOLS FOR EACH:**
        1. Use file_creation_tool to create unit tests for backend services and models
        2. Use file_creation_tool to create integration tests for API endpoints
        3. Use file_creation_tool to create frontend component tests
        4. Use file_creation_tool to create end-to-end test scenarios
        5. Set up test configuration and utilities using file_creation_tool
        6. Create test documentation and examples using file_creation_tool
        7. Use code_execution_tool to validate that the code works
        
        **TOOL USAGE EXAMPLES:**
        - file_creation_tool("tests/test_app.py", "def test_function(): ...")
        - code_execution_tool("print('Testing')")
        
        Ensure comprehensive test coverage and follow testing best practices!""",
        agent=qa_engineer,
        context=[task_backend, task_frontend],
        expected_output="Complete test suite with all test files created and code validated",
    )

    crew = Crew(
        agents=[architect, backend_developer, frontend_developer, qa_engineer],
        tasks=[task_architecture, task_backend, task_frontend, task_qa],
        process=Process.sequential,
        verbose=verbose_flag,
    )
    return crew

# Enhanced simple coding crew - FIXED: Proper tool integration
def build_coding_crew(llm, user_request: str, job_id: str = None):
    """Enhanced coding crew implementation with file creation."""
    if not CREWAI_AVAILABLE:
        raise ImportError("CrewAI is not available. Check dependencies.")
        
    verbose_flag = os.getenv("VERBOSE", "false").lower() in ("true", "1", "yes")

    # Initialize tools for this project - FIXED: Create proper tool instances
    file_tool = FileCreationTool(job_id) if job_id else None
    dir_tool = DirectoryCreationTool(job_id) if job_id else None
    code_tool = CodeExecutionTool(job_id) if job_id else None

    architect = Agent(
        role="Software Architect & File Designer",
        goal="Design a robust, efficient, and scalable solution AND create file structure.",
        backstory="Experienced architect who writes clear implementation plans and creates actual file structures.",
        llm=llm,
        allow_delegation=False,
        verbose=verbose_flag,
        max_iter=3,
        tools=[file_tool, dir_tool] if file_tool and dir_tool else []  # FIXED: Add tools
    )

    developer = Agent(
        role="Senior Python Developer & File Creator",
        goal="Implement the plan in clean, tested Python code AND create actual files.",
        backstory="Writes production-quality Python code with proper documentation and creates actual files.",
        llm=llm,
        allow_delegation=False,
        verbose=verbose_flag,
        max_iter=8,
        tools=[file_tool, dir_tool] if file_tool and dir_tool else []  # FIXED: Add tools
    )

    qa = Agent(
        role="QA Engineer & Test File Creator",
        goal="Generate and run tests, validate behavior and code quality AND create test files.",
        backstory="Writes comprehensive unit tests and validation scripts and creates actual test files.",
        llm=llm,
        allow_delegation=False,
        verbose=verbose_flag,
        max_iter=4,
        tools=[file_tool, dir_tool, code_tool] if file_tool and dir_tool and code_tool else []  # FIXED: Add tools
    )

    # Enhanced tasks with explicit file creation - FIXED: More explicit instructions
    task_plan = Task(
        description=f"""Analyze the request: '{user_request}'. Produce a detailed Design and Implementation Plan with clear steps.
        
        **CRITICAL: Use file_creation_tool to create the plan as a markdown file!**
        
        Create at least:
        - design_document.md with the implementation plan
        - README.md with project overview
        
        Use file_creation_tool for each file you create!""",
        agent=architect,
        expected_output="Detailed markdown implementation plan created as actual files",
    )

    task_develop = Task(
        description=f"""Based on the Plan, write clean, well-documented Python code with the full implementation.
        
        **CRITICAL: You MUST use file_creation_tool to create actual Python files!**
        
        Create at least:
        - main.py with the main implementation
        - supporting modules as needed
        - requirements.txt with dependencies
        
        Use file_creation_tool for each file! Example:
        file_creation_tool("main.py", "def main():...")""",
        agent=developer,
        context=[task_plan],
        expected_output="Complete Python code implementation created as actual files",
    )

    task_verify = Task(
        description="""Run and validate the Python code. Create and run comprehensive unit tests to ensure functionality.
        
        **CRITICAL: You MUST use file_creation_tool to create actual test files!**
        
        Create at least:
        - test_suite.py with unit tests
        - validation scripts
        
        Use file_creation_tool for test files and code_execution_tool to validate code!""",
        agent=qa,
        context=[task_develop],
        expected_output="Test files created and code validation completed",
    )

    crew = Crew(
        agents=[architect, developer, qa],
        tasks=[task_plan, task_develop, task_verify],
        process=Process.sequential,
        verbose=verbose_flag,
    )
    return crew

def catalog_project_files(job_id: str) -> Dict[str, Any]:
    """Catalog files that were created in the project directory."""
    project_dir = PROJECTS_DIR / job_id
    files = {}
    file_list = []
    
    if project_dir.exists():
        for file_path in project_dir.rglob('*'):
            if file_path.is_file():
                relative_path = file_path.relative_to(project_dir)
                try:
                    content = file_path.read_text(encoding='utf-8')
                    files[str(relative_path)] = content
                    file_list.append(str(relative_path))
                except Exception as e:
                    logger.warning(f"Could not read file {relative_path}: {e}")
    
    # Determine main file
    main_file = determine_main_file(file_list)
    
    return {
        "id": job_id,
        "created_at": time.time(),
        "files": file_list,
        "files_count": len(file_list),
        "main_file": main_file,
        "file_types": list(set([Path(f).suffix for f in file_list])),
        "total_size": sum(len(content) for content in files.values())
    }

def determine_main_file(file_list: List[str]) -> str:
    """Determine the main file from created files."""
    # Common main file patterns
    main_patterns = [
        "app.py", "main.py", "server.py", "index.py",
        "src/main.py", "src/app.py", "App.jsx", "index.js",
        "main.js", "app.js", "index.html"
    ]
    
    for pattern in main_patterns:
        if pattern in file_list:
            return pattern
    
    return file_list[0] if file_list else "main.py"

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

# FIXED: Enhanced job runner with proper error handling and tool integration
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
        # Create project directory first - FIXED: Ensure directory exists
        project_dir = PROJECTS_DIR / job_id
        project_dir.mkdir(parents=True, exist_ok=True)
        logger.info(f"Created project directory: {project_dir}")
        
        llm = load_llm(provider, model)
        
        # Use enhanced crew that creates files directly - FIXED: Pass job_id to both crews
        if project_type == "web_app":
            crew = build_web_development_crew(llm, user_request, project_type, job_id)
        else:
            crew = build_coding_crew(llm, user_request, job_id)  # FIXED: Added job_id
            
        result = crew.kickoff()
        
        # Catalog what files were created by the agents
        project_info = catalog_project_files(job_id)
        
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

# API Endpoints (unchanged, but now they'll work properly)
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
    
    **IMPORTANT: Use the file creation tools to create actual files, not just describe them!**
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
        "info": "Enhanced Autonomous Coding Crew API - Now with AI-driven file creation",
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