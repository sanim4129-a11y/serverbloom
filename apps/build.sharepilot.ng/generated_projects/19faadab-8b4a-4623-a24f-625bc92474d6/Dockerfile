# Stage 1: Build Stage
FROM python:3.10-slim-buster AS builder

WORKDIR /app

# Install build dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    gcc \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements file and install dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Stage 2: Final Stage
FROM python:3.10-slim-buster AS final

WORKDIR /app

# Copy only the installed packages from the builder stage
COPY --from=builder /usr/local/lib/python3.10/site-packages /usr/local/lib/python3.10/site-packages

# Copy application code
COPY . .

# Expose the port the app runs on
EXPOSE 8000

# Set environment variables for production
ENV PYTHONUNBUFFERED=1
ENV APP_ENV=production

# Command to run the application
CMD ["/bin/bash", "./scripts/start.sh"]