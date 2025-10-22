#!/usr/bin/env bash
echo "Building finedu_backend..."
pip install -r requirements.txt
python manage.py collectstatic --noinput
python manage.py migrate