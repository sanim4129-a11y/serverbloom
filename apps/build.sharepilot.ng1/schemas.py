from typing import Optional, Dict, Any, List
from pydantic import BaseModel, Field

class RunRequest(BaseModel):
    """Request schema for running coding job"""
    user_request: str = Field(..., description="User requirement description")
    provider: Optional[str] = Field("openai", description="LLM provider")
    model: Optional[str] = Field("gpt-4", description="LLM model name")

class ProjectRequest(BaseModel):
    """Request schema for creating project"""
    name: str = Field(..., description="Project name")
    description: str = Field(..., description="Project description")
    requirements: List[str] = Field(default_factory=list, description="Project requirements")

class DeploymentRequest(BaseModel):
    """Request schema for deployment"""
    project_id: str = Field(..., description="Project ID to deploy")
    ftp_config: Dict[str, Any] = Field(..., description="FTP configuration")

class FTPConfigSchema(BaseModel):
    """FTP configuration schema"""
    host: str = Field(..., description="FTP host")
    username: str = Field(..., description="FTP username")
    password: str = Field(..., description="FTP password")
    port: int = Field(21, description="FTP port")
    remote_path: str = Field("/", description="Remote path")
    passive_mode: bool = Field(True, description="Use passive mode")

class JobStatus:
    """Job status constants"""
    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    ERROR = "error"

class HealthResponse(BaseModel):
    """Health check response"""
    status: str
    timestamp: float
    dependencies: Dict[str, bool]
    active_jobs: int
    total_projects: int

class ProjectResponse(BaseModel):
    """Project response"""
    project_id: str
    name: str
    description: str
    status: str
    created_at: float
    files: List[Dict[str, str]]