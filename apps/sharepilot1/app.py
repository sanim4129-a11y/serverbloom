import uuid
import asyncio
from fastapi import FastAPI, BackgroundTasks, HTTPException
from pydantic import BaseModel
from typing import Dict, Optional
from fastapi.middleware.cors import CORSMiddleware

# Fix the import paths - remove the 'app.' prefix
try:
    from ContentGenerator.VideoGenerator.tools.createvideo import create_video
except ImportError as e:
    print(f"Warning: Could not import create_video: {e}")
    create_video = None

try:
    from ContentGenerator.VideoGenerator.ai.crew import run_crewai_video_crew
    print("SUCCESS: Imported run_crewai_video_crew from ContentGenerator.VideoGenerator.ai.crew")
except ImportError as e:
    print(f"Warning: Could not import run_crewai_video_crew: {e}")
    run_crewai_video_crew = None

app = FastAPI(
    title="Video Assembly & Preparation API",
    description="FastAPI service for video generation and preparation using CrewAI and VideoAssemblyTool",
    version="2.1.0"
)

# Allow CORS from anywhere (for testing)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # For production, replace "*" with your domain
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 🧠 Simple in-memory job tracker
tasks: Dict[str, Dict] = {}

# Models for Video Generation
class VideoRequest(BaseModel):
    script_sections: list[str]
    audio_paths: list[str]
    visual_assets: list[str]
    output_path: str

# Models for Video Preparation
class VideoPreparationRequest(BaseModel):
    topic: str
    style: str = "educational documentary"
    duration_minutes: int = 2

class VideoPreparationResponse(BaseModel):
    status: str
    task_id: str
    message: str

async def run_video_task(task_id: str, request: VideoRequest):
    """
    Background async wrapper that updates incremental progress
    as the video generation runs.
    """
    if create_video is None:
        tasks[task_id]["status"] = "failed"
        tasks[task_id]["error"] = "Video generation module not available"
        return

    tasks[task_id]["status"] = "in_progress"
    tasks[task_id]["progress"] = 0

    def update_progress(percent):
        if percent == -1:
            tasks[task_id]["status"] = "failed"
        else:
            tasks[task_id]["progress"] = percent

    try:
        result = await asyncio.to_thread(
            create_video,
            script_sections=request.script_sections,
            audio_paths=request.audio_paths,
            visual_assets=request.visual_assets,
            output_path=request.output_path,
            progress_callback=update_progress
        )

        if result.get("status") == "error":
            tasks[task_id]["status"] = "failed"
            tasks[task_id]["error"] = result.get("message", "Unknown error")
        else:
            tasks[task_id]["status"] = "completed"
            tasks[task_id]["progress"] = 100
            tasks[task_id]["output_path"] = result.get("output_path")

    except Exception as e:
        tasks[task_id]["status"] = "failed"
        tasks[task_id]["error"] = str(e)

async def run_video_preparation_task(task_id: str, user_input: dict):
    """
    Background async wrapper for CrewAI video preparation
    """
    if run_crewai_video_crew is None:
        tasks[task_id]["status"] = "failed"
        tasks[task_id]["error"] = "Video preparation module not available"
        return

    tasks[task_id]["status"] = "in_progress"
    tasks[task_id]["progress"] = 0

    try:
        # Update progress to indicate processing
        tasks[task_id]["progress"] = 50
        
        # Run the CrewAI video preparation
        result = await asyncio.to_thread(run_crewai_video_crew, user_input)
        
        tasks[task_id]["status"] = "completed"
        tasks[task_id]["progress"] = 100
        tasks[task_id]["result"] = result
        tasks[task_id]["message"] = "Video preparation completed successfully"

    except Exception as e:
        tasks[task_id]["status"] = "failed"
        tasks[task_id]["error"] = str(e)
        tasks[task_id]["progress"] = -1

# Video Generation Endpoints
@app.post("/create-video")
async def generate_video(request: VideoRequest, background_tasks: BackgroundTasks):
    """
    Starts video generation asynchronously.
    Returns immediately with a task ID for progress tracking.
    """
    if create_video is None:
        raise HTTPException(status_code=500, detail="Video generation service not available")
    
    task_id = str(uuid.uuid4())
    tasks[task_id] = {"status": "queued", "type": "video_generation"}

    # Launch background task
    background_tasks.add_task(run_video_task, task_id, request)

    return {
        "status": "started",
        "task_id": task_id,
        "message": "Video generation has started. Check /status/{task_id} for progress."
    }

# Video Preparation Endpoints
@app.post("/prepare-video", response_model=VideoPreparationResponse)
async def prepare_video(request: VideoPreparationRequest, background_tasks: BackgroundTasks):
    """
    Starts video preparation using CrewAI asynchronously.
    This generates scripts, plans, and assets for video creation.
    """
    if run_crewai_video_crew is None:
        raise HTTPException(status_code=500, detail="Video preparation service not available")
    
    task_id = str(uuid.uuid4())
    tasks[task_id] = {
        "status": "queued", 
        "type": "video_preparation",
        "topic": request.topic,
        "style": request.style,
        "duration_minutes": request.duration_minutes
    }

    user_input = {
        'topic': request.topic,
        'style': request.style,
        'duration_minutes': request.duration_minutes,
    }

    # Launch background task
    background_tasks.add_task(run_video_preparation_task, task_id, user_input)

    return VideoPreparationResponse(
        status="started",
        task_id=task_id,
        message="Video preparation has started. Check /status/{task_id} for progress."
    )

@app.get("/status/{task_id}")
async def get_status(task_id: str):
    """
    Check the current status of any task (video generation or preparation).
    """
    if task_id not in tasks:
        raise HTTPException(status_code=404, detail="Task not found")

    return tasks[task_id]

@app.get("/tasks")
async def list_tasks():
    """
    List all current tasks with their status.
    """
    return {
        "total_tasks": len(tasks),
        "tasks": tasks
    }

@app.delete("/tasks/{task_id}")
async def delete_task(task_id: str):
    """
    Remove a task from the tracker.
    """
    if task_id not in tasks:
        raise HTTPException(status_code=404, detail="Task not found")
    
    del tasks[task_id]
    return {"message": f"Task {task_id} removed"}

@app.get("/")
async def root():
    return {
        "message": "✅ Video Assembly & Preparation API with progress tracking is running!",
        "endpoints": {
            "video_generation": "/create-video",
            "video_preparation": "/prepare-video", 
            "status_check": "/status/{task_id}",
            "list_tasks": "/tasks"
        },
        "modules_loaded": {
            "video_generation": create_video is not None,
            "video_preparation": run_crewai_video_crew is not None
        }
    }

@app.get("/health")
async def health():
    return {
        "status": "healthy", 
        "service": "Video Assembly & Preparation API",
        "modules": {
            "video_generation": create_video is not None,
            "video_preparation": run_crewai_video_crew is not None
        }
    }