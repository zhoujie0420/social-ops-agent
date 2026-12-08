FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY core/ ./core/
COPY web/ ./web/
COPY platforms/ ./platforms/
COPY config/accounts.example.yaml ./config/accounts.example.yaml
COPY skills/ ./skills/
COPY start.sh README.md LICENSE ./

RUN chmod +x ./start.sh && mkdir -p /app/runtime

EXPOSE 8787

CMD ["python3", "core/agent_cli.py", "serve", "--host", "0.0.0.0", "--port", "8787"]
