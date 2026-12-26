# Builds the dashboard, then serves it together with the API on port 8000.
#   docker build -t nexus .
#   docker run --rm -p 127.0.0.1:8000:8000 -v nexus-data:/app/data nexus
FROM node:22-slim AS dashboard
WORKDIR /app/dashboard
COPY dashboard/package.json dashboard/package-lock.json ./
RUN npm ci
COPY dashboard/ ./
RUN npm run build

FROM python:3.12-slim
WORKDIR /app
COPY pyproject.toml ./
COPY nexus ./nexus
COPY api ./api
COPY scenarios ./scenarios
RUN pip install --no-cache-dir -e .
COPY --from=dashboard /app/dashboard/dist ./dashboard/dist
RUN useradd --create-home nexus && mkdir data && chown nexus data
USER nexus
EXPOSE 8000
# Hosting services choose the port through PORT.
CMD ["sh", "-c", "exec python -m uvicorn api.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
