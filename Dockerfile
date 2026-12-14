FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends gcc default-libmysqlclient-dev pkg-config && rm -rf /var/lib/apt/lists/*
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
# Generate the initial/updated app migration from the checked-in models.
RUN python manage.py makemigrations portal --noinput
RUN python manage.py collectstatic --noinput
# Apply migrations on every release; Django records applied migrations and skips them on later starts.
CMD ["sh","-c","python manage.py migrate --noinput && python manage.py ensure_member_registration_schema && python manage.py ensure_admin_group && python manage.py ensure_site_settings_schema && python manage.py ensure_thrift_schema && gunicorn config.wsgi:application --bind 0.0.0.0:${PORT:-8000}"]
