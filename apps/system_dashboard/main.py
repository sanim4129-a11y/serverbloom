from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException, BackgroundTasks, Depends
from auth import verify_token, require_role
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from contextlib import asynccontextmanager
import psutil
import time
import asyncio
import json
import os
import subprocess
import platform
from datetime import datetime, timedelta
from typing import Dict, List, Optional
import uvicorn
import csv
import io

# Configure logging
import logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Data storage
system_data = []
connected_clients = []
monitoring_active = False

# User-deployed applications configuration - Now with PID-specific labels
USER_APPLICATIONS_FILE = "user_applications.json"

# Default user applications structure
DEFAULT_USER_APPLICATIONS = {
    "process_labels": {
        # Format: 'process_name': 'Default Description'
        'python': 'Python Applications',
        'uvicorn': 'FastAPI Web Servers', 
        'node': 'Node.js Applications',
        'nginx': 'Web Server',
        'redis': 'Redis Database',
        'mysql': 'MySQL Database',
        'postgres': 'PostgreSQL Database',
        'docker': 'Docker Containers',
        'java': 'Java Applications',
        'ruby': 'Ruby Applications',
        'php': 'PHP Applications',
        'go': 'Go Applications',
        'myapp': 'My Custom Application',
        'webapp': 'Web Application Server',
    },
    "pid_labels": {
        # Format: 'pid': 'Specific Description'
        # Example: '1127560': 'Resource Monitor Dashboard'
    }
}

# System processes to exclude from management
SYSTEM_PROCESSES = {
    'systemd', 'kthreadd', 'ksoftirqd', 'rcu_preempt', 'migration', 'idle_inject',
    'cpuhp', 'kworker', 'kdevtmpfs', 'kauditd', 'khungtaskd', 'oom_reaper',
    'kcompactd', 'ksmd', 'khugepaged', 'irq', 'ata_sff', 'md', 'edac',
    'scsi_eh', 'ttm_swap', 'virtscsi', 'xenbus', 'xenwatch', 'kmpath_rdacd',
    'kmpathd', 'kmpath_handlerd', 'kswapd', 'ecryptfs-kthrea', 'kstriped',
    'kintegrityd', 'kblockd', 'kthrotld', 'acpi_thermal_pm', 'kvm', 'netns',
    'kjournald', 'kpsmoused', 'krfcommd', 'kconservative', 'kondemand', 'kloost'
}

def load_user_applications():
    """Load user applications from file or use defaults"""
    try:
        if os.path.exists(USER_APPLICATIONS_FILE):
            with open(USER_APPLICATIONS_FILE, 'r') as f:
                loaded_data = json.load(f)
                # Ensure the structure has both process_labels and pid_labels
                if 'process_labels' not in loaded_data:
                    loaded_data['process_labels'] = DEFAULT_USER_APPLICATIONS['process_labels']
                if 'pid_labels' not in loaded_data:
                    loaded_data['pid_labels'] = DEFAULT_USER_APPLICATIONS['pid_labels']
                return loaded_data
    except Exception as e:
        logger.error(f"Error loading user applications: {e}")
    
    # Return defaults and save them
    save_user_applications(DEFAULT_USER_APPLICATIONS)
    return DEFAULT_USER_APPLICATIONS.copy()

def save_user_applications(applications):
    """Save user applications to file"""
    try:
        with open(USER_APPLICATIONS_FILE, 'w') as f:
            json.dump(applications, f, indent=2)
    except Exception as e:
        logger.error(f"Error saving user applications: {e}")

# Load user applications
USER_APPLICATIONS = load_user_applications()

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup - Create necessary directories
    os.makedirs("static", exist_ok=True)
    os.makedirs("templates", exist_ok=True)
    
    logger.info("Starting System Monitor Dashboard")
    yield
    # Shutdown
    monitoring_active = False
    logger.info("Shutting down System Monitor Dashboard")

