# tasks.py - validated task stubs (v1.2.3)
import os, json
from crewai import Task
from agents import (
    planner_agent, script_writer_agent, media_research_agent, media_collector_agent,
    narration_agent, video_assembly_agent
)
from utils.file_utils import ensure_folders, safe_filename

FOLDERS = ensure_folders()

def save_json(data, folder, prefix):
    filename = safe_filename(prefix, 'json')
    path = os.path.join(folder, filename)
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    return path

def validate_and_store(output, stage):
    """Validate naive JSON-like output and persist to stage folder."""
    folder_map = {
        'planning': FOLDERS['planning'],
        'script': FOLDERS['script'],
        'research': FOLDERS['research'],
        'narration': FOLDERS['narration'],
        'assembly': FOLDERS['assembly'],
    }
    folder = folder_map.get(stage, FOLDERS['base'])
    # try to coerce strings to JSON if possible
    data = output
    if isinstance(output, str):
        try:
            data = json.loads(output)
        except Exception:
            data = {'content': output}
    path = save_json(data, folder, stage + '_output')
    print(f"[STORE] ✅ {stage} output saved to: {path}")
    return path

planning_task = Task(
    description="Analyze user input and create a structured outline.",
    expected_output="Strictly Structured, correct JSON (without * or # or anything that can may hiders subsequent analysis) outline with sections, title, and summary.",
    agent=planner_agent,
    output_file=os.path.join(FOLDERS['planning'], 'planning_output.json')
)

script_task = Task(
    description="Expand outline into a complete script with narration and visuals.",
    expected_output="Structured script, strictly correct JSON (without * or # or anything that can may hiders subsequent analysis)",
    agent=script_writer_agent,
    output_file=os.path.join(FOLDERS['script'], 'script_output.json')
)

research_task = Task(
    description="Gather supporting facts, visuals, and references for each section.",
    expected_output="References, fact checks, and suggested visuals,  in a structured, strictly correct JSON (without * or # or anything that can may hiders subsequent analysis)",
    agent=media_research_agent,
    output_file=os.path.join(FOLDERS['research'], 'research_output.json')
)

media_collector_task = Task(
    description="organize, download, arrange,store (write) supporting content (facts, charts, stock images, "
        "and clips) using MediaAssetCollectorTool.",
    expected_output="file system that contains all the assets",
    agent=media_collector_agent,
    output_file=FOLDERS['assets']
)

narration_task = Task(
    description="Generate narration audio files, one per section.",
    expected_output="Audio files saved under outputs/audio/narration/.",
    agent=narration_agent,
    output_file=FOLDERS['narration']
)

assembly_task = Task(
    description="Assemble the final video using narration, visuals, and script.",
    expected_output="Final MP4 and metadata JSON (Structured, strictly correct JSON (without * or # or anything that can may hiders subsequent analysis)) under outputs/video/assembly/.",
    agent=video_assembly_agent,
    output_file=os.path.join(FOLDERS['assembly'], 'final_video.mp4')
)
