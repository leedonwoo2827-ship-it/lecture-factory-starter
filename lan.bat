@echo off
rem Lecture Factory - LAN viewer (0.0.0.0:5410). Read-only: no approve, no run, no file open.
setlocal
cd /d "%~dp0"
chcp 65001 >nul
set PYTHONIOENCODING=utf-8
set PYTHONUTF8=1
where python >nul 2>nul || (echo [!] Python 3.12+ is required. & pause & exit /b 1)
title Lecture Factory - LAN view 5410
python -m factory.server --mode lan --port 5410 --no-browser %*
if errorlevel 1 pause
