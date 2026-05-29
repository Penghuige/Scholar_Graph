# syntax=docker/dockerfile:1
FROM python:3.12-slim

WORKDIR /app

# Install system dependencies for potential compiled packages
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Optional: install sentence-transformers + torch for neural semantic scoring
# WARNING: adds ~1-2GB to image size; app falls back to TF-IDF if unavailable
# ARG ENABLE_SENTENCE_TRANSFORMERS=false
# RUN if [ "$ENABLE_SENTENCE_TRANSFORMERS" = "true" ]; then \
#         pip install --no-cache-dir sentence-transformers==3.0.1; \
#     fi

# Copy application code
COPY app/ ./app/

# Create directories for persistent data and cache
RUN mkdir -p /app/.data /app/.cache/api-cache

# Expose uvicorn port
EXPOSE 8000

# Run uvicorn bound to 0.0.0.0 so it's reachable from other containers
CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
