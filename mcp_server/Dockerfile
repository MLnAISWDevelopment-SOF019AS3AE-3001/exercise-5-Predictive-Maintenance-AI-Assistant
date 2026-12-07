# Build the MCP server image from the project folder.
FROM python:3.12.16-slim

WORKDIR /app

COPY mcp_server/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

COPY mcp_server/ ./mcp_server/
# Only the model's input rules are needed here.
COPY model_service/__init__.py model_service/schemas.py ./model_service/

RUN useradd -u 1001 -g 0 -d /app -s /sbin/nologin appuser && \
    chgrp -R 0 /app && chmod -R g=u /app

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 HOME=/app
USER 1001
EXPOSE 8000

CMD ["python", "-m", "mcp_server.server"]
