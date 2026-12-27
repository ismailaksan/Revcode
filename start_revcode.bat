@echo off
title Revcode Server
echo Starting Revcode on http://localhost:8000 ...
python -m uvicorn api.main:app --host 127.0.0.1 --port 8000
