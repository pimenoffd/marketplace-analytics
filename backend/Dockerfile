FROM python:3.13-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app/backend
COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY backend/ .
COPY sql/ /app/sql/
CMD ["sh", "-ec", "python manage.py migrate --noinput && python manage.py seed_demo && python manage.py collectstatic --noinput && exec gunicorn config.wsgi:application --preload --bind 0.0.0.0:8000 --workers 2 --threads 4 --access-logfile -"]
