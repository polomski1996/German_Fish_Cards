#!/usr/bin/env bash
# Skrypt budowania (np. Render): instalacja, pliki statyczne, migracje.
set -o errexit
pip install -r requirements.txt
python manage.py collectstatic --noinput
python manage.py migrate --noinput
