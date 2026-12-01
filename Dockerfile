FROM python:3.10-slim

WORKDIR /code

# Install system dependencies if any are needed (e.g. git, build tools)
RUN apt-get update && apt-get install -y \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt /code/requirements.txt
RUN pip install --no-cache-dir --upgrade -r /code/requirements.txt

# Copy all project files
COPY . /code

# Set permissions for write operations (such as saving PDFs in static/ or editing config)
RUN chmod -R 777 /code

# Hugging Face Spaces expects the container to run on port 7860
CMD ["uvicorn", "backend_api:app", "--host", "0.0.0.0", "--port", "7860"]
