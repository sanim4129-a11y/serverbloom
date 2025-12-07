# pipeline.py - utilities for logging and loading latest outputs
import os, json
from datetime import datetime
from utils.file_utils import ensure_folders

FOLDERS = ensure_folders()

LOG_PATH = os.path.join(FOLDERS['logs'], 'pipeline.log')
os.makedirs(os.path.dirname(LOG_PATH), exist_ok=True)

def log_event(stage, message):
    timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    entry = f"[{timestamp}] [{stage}] {message}"
    print(entry)
    with open(LOG_PATH, 'a', encoding='utf-8') as f:
        f.write(entry + '\n')

def load_latest_json(folder_path):
    files = [f for f in os.listdir(folder_path) if f.endswith('.json')]
    if not files:
        return {}
    latest = max(files, key=lambda f: os.path.getctime(os.path.join(folder_path, f)))
    path = os.path.join(folder_path, latest)
    with open(path, 'r', encoding='utf-8') as f:
        return json.load(f)
