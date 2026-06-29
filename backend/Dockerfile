# backend/Dockerfile
#
# This file tells Docker how to build our API server image.
# Think of it as a recipe: start with a base, add ingredients, run commands.

# STAGE: Use Python 3.11 on slim Debian (not Alpine for Python - see note below)
FROM python:3.11-slim

# WHY python:3.11-slim instead of python:3.11-alpine?
# Alpine uses musl libc instead of glibc. Many Python packages (numpy, pandas,
# scikit-learn) have pre-built wheels for glibc but NOT for musl. On Alpine,
# pip has to compile them from source, which takes 10+ minutes and often fails.
# slim = Debian-based, glibc, pre-built wheels install in seconds.
# Interview tip: This shows you understand the difference between OS-level
# C libraries and how they affect Python package installation.

# Set working directory inside the container
WORKDIR /app

# Prevent Python from writing .pyc files and enable unbuffered output
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
# PYTHONDONTWRITEBYTECODE: Don't create __pycache__ folders (cleaner container).
# PYTHONUNBUFFERED: Print statements appear immediately in Docker logs
# instead of being buffered. Critical for debugging - without this,
# your print() and logging calls might not show up until the buffer fills.

# Install system dependencies needed by our Python packages
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*
# build-essential: C compiler (needed by some Python packages during pip install)
# libpq-dev: PostgreSQL client library (needed by psycopg2/asyncpg)
# rm -rf /var/lib/apt/lists/*: Cleans up apt cache to keep image small.
# This is a Docker best practice - every unnecessary byte in your image
# slows down deployment.

# Copy requirements first (Docker layer caching optimization)
COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

# WHY copy requirements.txt BEFORE the rest of the code?
# Docker builds images in layers. Each instruction creates a layer.
# If a layer hasn't changed, Docker uses the cached version.
# By copying requirements.txt first:
#   - If you only changed Python code (not dependencies), Docker reuses
#     the pip install layer (which takes minutes) and only re-copies code.
#   - If you added a new package to requirements.txt, Docker rebuilds
#     from the COPY requirements.txt step onward.
# This is called "layer caching" and it makes rebuilds go from 5 minutes to 5 seconds.

# Copy the rest of the application code
COPY . .

# Expose the port (documentation - doesn't actually open the port)
EXPOSE 8000

# Default command (can be overridden in docker-compose.yml)
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
