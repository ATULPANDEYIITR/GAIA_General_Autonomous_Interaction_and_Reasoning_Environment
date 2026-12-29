FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    GAIA_HOST=0.0.0.0 \
    GAIA_PORT=8000 \
    GAIA_DATABASE_PATH=/app/data/gaia.sqlite3

WORKDIR /app
RUN groupadd --system --gid 10001 gaia \
    && useradd --system --uid 10001 --gid gaia --home-dir /app gaia \
    && mkdir -p /app/data \
    && chown -R gaia:gaia /app

COPY --chown=gaia:gaia . /app
USER 10001:10001

EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/health/ready', timeout=3).read()" || exit 1

CMD ["python", "main.py"]