app = FastAPI(
    title="System Resource Dashboard",
    description="Real-time system monitoring and process management",
    version="2.3.0",
    lifespan=lifespan
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount static files and templates
app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")

class ConnectionManager:
    def __init__(self):
        self.active_connections: List[WebSocket] = []

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)

    def disconnect(self, websocket: WebSocket):
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)

    async def send_personal_message(self, message: str, websocket: WebSocket):
        await websocket.send_text(message)

    async def broadcast(self, message: str):
        for connection in self.active_connections:
            try:
                await connection.send_text(message)
            except:
                self.disconnect(connection)

manager = ConnectionManager()

def is_system_process(process_name: str) -> bool:
    """Check if a process is a system process"""
    if not process_name:
        return True
        
    name_lower = process_name.lower()
    for system_proc in SYSTEM_PROCESSES:
        if system_proc in name_lower:
            return True
    return False

def is_user_application(process_name: str) -> bool:
    """Check if a process is a user-deployed application"""
    if not process_name:
        return False
        
    name_lower = process_name.lower()
    
    # Check if it's in our user applications list
    for app_name in USER_APPLICATIONS["process_labels"]:
        if app_name in name_lower:
            return True
    
    # Exclude system processes
    if is_system_process(process_name):
        return False
    
    # Exclude kernel processes (usually start with 'k' or contain special characters)
    if name_lower.startswith('k') and len(name_lower) < 10:
        return False
    
    # Exclude hardware/device processes
    hardware_indicators = ['irq', 'ata', 'scsi', 'md', 'edac', 'acpi', 'kvm']
    for indicator in hardware_indicators:
        if indicator in name_lower:
            return False
    
    return True

def get_application_description(process_name: str, pid: int) -> str:
    """Get description for user application - checks PID-specific labels first"""
    pid_str = str(pid)
    
    # Check for PID-specific label first
    if pid_str in USER_APPLICATIONS["pid_labels"]:
        return USER_APPLICATIONS["pid_labels"][pid_str]
    
    # Fall back to process name label
    name_lower = process_name.lower() if process_name else ""
    for app_name, description in USER_APPLICATIONS["process_labels"].items():
        if app_name in name_lower:
            return description
    
    return "User Application"

def get_system_info():
    """Get comprehensive system hardware information"""
    try:
        # CPU Information
        cpu_info = {
            "physical_cores": psutil.cpu_count(logical=False),
            "total_cores": psutil.cpu_count(logical=True),
            "cpu_percent": psutil.cpu_percent(interval=1),
            "cpu_freq": psutil.cpu_freq()._asdict() if psutil.cpu_freq() else {},
            "cpu_type": platform.processor(),
        }
        
        # Memory Information
        memory = psutil.virtual_memory()
        swap = psutil.swap_memory()
        memory_info = {
            "total_gb": round(memory.total / (1024**3), 2),
            "available_gb": round(memory.available / (1024**3), 2),
            "used_gb": round(memory.used / (1024**3), 2),
            "percent": memory.percent,
            "swap_total_gb": round(swap.total / (1024**3), 2),
            "swap_used_gb": round(swap.used / (1024**3), 2),
        }
        
        # Disk Information
        disk_info = []
        for partition in psutil.disk_partitions():
            try:
                usage = psutil.disk_usage(partition.mountpoint)
                disk_info.append({
                    "device": partition.device,
                    "mountpoint": partition.mountpoint,
                    "fstype": partition.fstype,
                    "total_gb": round(usage.total / (1024**3), 2),
                    "used_gb": round(usage.used / (1024**3), 2),
                    "free_gb": round(usage.free / (1024**3), 2),
                    "percent": usage.percent
                })
            except PermissionError:
                continue
        
        # Network Information
        net_io = psutil.net_io_counters()
        network_info = {
            "bytes_sent_mb": round(net_io.bytes_sent / (1024**2), 2),
            "bytes_recv_mb": round(net_io.bytes_recv / (1024**2), 2),
        }
        
        # System Information
        system_info = {
            "platform": platform.system(),
            "platform_release": platform.release(),
            "platform_version": platform.version(),
            "architecture": platform.architecture()[0],
            "hostname": platform.node(),
            "boot_time": datetime.fromtimestamp(psutil.boot_time()).strftime("%Y-%m-%d %H:%M:%S"),
        }
        
        return {
            "cpu": cpu_info,
            "memory": memory_info,
            "disks": disk_info,
            "network": network_info,
            "system": system_info,
        }
    except Exception as e:
        logger.error(f"Error getting system info: {e}")
        return {}

