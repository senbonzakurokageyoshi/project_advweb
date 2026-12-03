FROM python:3.13-slim AS base

WORKDIR /app

# Install dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy source
COPY . .

# Create non-root user
RUN useradd -m appuser && \
    mkdir -p /data/videos && \
    chown -R appuser:appuser /app /data/videos

USER appuser

EXPOSE 8000

CMD ["sh", "-c", "alembic upgrade head && python seed_users.py && uvicorn main:app --host 0.0.0.0 --port 8000"]
