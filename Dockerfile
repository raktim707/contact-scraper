FROM python:3.11-slim

# System deps for lxml (optional but recommended)
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential libxml2-dev libxslt1-dev gcc && \
    rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Python deps
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# App code
COPY . .

# Non-root user (safer)
RUN useradd -m appuser
USER appuser

# App listens on 5000 internally
EXPOSE 5000

# Gunicorn for production; 2-4 workers is fine for lightweight IO tasks
# Bind to all interfaces so Traefik can reach it on the Docker network.
CMD ["gunicorn", "-w", "3", "-k", "gthread", "--threads", "8", "--timeout", "60", \
     "--bind", "0.0.0.0:5000", "app:app"]
