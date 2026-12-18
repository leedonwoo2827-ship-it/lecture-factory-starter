@echo off
rem Lecture Factory - this PC only (127.0.0.1:5400). Chat, approvals, dry-run buttons.
setlocal
cd /d "%~dp0"
chcp 65001 >nul
set PYTHONIOENCODING=utf-8
set PYTHONUTF8=1
where python >nul 2>nul || (echo [!] Python 3.12+ is required. & pause & exit /b 1)
title Lecture Factory - local 5400
python -m factory.server --mode local --port 5400 %*
if errorlevel 1 pause
