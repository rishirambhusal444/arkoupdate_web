@echo off
cd /d "%~dp0"
"backend\.venv\Scripts\python.exe" -B collector\desktop.py
if errorlevel 1 pause
