#!/bin/bash
# Script to run coverage correctly
python -m coverage run --source=src --omit="*/test_*.py,*/__pycache__/*" -m unittest discover -s . -p "test_*.py"
python -m coverage report --include="src/**/*.py" --omit="*/test_*.py,*/__pycache__/*" --sort=cover
python -m coverage html --include="src/**/*.py" --omit="*/test_*.py,*/__pycache__/*"
