FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

# Pinned deps first (cached layer), then the package itself without re-resolving.
COPY requirements.lock ./
RUN pip install -r requirements.lock

COPY pyproject.toml README.md ./
COPY src/ src/
RUN pip install --no-deps . && useradd --system --uid 10001 --no-create-home app

USER app
EXPOSE 8004

HEALTHCHECK --interval=15s --timeout=5s --retries=5 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8004/health', timeout=3)"

CMD ["uvicorn", "research_agent.server:create_app", "--factory", "--host", "0.0.0.0", "--port", "8004"]
