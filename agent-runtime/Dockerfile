FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

COPY pyproject.toml ./
COPY src ./src

RUN pip install --upgrade pip && pip install .

RUN useradd --create-home --uid 10001 appuser \
    && mkdir -p /data \
    && chown -R appuser:appuser /app /data

USER appuser

ENV EGID_AGENT_AUDIT_DB=/data/egid0-agent-audit.sqlite3
VOLUME ["/data", "/backups"]
EXPOSE 8080

CMD ["python", "-m", "egid_agents.supervisor"]
