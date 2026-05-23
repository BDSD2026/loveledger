FROM python:3.11-slim

WORKDIR /app

# System deps
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Install Node from official binary (for frontend build)
RUN curl -fsSL https://nodejs.org/dist/v20.18.0/node-v20.18.0-linux-x64.tar.xz | tar -xJ -C /opt \
    && ln -s /opt/node-v20.18.0-linux-x64/bin/node /usr/local/bin/node \
    && ln -s /opt/node-v20.18.0-linux-x64/bin/npm /usr/local/bin/npm

# Backend
COPY pyproject.toml ./
COPY backend ./backend
COPY scripts ./scripts
RUN pip install --no-cache-dir -e ".[dev]" && pip install --no-cache-dir hiero-sdk-python

# Frontend
COPY frontend ./frontend
RUN cd frontend && npm install --silent && npm run build

# Serve frontend static via FastAPI in production mode
ENV LOVELEDGER_SERVE_FRONTEND=1

EXPOSE 8000

CMD ["uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "8000"]