def get_all_processes():
    """Get information about all running processes"""
    processes = []
    for proc in psutil.process_iter(['pid', 'name', 'cpu_percent', 'memory_percent', 'status', 'create_time', 'username']):
        try:
            process_info = proc.info
            process_name = process_info['name'] or ''
            
            # Skip system processes for management (but count them in statistics)
            process_info['is_system_process'] = is_system_process(process_name)
            process_info['is_user_application'] = is_user_application(process_name)
            process_info['description'] = get_application_description(process_name, process_info['pid'])
            
            process_info['create_time'] = datetime.fromtimestamp(process_info['create_time']).strftime("%Y-%m-%d %H:%M:%S") if process_info['create_time'] else "N/A"
            processes.append(process_info)
        except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
            pass
    
    return processes

def get_user_applications():
    """Get only user-deployed applications (safe for management)"""
    all_processes = get_all_processes()
    user_apps = [proc for proc in all_processes if proc['is_user_application']]
    return sorted(user_apps, key=lambda x: x['cpu_percent'] or 0, reverse=True)

def get_process_counts():
    """Get counts of different types of processes"""
    all_processes = get_all_processes()
    total_processes = len(all_processes)
    user_apps = len([p for p in all_processes if p['is_user_application']])
    system_processes = len([p for p in all_processes if p['is_system_process']])
    python_processes = len([p for p in all_processes if 'python' in (p['name'] or '').lower()])
    entry_processes = len([p for p in all_processes if p['username'] and p['username'] != 'root'])
    
    return {
        "total_processes": total_processes,
        "user_applications": user_apps,
        "system_processes": system_processes,
        "python_processes": python_processes,
        "entry_processes": entry_processes
    }

async def monitor_system_resources():
    """Background task to monitor system resources"""
    global monitoring_active, system_data
    
    prev_disk_io = psutil.disk_io_counters()
    prev_net_io = psutil.net_io_counters()
    update_interval = 1.0
    
    while monitoring_active:
        try:
            current_time = time.time()
            
            # CPU usage
            cpu_percent = psutil.cpu_percent(interval=0.1)
            
            # Memory usage
            memory = psutil.virtual_memory()
            memory_percent = memory.percent
            memory_used_gb = memory.used / (1024**3)
            
            # Disk I/O
            current_disk_io = psutil.disk_io_counters()
            if prev_disk_io:
                read_speed = (current_disk_io.read_bytes - prev_disk_io.read_bytes) / update_interval
                write_speed = (current_disk_io.write_bytes - prev_disk_io.write_bytes) / update_interval
            else:
                read_speed = write_speed = 0
            prev_disk_io = current_disk_io
            
            # Network I/O
            current_net_io = psutil.net_io_counters()
            if prev_net_io:
                net_sent_speed = (current_net_io.bytes_sent - prev_net_io.bytes_sent) / update_interval
                net_recv_speed = (current_net_io.bytes_recv - prev_net_io.bytes_recv) / update_interval
            else:
                net_sent_speed = net_recv_speed = 0
            prev_net_io = current_net_io
            
            # Process counts
            process_counts = get_process_counts()
            
            # Store data
            stats = {
                "timestamp": current_time,
                "datetime": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "cpu_percent": cpu_percent,
                "memory_percent": memory_percent,
                "memory_used_gb": memory_used_gb,
                "disk_read_mb_s": read_speed / 1024 / 1024,
                "disk_write_mb_s": write_speed / 1024 / 1024,
                "python_processes": process_counts["python_processes"],
                "total_processes": process_counts["total_processes"],
                "user_applications": process_counts["user_applications"],
                "system_processes": process_counts["system_processes"],
                "entry_processes": process_counts["entry_processes"],
                "network_sent_mb": net_sent_speed / 1024 / 1024,
                "network_recv_mb": net_recv_speed / 1024 / 1024
            }
            
            system_data.append(stats)
            
            # Keep only last hour of data (3600 seconds)
            system_data = [data for data in system_data if current_time - data['timestamp'] < 3600]
            
            # Broadcast to WebSocket clients
            await manager.broadcast(json.dumps({
                "type": "system_stats",
                "data": stats
            }))
            
            await asyncio.sleep(update_interval)
            
        except Exception as e:
            logger.error(f"Monitoring error: {e}")
            await asyncio.sleep(update_interval)

