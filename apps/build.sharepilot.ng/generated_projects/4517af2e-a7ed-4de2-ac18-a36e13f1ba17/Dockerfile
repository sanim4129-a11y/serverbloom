# Use an official Python runtime as a parent image
FROM python:3.10-slim-buster

# Set the working directory in the container
WORKDIR /app

# Install any needed packages specified in requirements.txt
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy the entire backend application code into the container
COPY backend/ ./backend/

# Expose the port the app runs on
EXPOSE 8000

# Define environment variables for production
ENV PYTHONUNBUFFERED=1
ENV APP_ENV=production

# Run the application using uvicorn
# Use 0.0.0.0 to make the server accessible from outside the container
CMD ["uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "8000"]