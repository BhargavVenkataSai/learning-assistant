#!/bin/sh
set -e

python manage.py migrate --noinput

if [ "$(echo "${DJANGO_DEBUG:-True}" | tr '[:upper:]' '[:lower:]')" = "true" ]; then
    echo "DJANGO_DEBUG=true -> starting Django development server (auto-reload, not for production)"
    exec python manage.py runserver 0.0.0.0:8000
else
    echo "DJANGO_DEBUG=false -> starting gunicorn (production WSGI server)"
    exec gunicorn config.wsgi:application \
        --bind 0.0.0.0:8000 \
        --workers "${GUNICORN_WORKERS:-3}" \
        --access-logfile - \
        --error-logfile -
fi
