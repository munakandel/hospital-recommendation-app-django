#!/usr/bin/env bash
# Render build script: runs on every deploy.
set -o errexit

pip install -r requirement.txt
python manage.py collectstatic --no-input
python manage.py migrate --no-input
python manage.py seed_hospitals      # loads data only if the table is empty
python manage.py create_demo_user    # uses DEMO_USERNAME / DEMO_PASSWORD
