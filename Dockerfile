FROM python:3.12-slim

WORKDIR /app
COPY pyproject.toml VISION.md ARCHITECTURE.md ./
COPY src/ ./src/
COPY packages/ ./packages/
COPY products/ ./products/
COPY labs/ ./labs/
COPY site/ ./site/
COPY factory/manifest.json ./factory/manifest.json
COPY reports/canonical-expansion-index.json ./reports/canonical-expansion-index.json
COPY experiments/results/ ./experiments/results/

ENV PYTHONPATH=/app/src
EXPOSE 8080

CMD ["python3", "-m", "ai_jobs.workbench_server", "--host", "0.0.0.0", "--port", "8080"]
