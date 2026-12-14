FROM python:3.11-slim

WORKDIR /app

COPY backend/requirements.txt ./requirements.txt
# requirements.txt is a hashed lock (uv pip compile --generate-hashes): a changed or
# substituted package fails the install.
RUN pip install --no-cache-dir --require-hashes -r requirements.txt

COPY backend/ ./

ENV PYTHONPATH=/app
EXPOSE 8000

# Readiness (database + all MCP servers up), matching docker-compose.yml.
HEALTHCHECK --start-period=180s --interval=10s --timeout=5s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health/ready', timeout=4)" || exit 1

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
