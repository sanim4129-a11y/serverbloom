cd "C:\Users\USER PC\Desktop\sharepilot\ContentGenerator\VideoGenerator\ai"
python .py
main
cd C:\Users\USER PC\Desktop\sharepilot
python -m ContentGenerator.VideoGenerator.ai.main

& .\venv\Scripts\Activate.ps1

uvicorn app:app --reload

python test.py

MODE=dev READ_ONLY=false docker compose --profile dev up
wsl --shutdown
