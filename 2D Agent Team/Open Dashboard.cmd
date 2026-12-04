@echo off
cd /d "%~dp0"
python "Dashboard\app.py"
if errorlevel 1 pause
