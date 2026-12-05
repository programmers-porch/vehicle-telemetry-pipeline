# Throwaway image for the local demo only (not used on AWS).
FROM python:3.12-slim
WORKDIR /app
COPY api/requirements.txt api-requirements.txt
RUN pip install --no-cache-dir -r api-requirements.txt
COPY generator ./generator
COPY etl ./etl
COPY api ./api
COPY scripts ./scripts
