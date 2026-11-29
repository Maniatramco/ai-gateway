# The Lapi AI gateway image: the pinned LiteLLM proxy, the alias config and the Vault entrypoint.
# Built for linux/arm64 (lapi-vm is an Ampere A1 VM) and linux/amd64.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 LITELLM_TELEMETRY=False NO_DOCS=True LITELLM_LOCAL_MODEL_COST_MAP=True \
    GATEWAY_CONFIG=/app/config.yaml GATEWAY_HOST=127.0.0.1 GATEWAY_PORT=4000

WORKDIR /app
COPY gateway/requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt && useradd --system --uid 10001 gateway
COPY gateway/config.yaml gateway/entrypoint.py VERSION /app/

USER gateway
HEALTHCHECK --interval=30s --timeout=10s --start-period=60s --retries=5 \
  CMD python -c "import os, urllib.request; urllib.request.urlopen('http://127.0.0.1:' + os.environ.get('GATEWAY_PORT', '4000') + '/health/liveliness', timeout=5)"
ENTRYPOINT ["python", "/app/entrypoint.py"]
