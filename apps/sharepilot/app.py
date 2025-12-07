
import uuid
import asyncio
from fastapi import FastAPI, BackgroundTasks, HTTPException
from pydantic import BaseModel
from typing import Dict
from fastapi.middleware.cors import CORSMiddleware
from ContentGenerator.VideoGenerator.tools.createvideo import create_video
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(
    title="Video Assembly API",
    description="FastAPI service to generate videos using VideoAssemblyTool with async progress tracking",
    version="2.0.0"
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


class VideoRequest(BaseModel):
    script_sections: list[str]
    audio_paths: list[str]
    visual_assets: list[str]
    output_path: str


async def run_video_task(task_id: str, request: VideoRequest):
    """
    Background async wrapper that updates incremental progress
    as the video generation runs.
    """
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

@app.post("/create-video")
async def generate_video(request: VideoRequest, background_tasks: BackgroundTasks):
    """
    Starts video generation asynchronously.
    Returns immediately with a task ID for progress tracking.
    """
    task_id = str(uuid.uuid4())
    tasks[task_id] = {"status": "queued"}

    # Launch background task
    background_tasks.add_task(run_video_task, task_id, request)

    return {
        "status": "started",
        "task_id": task_id,
        "message": "Video generation has started. Check /status/{task_id} for progress."
    }


@app.get("/status/{task_id}")
async def get_status(task_id: str):
    """
    Check the current status of a video generation task.
    """
    if task_id not in tasks:
        raise HTTPException(status_code=404, detail="Task not found")

    return tasks[task_id]


@app.get("/")
async def root():
    return {"message": "✅ Asynchronous Video Assembly API with progress tracking is running!"}
