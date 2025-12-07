# server/launcher.py
import threading
import uvicorn
import socket

def is_port_in_use(port: int) -> bool:
    """Check if a port is already in use."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        return s.connect_ex(("127.0.0.1", port)) == 0

def start_fastapi_server(host: str = "127.0.0.1", port: int = 8000):
    """Start FastAPI in a background thread if not already running on 127.0.0.1."""
    if is_port_in_use(port):
        print(f"⚙️ FastAPI already running on http://{host}:{port}")
        return

    def run():
        print(f"🚀 Starting FastAPI server on http://{host}:{port}")
        uvicorn.run("api:app", host=host, port=port, reload=False)

    thread = threading.Thread(target=run, daemon=True)
    thread.start()
