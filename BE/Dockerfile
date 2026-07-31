# EchoMI Assist API / Worker
#
# API 서버와 Celery 워커가 같은 이미지를 공유하고 실행 커맨드만 다르다.
# ffmpeg는 영상 decode·poster 생성에 필요하며 기본 Python 빌드팩에는 없다.

FROM python:3.13-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# ffmpeg: 영상 처리 / ffprobe 포함
# build-essential, default-libmysqlclient-dev, pkg-config: mysqlclient 빌드용
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        ffmpeg \
        build-essential \
        default-libmysqlclient-dev \
        pkg-config \
        curl \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# 비루트 실행
RUN useradd --create-home --uid 10001 echomi \
    && chown -R echomi:echomi /app
USER echomi

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD curl -fsS http://localhost:8000/health/live || exit 1

# Cloudtype에서 워커 서비스는 이 커맨드를 아래로 덮어쓴다:
#   celery -A app.worker worker -l INFO \
#     -Q metadata,quality,segmentation,vlm,report --concurrency=2
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
