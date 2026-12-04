FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PORT=7860

WORKDIR /app

# System libraries required by OpenCV & video encoding
RUN apt-get update && apt-get install -y --no-install-recommends \
    libgl1 \
    libglib2.0-0 \
    ffmpeg \
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies
COPY requirements.txt .
RUN pip install --upgrade pip && pip install -r requirements.txt

# Copy backend & ML modules
COPY server.py download_assets.py ./
COPY trackers/ ./trackers/
COPY camera_movement_estimator/ ./camera_movement_estimator/
COPY view_transformer/ ./view_transformer/
COPY team_assigner/ ./team_assigner/
COPY player_ball_assigner/ ./player_ball_assigner/
COPY speed_and_distance_estimator/ ./speed_and_distance_estimator/
COPY event_detector/ ./event_detector/
COPY reid/ ./reid/
COPY tactical_analytics/ ./tactical_analytics/
COPY utils/ ./utils/
COPY sample_match.mp4 ./

# Pre-fetch YOLOv8x-Football (best.pt), demo clip, and YOLOv8n fast weights
RUN python download_assets.py && \
    python -c "from ultralytics import YOLO; YOLO('yolov8n.pt')"

# Ensure runtime directories are writable (required for HF Spaces non-root user)
RUN mkdir -p uploads outputs stubs models data && \
    chmod -R 777 /app

EXPOSE 7860

CMD ["sh", "-c", "uvicorn server:app --host 0.0.0.0 --port ${PORT:-7860}"]
