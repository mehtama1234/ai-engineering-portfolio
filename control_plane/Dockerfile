FROM python:3.12-slim

WORKDIR /app
COPY . /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app:/app/src

EXPOSE 8090
CMD ["python3", "control_plane/server.py", "--host", "0.0.0.0", "--port", "8090"]
