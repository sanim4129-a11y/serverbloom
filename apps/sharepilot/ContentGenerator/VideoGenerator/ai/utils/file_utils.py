# utils/file_utils.py
import os
import re
import datetime
import unicodedata

def safe_filename(title: str, ext: str = "") -> str:
    """Return a sanitized filename safe on Windows/macOS/Linux with timestamp."""
    if not title:
        title = "untitled"
    name = unicodedata.normalize("NFKD", title)
    # remove illegal characters for Windows and common problematic chars
    name = re.sub(r'[<>:"/\\|?*]', '', name)
    # replace whitespace with underscore
    name = re.sub(r'\s+', '_', name.strip())
    # limit length
    name = name[:80]
    timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    if ext:
        ext = ext.lstrip('.')
        return f"{name}_{timestamp}.{ext}"
    return f"{name}_{timestamp}"

def ensure_folders(base: str = "outputs") -> dict:
    """Create and return a set of folders used by the pipeline."""
    folders = {
        "base": base,
        "json": os.path.join(base, "json"),
        "audio": os.path.join(base, "audio"),
        "video": os.path.join(base, "video"),
        "temp": os.path.join(base, "tmp"),
        "logs": os.path.join("data", "logs"),
    }
    # create subfolders for organization
    sub = {
        "planning": os.path.join(folders["json"], "planning"),
        "script": os.path.join(folders["json"], "script"),
        "research": os.path.join(folders["json"], "research"),
        "narration": os.path.join(folders["audio"], "narration"),
        "assembly": os.path.join(folders["video"], "assembly"),
    }
    folders.update(sub)
    for p in folders.values():
        os.makedirs(p, exist_ok=True)
    return folders
