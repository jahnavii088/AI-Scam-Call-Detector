FROM python:3.12-slim
WORKDIR /srv
RUN apt-get update && apt-get install -y --no-install-recommends libsndfile1 libgomp1 ffmpeg && rm -rf /var/lib/apt/lists/*
COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd -m sentry && mkdir /data && chown sentry /data
COPY backend backend
COPY ai ai
ENV DATA_DIR=/data PYTHONUNBUFFERED=1 HF_HOME=/data/models
USER sentry
CMD ["uvicorn","backend.app.main:app","--host","0.0.0.0","--port","8000"]
