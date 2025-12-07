FROM python:3.10-slim

WORKDIR /app

COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY backend/ ./backend

EXPOSE 25000

CMD ["uvicorn", "backend.routes.api:app", "--host", "0.0.0.0", "--port", "25000"]
