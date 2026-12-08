FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY core/ ./core/
COPY web/ ./web/
COPY platforms/ ./platforms/
COPY config/accounts.example.yaml ./config/accounts.example.yaml
COPY skills/ ./skills/
COPY start.sh README.md LICENSE COMMERCIAL_LICENSE.md ./

RUN chmod +x ./start.sh && mkdir -p /app/runtime

EXPOSE 8787

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
  CMD python3 -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8787/health', timeout=3)"

CMD ["python3", "core/agent_cli.py", "serve", "--host", "0.0.0.0", "--port", "8787"]
