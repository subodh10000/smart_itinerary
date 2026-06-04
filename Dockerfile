# Neptou FastAPI — deploy to Render, Railway, Fly.io, etc.
FROM python:3.12-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY neptou_api ./neptou_api

ENV PORT=8000
EXPOSE 8000

CMD uvicorn neptou_api.main:app --host 0.0.0.0 --port ${PORT:-8000}
