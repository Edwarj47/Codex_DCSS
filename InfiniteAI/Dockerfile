FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    INFINITEAI_ROOT=/app \
    INFINITEAI_MODE=docker \
    MACHINE_ID=docker

WORKDIR /app

RUN apt-get update \
    && apt-get install -y --no-install-recommends libgomp1 \
    && rm -rf /var/lib/apt/lists/*

COPY tools ./tools
COPY mcp_servers ./mcp_servers
COPY scripts ./scripts
COPY requirements.txt ./requirements.txt
COPY bin ./bin
COPY config/mcp.toml ./config/mcp.toml
COPY config/system_prompt.md ./config/system_prompt.md
COPY README.txt ./README.txt

RUN python -m pip install --no-cache-dir -r /app/requirements.txt \
    && chmod +x /app/scripts/entrypoint.sh /app/bin/llama-server-linux-cpu

ENTRYPOINT ["/app/scripts/entrypoint.sh"]
