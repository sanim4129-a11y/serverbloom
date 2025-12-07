import os
import ftplib
import uuid
import logging
from datetime import datetime
from typing import Dict, Any, Optional, List
from dataclasses import dataclass
import shutil

logger = logging.getLogger(__name__)

@dataclass
class FTPConfig:
    """FTP deployment configuration"""
    host: str
    username: str
    password: str
    port: int = 21
    remote_path: str = "/"
    passive_mode: bool = True

@dataclass
class DeploymentResult:
    """Deployment result"""
    deployment_id: str
    status: str
    message: str
    logs: List[str]
    timestamp: float

class DeploymentManager:
    """Manages project deployment to remote servers"""
    
    def __init__(self):
        self.deployments: Dict[str, DeploymentResult] = {}
    
    def deploy_project(self, project_id: str, ftp_config: FTPConfig) -> DeploymentResult:
        """Deploy project to remote server via FTP"""
        deployment_id = f"dep_{uuid.uuid4().hex[:8]}"
        
        result = DeploymentResult(
            deployment_id=deployment_id,
            status="started",
            message="Deployment initiated",
            logs=[],
            timestamp=datetime.now().timestamp()
        )
        
        self.deployments[deployment_id] = result
        
        try:
            self._log_deployment(result, "Starting deployment process")
            
            # Validate project exists
            project_path = os.path.join("projects", project_id)
            if not os.path.exists(project_path):
                raise ValueError(f"Project {project_id} not found")
            
            # Connect to FTP
            self._log_deployment(result, f"Connecting to FTP server: {ftp_config.host}")
            ftp = self._connect_ftp(ftp_config)
            
            # Create remote directory structure
            self._log_deployment(result, "Creating remote directory structure")
            self._create_remote_structure(ftp, ftp_config.remote_path)
            
            # Upload project files
            self._log_deployment(result, "Uploading project files")
            uploaded_files = self._upload_project(ftp, project_path, ftp_config.remote_path)
            
            # Close connection
            ftp.quit()
            
            result.status = "completed"
            result.message = f"Deployment completed successfully. Uploaded {uploaded_files} files."
            self._log_deployment(result, "Deployment completed successfully")
            
        except Exception as e:
            result.status = "failed"
            result.message = f"Deployment failed: {str(e)}"
            self._log_deployment(result, f"Deployment error: {str(e)}")
            logger.error(f"Deployment {deployment_id} failed: {str(e)}")
        
        return result
    
    def _connect_ftp(self, config: FTPConfig) -> ftplib.FTP:
        """Establish FTP connection"""
        ftp = ftplib.FTP()
        ftp.connect(config.host, config.port)
        ftp.login(config.username, config.password)
        
        if config.passive_mode:
            ftp.set_pasv(True)
            
        return ftp
    
    def _create_remote_structure(self, ftp: ftplib.FTP, base_path: str):
        """Create remote directory structure"""
        try:
            # Try to change to base directory, create if it doesn't exist
            try:
                ftp.cwd(base_path)
            except ftplib.error_perm:
                # Directory doesn't exist, create it
                self._create_remote_path(ftp, base_path)
                ftp.cwd(base_path)
                
        except Exception as e:
            raise Exception(f"Failed to create remote structure: {str(e)}")
    
    def _create_remote_path(self, ftp: ftplib.FTP, path: str):
        """Create remote path recursively"""
        directories = path.split('/')
        current_path = ""
        
        for directory in directories:
            if not directory:
                continue
                
            current_path += f"/{directory}"
            try:
                ftp.cwd(current_path)
            except ftplib.error_perm:
                try:
                    ftp.mkd(current_path)
                except ftplib.error_perm as e:
                    raise Exception(f"Failed to create directory {current_path}: {str(e)}")
    
    def _upload_project(self, ftp: ftplib.FTP, local_path: str, remote_path: str) -> int:
        """Upload project files recursively"""
        uploaded_count = 0
        
        for root, dirs, files in os.walk(local_path):
            # Calculate relative path
            rel_path = os.path.relpath(root, local_path)
            if rel_path == ".":
                current_remote_path = remote_path
            else:
                current_remote_path = f"{remote_path}/{rel_path}"
            
            # Create remote directory
            try:
                ftp.cwd(current_remote_path)
            except ftplib.error_perm:
                self._create_remote_path(ftp, current_remote_path)
                ftp.cwd(current_remote_path)
            
            # Upload files
            for file in files:
                if file == "project.json":  # Skip metadata file
                    continue
                    
                local_file_path = os.path.join(root, file)
                remote_file_path = f"{current_remote_path}/{file}"
                
                try:
                    with open(local_file_path, 'rb') as f:
                        ftp.storbinary(f"STOR {file}", f)
                    uploaded_count += 1
                    logger.debug(f"Uploaded: {remote_file_path}")
                except Exception as e:
                    raise Exception(f"Failed to upload {file}: {str(e)}")
        
        return uploaded_count
    
    def _log_deployment(self, result: DeploymentResult, message: str):
        """Add log entry to deployment result"""
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        result.logs.append(f"[{timestamp}] {message}")
        logger.info(f"Deployment {result.deployment_id}: {message}")
    
    def get_deployment_status(self, deployment_id: str) -> Optional[DeploymentResult]:
        """Get deployment status by ID"""
        return self.deployments.get(deployment_id)
    
    def list_deployments(self) -> List[DeploymentResult]:
        """List all deployments"""
        return list(self.deployments.values())