# Run the maintenance assistant.
FROM python:3.12.16-slim

WORKDIR /app

COPY api/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

COPY api/ ./api/
# Shared validation contracts only; no model artifacts or training dependencies.
COPY model_service/__init__.py model_service/schemas.py ./model_service/
COPY mcp_server/__init__.py mcp_server/calculate_maintenance_priority.py ./mcp_server/

RUN useradd -u 1001 -g 0 -d /app -s /sbin/nologin appuser && \
    chgrp -R 0 /app && chmod -R g=u /app

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 HOME=/app
USER 1001
EXPOSE 8000

CMD ["python", "-m", "uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "8000"]