def export_to_csv(data):
    """Convert data to CSV format"""
    if not data:
        return ""
    
    output = io.StringIO()
    writer = csv.writer(output)
    
    # Write header
    writer.writerow(data[0].keys())
    
    # Write data
    for row in data:
        writer.writerow(row.values())
    
    return output.getvalue()

# API Routes
@app.get("/")
async def read_root():
    return templates.TemplateResponse("home/index.html", {"request": {}})


@app.get("/admin")
async def read_root():
  return templates.TemplateResponse("dashboard/dashboard.html", {"request": {}})


@app.get("/dashboard")
def admin(user=Depends(require_role("admin"))):
    return templates.TemplateResponse("dashboard/dashboard1.html", {"request": {}})

@app.get("/dashboard1")
def private(user=Depends(verify_token)):
    return templates.TemplateResponse("dashboard/dashboard2.html", {"request": {}})

@app.get("/api/system/info")
async def get_system_information():
    """Get comprehensive system hardware information"""
    return JSONResponse(content=get_system_info())

@app.get("/api/system/stats")
async def get_system_stats(limit: int = 100):
    """Get recent system statistics"""
    return JSONResponse(content=system_data[-limit:])

@app.get("/api/processes")
async def get_processes():
    """Get all running processes"""
    return JSONResponse(content=get_all_processes())

@app.get("/api/applications")
async def get_applications():
    """Get only user-deployed applications (safe for management)"""
    return JSONResponse(content=get_user_applications())

@app.get("/api/process-counts")
async def get_process_counts_endpoint():
    """Get process count statistics"""
    return JSONResponse(content=get_process_counts())

@app.get("/api/user-applications")
async def get_user_applications_config():
    """Get user applications configuration"""
    return JSONResponse(content=USER_APPLICATIONS)

@app.post("/api/user-applications")
async def update_user_applications(applications: dict):
    """Update user applications configuration"""
    global USER_APPLICATIONS
    USER_APPLICATIONS = applications
    save_user_applications(applications)
    logger.info(f"User applications updated")
    return {"status": "success", "message": "User applications updated successfully"}

