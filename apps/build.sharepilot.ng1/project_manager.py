import os
import json
import uuid
import shutil
from datetime import datetime
from typing import Dict, Any, List, Optional
from dataclasses import dataclass, asdict
import logging

logger = logging.getLogger(__name__)

@dataclass
class Project:
    """Project data structure"""
    project_id: str
    name: str
    description: str
    status: str
    created_at: float
    updated_at: float
    files: List[Dict[str, str]]
    requirements: List[str]
    metadata: Dict[str, Any]

class ProjectManager:
    """Manages project file system and organization"""
    
    def __init__(self, base_path: str = "projects"):
        self.base_path = base_path
        self._ensure_base_directory()
        
    def _ensure_base_directory(self):
        """Ensure projects directory exists"""
        os.makedirs(self.base_path, exist_ok=True)
        
    def create_project(self, name: str, description: str, requirements: List[str]) -> Project:
        """Create a new project structure"""
        project_id = f"proj_{uuid.uuid4().hex[:8]}"
        timestamp = datetime.now().timestamp()
        
        project = Project(
            project_id=project_id,
            name=name,
            description=description,
            status="created",
            created_at=timestamp,
            updated_at=timestamp,
            files=[],
            requirements=requirements,
            metadata={
                "version": "1.0.0",
                "language": "python",
                "framework": "standard"
            }
        )
        
        # Create project directory structure
        project_path = self._get_project_path(project_id)
        os.makedirs(project_path, exist_ok=True)
        os.makedirs(os.path.join(project_path, "src"), exist_ok=True)
        os.makedirs(os.path.join(project_path, "tests"), exist_ok=True)
        os.makedirs(os.path.join(project_path, "docs"), exist_ok=True)
        os.makedirs(os.path.join(project_path, "config"), exist_ok=True)
        os.makedirs(os.path.join(project_path, "deployment"), exist_ok=True)
        
        # Save project metadata
        self._save_project_metadata(project)
        
        logger.info(f"Created project: {project_id} - {name}")
        return project
    
    def create_project_from_result(self, name: str, description: str, result: Dict[str, Any]) -> Project:
        """Create project from crew execution result"""
        project = self.create_project(name, description, [])
        
        # Extract and save code files from result
        if result.get("success"):
            self._process_crew_result(project, result)
            
        return project
    
    def _process_crew_result(self, project: Project, result: Dict[str, Any]):
        """Process crew execution result and save files"""
        raw_result = result.get("raw_result", "")
        
        # Extract code blocks from markdown
        code_blocks = self._extract_code_blocks(raw_result)
        
        for i, (filename, code) in enumerate(code_blocks):
            file_path = self._save_project_file(project.project_id, filename, code)
            project.files.append({
                "name": filename,
                "path": file_path,
                "type": self._get_file_type(filename)
            })
        
        # Update project metadata
        project.updated_at = datetime.now().timestamp()
        project.status = "code_generated"
        self._save_project_metadata(project)
    
    def _extract_code_blocks(self, text: str) -> List[tuple]:
        """Extract code blocks from markdown text"""
        code_blocks = []
        lines = text.split('\n')
        in_code_block = False
        current_language = ""
        current_code = []
        current_filename = ""
        
        for line in lines:
            if line.startswith('```'):
                if in_code_block:
                    # End of code block
                    if current_code and current_filename:
                        code_blocks.append((current_filename, '\n'.join(current_code)))
                    in_code_block = False
                    current_code = []
                    current_filename = ""
                else:
                    # Start of code block
                    in_code_block = True
                    language = line[3:].strip()
                    if language:
                        current_language = language
                        current_filename = self._generate_filename(language, len(code_blocks))
            elif in_code_block:
                current_code.append(line)
        
        return code_blocks
    
    def _generate_filename(self, language: str, index: int) -> str:
        """Generate appropriate filename based on language"""
        extensions = {
            "python": "py",
            "javascript": "js",
            "typescript": "ts",
            "html": "html",
            "css": "css",
            "json": "json",
            "yaml": "yml",
            "dockerfile": "Dockerfile",
            "bash": "sh"
        }
        
        ext = extensions.get(language.lower(), "txt")
        
        if language.lower() == "python":
            if index == 0:
                return f"main.{ext}"
            elif index == 1:
                return f"utils.{ext}"
            else:
                return f"module_{index}.{ext}"
        else:
            return f"file_{index}.{ext}"
    
    def _get_file_type(self, filename: str) -> str:
        """Determine file type from extension"""
        ext = filename.split('.')[-1].lower()
        if ext in ['py']:
            return 'python'
        elif ext in ['js', 'ts']:
            return 'javascript'
        elif ext in ['html']:
            return 'html'
        elif ext in ['css']:
            return 'css'
        elif ext in ['json', 'yml', 'yaml']:
            return 'config'
        elif ext in ['md', 'txt']:
            return 'documentation'
        else:
            return 'other'
    
    def _save_project_file(self, project_id: str, filename: str, content: str) -> str:
        """Save file to project directory"""
        project_path = self._get_project_path(project_id)
        
        # Determine appropriate subdirectory
        file_type = self._get_file_type(filename)
        if file_type == 'python':
            subdir = 'src'
        elif file_type == 'config':
            subdir = 'config'
        elif file_type == 'documentation':
            subdir = 'docs'
        else:
            subdir = 'src'
        
        file_path = os.path.join(project_path, subdir, filename)
        
        with open(file_path, 'w', encoding='utf-8') as f:
            f.write(content)
            
        return file_path
    
    def _get_project_path(self, project_id: str) -> str:
        """Get full path for project"""
        return os.path.join(self.base_path, project_id)
    
    def _save_project_metadata(self, project: Project):
        """Save project metadata to JSON file"""
        project_path = self._get_project_path(project.project_id)
        metadata_file = os.path.join(project_path, "project.json")
        
        with open(metadata_file, 'w', encoding='utf-8') as f:
            json.dump(asdict(project), f, indent=2)
    
    def load_project(self, project_id: str) -> Optional[Project]:
        """Load project from disk"""
        project_path = self._get_project_path(project_id)
        metadata_file = os.path.join(project_path, "project.json")
        
        if not os.path.exists(metadata_file):
            return None
            
        with open(metadata_file, 'r', encoding='utf-8') as f:
            data = json.load(f)
            
        return Project(**data)
    
    def list_projects(self) -> List[Project]:
        """List all projects"""
        projects = []
        
        for item in os.listdir(self.base_path):
            project_path = os.path.join(self.base_path, item)
            if os.path.isdir(project_path):
                project = self.load_project(item)
                if project:
                    projects.append(project)
                    
        return projects
    
    def delete_project(self, project_id: str) -> bool:
        """Delete project and its files"""
        project_path = self._get_project_path(project_id)
        
        if os.path.exists(project_path):
            shutil.rmtree(project_path)
            logger.info(f"Deleted project: {project_id}")
            return True
            
        return False
    
    def get_project_files(self, project_id: str) -> List[Dict[str, str]]:
        """Get list of files in project"""
        project = self.load_project(project_id)
        if project:
            return project.files
        return []