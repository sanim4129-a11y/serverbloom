# ---------- BUILDER STAGE ----------
FROM python:3.13.7-slim AS builder

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

WORKDIR /app

# Fix HTTPS issues — Debian slim uses .sources file
RUN sed -i 's|http://|https://|g' /etc/apt/sources.list.d/debian.sources \
 && apt-get update \
 && apt-get install -y --no-install-recommends \
       build-essential gcc git ffmpeg libsndfile1 libgl1 \
       libglib2.0-0 libsm6 libxext6 curl ca-certificates \
 && rm -rf /var/lib/apt/lists/*

# Install Python dependencies
COPY requirements.txt .
RUN python -m venv /opt/venv \
 && . /opt/venv/bin/activate \
 && pip install --upgrade pip \
 && pip install --no-cache-dir -r requirements.txt

# ---------- RUNTIME STAGE ----------
FROM python:3.13.7-slim AS runtime

ARG MODE=prod

# Fix HTTPS repo issues here too
RUN sed -i 's|http://|https://|g' /etc/apt/sources.list.d/debian.sources \
 && apt-get update \
 && apt-get install -y --no-install-recommends \
       ffmpeg libsndfile1 libgl1 libglib2.0-0 libsm6 libxext6 \
 && rm -rf /var/lib/apt/lists/*

# Copy Python venv from builder
COPY --from=builder /opt/venv /opt/venv

ENV PATH="/opt/venv/bin:$PATH" \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

WORKDIR /app

# Copy your app code
COPY . .

EXPOSE 12000

CMD if [ "$MODE" = "dev" ]; then \
        uvicorn app:app --host 0.0.0.0 --port 12000 --reload; \
    elif [ "$MODE" = "test" ]; then \
        pytest; \
    else \
        uvicorn app:app --host 0.0.0.0 --port 12000; \
    fi