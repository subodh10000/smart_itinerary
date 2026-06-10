# Neptou FastAPI — deploy to Render, Railway, Fly.io, etc.
FROM python:3.12-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY neptou_api ./neptou_api

ENV PORT=8000
EXPOSE 8000

# --proxy-headers: trust X-Forwarded-For from Render's proxy so per-IP
# rate limiting sees real client IPs instead of the proxy address.
CMD uvicorn neptou_api.main:app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers --forwarded-allow-ips '*'
