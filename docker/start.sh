set -eu
python manage.py migrate --noinput
python manage.py init_catalog
python manage.py collectstatic --noinput
exec gunicorn config.wsgi --bind 0.0.0.0:8000 --workers 2 --access-logfile -