@app.post("/api/process-label/{pid}")
async def update_process_label(pid: int, label: str = None):
    """Update label for a specific process by PID"""
    try:
        # Handle both form data and JSON
        if label is None:
            # Try to get from request body
            body = await request.json()
            label = body.get('label')
        
        if not label:
            raise HTTPException(status_code=400, detail="Label is required")
            
        pid_str = str(pid)
        if 'pid_labels' not in USER_APPLICATIONS:
            USER_APPLICATIONS['pid_labels'] = {}
            
        USER_APPLICATIONS["pid_labels"][pid_str] = label
        save_user_applications(USER_APPLICATIONS)
        logger.info(f"Updated label for PID {pid}: {label}")
        return {"status": "success", "message": f"Label updated for PID {pid}"}
    except Exception as e:
        logger.error(f"Error updating process label: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.delete("/api/process-label/{pid}")
async def delete_process_label(pid: int):
    """Delete PID-specific label"""
    pid_str = str(pid)
    if pid_str in USER_APPLICATIONS.get("pid_labels", {}):
        del USER_APPLICATIONS["pid_labels"][pid_str]
        save_user_applications(USER_APPLICATIONS)
        logger.info(f"Deleted label for PID {pid}")
        return {"status": "success", "message": f"Label removed for PID {pid}"}
    else:
        raise HTTPException(status_code=404, detail="PID label not found")

@app.post("/api/process/{pid}/{action}")
async def control_process(pid: int, action: str):
    """Control a process (start/stop/terminate) - Only for user applications"""
    try:
        process = psutil.Process(pid)
        process_name = process.name().lower() if process.name() else ""
        
        # Safety check - only allow control of user applications
        if not is_user_application(process_name):
            raise HTTPException(
                status_code=403, 
                detail=f"Cannot control system process: {process_name}. Only user applications can be managed."
            )
        
        if action == "start":
            process.resume()
        elif action == "stop":
            process.suspend()
        elif action == "terminate":
            process.terminate()
        elif action == "kill":
            process.kill()
        else:
            raise HTTPException(status_code=400, detail="Invalid action")
        
        return {"status": "success", "message": f"Application {process_name} (PID: {pid}) {action}ed"}
    except psutil.NoSuchProcess:
        raise HTTPException(status_code=404, detail="Process not found")
    except psutil.AccessDenied:
        raise HTTPException(status_code=403, detail="Access denied")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/system/power")
async def system_power(action: str):
    """Power control actions"""
    if action == "shutdown":
        if platform.system() == "Windows":
            os.system("shutdown /s /t 0")
        else:
            os.system("shutdown -h now")
        return {"status": "success", "message": "System shutting down"}
    elif action == "restart":
        if platform.system() == "Windows":
            os.system("shutdown /r /t 0")
        else:
            os.system("shutdown -r now")
        return {"status": "success", "message": "System restarting"}
    else:
        raise HTTPException(status_code=400, detail="Invalid power action")

@app.post("/api/monitoring/start")
async def start_monitoring(background_tasks: BackgroundTasks):
    """Start system monitoring"""
    global monitoring_active
    if not monitoring_active:
        monitoring_active = True
        background_tasks.add_task(monitor_system_resources)
        logger.info("✅ Monitoring started successfully")
        return {"status": "success", "message": "Monitoring started"}
    logger.info("⚠️ Monitoring already active")
    return {"status": "success", "message": "Monitoring already active"}

@app.post("/api/monitoring/stop")
async def stop_monitoring():
    """Stop system monitoring"""
    global monitoring_active
    monitoring_active = False
    return {"status": "success", "message": "Monitoring stopped"}

@app.get("/api/export/data")
async def export_data(format: str = "csv", hours: int = 1):
    """Export system data in various formats"""
    if not system_data:
        raise HTTPException(status_code=404, detail="No data available")
    
    cutoff_time = time.time() - (hours * 3600)
    filtered_data = [data for data in system_data if data['timestamp'] >= cutoff_time]
    
    if format == "csv":
        csv_data = export_to_csv(filtered_data)
        return JSONResponse(content={"data": csv_data, "format": "csv"})
    elif format == "json":
        return JSONResponse(content={"data": filtered_data, "format": "json"})
    else:
        raise HTTPException(status_code=400, detail="Unsupported format")

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    """WebSocket for real-time updates"""
    await manager.connect(websocket)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        manager.disconnect(websocket)

# Import request for the process-label endpoint
from fastapi import Request

@app.post("/api/process-label/{pid}")
async def update_process_label(pid: int, request: Request):
    """Update label for a specific process by PID"""
    try:
        # Get the request body
        body = await request.json()
        label = body.get('label')
        
        if not label:
            raise HTTPException(status_code=400, detail="Label is required")
            
        pid_str = str(pid)
        if 'pid_labels' not in USER_APPLICATIONS:
            USER_APPLICATIONS['pid_labels'] = {}
            
        USER_APPLICATIONS["pid_labels"][pid_str] = label
        save_user_applications(USER_APPLICATIONS)
        logger.info(f"Updated label for PID {pid}: {label}")
        return {"status": "success", "message": f"Label updated for PID {pid}"}
    except Exception as e:
        logger.error(f"Error updating process label: {e}")
        raise HTTPException(status_code=500, detail=str(e))

if __name__ == "__main__":
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=14000,
        reload=True,
        log_level="info"
    )