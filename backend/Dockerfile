FROM python:3.12-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

# Install system dependencies for psycopg2 and PostgreSQL clients
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libpq-dev \
    gcc \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY . .
RUN chmod +x docker-entrypoint.sh

EXPOSE 8000

# DJANGO_DEBUG=True (the default) runs the Django dev server for local
# development/hot-reload; DJANGO_DEBUG=False switches to gunicorn for
# production. See docker-entrypoint.sh.
ENTRYPOINT ["./docker-entrypoint.sh"]
