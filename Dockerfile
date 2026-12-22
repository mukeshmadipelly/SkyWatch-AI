# Stage 1: Build React SPA
FROM node:22-alpine AS frontend-build
WORKDIR /app/frontend
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

# Stage 2: Lightweight CPU-only FastAPI runtime (no OpenCV/torch/ffmpeg in image)
FROM python:3.12-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app/backend \
    SENTINEL_DB_PATH=/app/backend/data/sentinel.db

COPY backend/requirements.txt ./backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt

COPY backend/sentinel ./backend/sentinel
COPY backend/media ./backend/media
COPY --from=frontend-build /app/frontend/dist ./frontend/dist

RUN mkdir -p /app/backend/data
EXPOSE 8000

CMD ["sh", "-c", "uvicorn sentinel.api:app --host 0.0.0.0 --port ${PORT:-8000}"]
