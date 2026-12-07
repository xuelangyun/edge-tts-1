FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    EDGE_TTS_HOST=0.0.0.0 \
    EDGE_TTS_PORT=8080

WORKDIR /app
COPY pyproject.toml README.md LICENSE gpl-3.0.txt ./
COPY src ./src

RUN pip install --no-cache-dir .

EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/healthz', timeout=3)"

CMD ["edge-tts-web"]
