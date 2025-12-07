cd "C:\Users\USER PC\Desktop\sharepilot\ContentGenerator\VideoGenerator\ai"
python .py
main
cd C:\Users\USER PC\Desktop\sharepilot\
python -m ContentGenerator.VideoGenerator.ai.main

& .\venv\Scripts\Activate.ps1

uvicorn app:app --reload

python test.py

python resource_monitor.py

# Create virtual environment
python3.13 -m venv myenv

# Activate it
source myenv/bin/activate

# Install packages
pip install -r requirements.txt

# Deactivate when done
deactivate

cd /home/apps/sharepilot/ContentGenerator/VideoGenerator/ai
PYTHONPATH=/home/apps/sharepilot python main.py