FROM python:3.10-slim

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    gcc \
    postgresql-client \
    && rm -rf /var/lib/apt/lists/*

# Copy dependency files
COPY pyproject.toml ./
COPY packages ./packages

# Install Python dependencies
RUN pip install --no-cache-dir -e ".[dev]"

# Copy application code
COPY packages /app/packages
COPY apps/worker /app/apps/worker
COPY alembic /app/alembic
COPY alembic.ini /app/
COPY scripts /app/scripts

# Health check (worker doesn't have HTTP endpoint, check process)
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD pgrep -f "apps.worker.main" || exit 1

# Run the worker
CMD ["python", "-m", "apps.worker.main"]
