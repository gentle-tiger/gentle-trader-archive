@echo off
chcp 65001 >nul
title Gentle Trader
cd /d "%~dp0backend"

poetry install --no-interaction --quiet || (pause & exit /b 1)
poetry run uvicorn app.main:app --host 127.0.0.1 --port 8000
pause
