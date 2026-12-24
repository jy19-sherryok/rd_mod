@echo off
cd /d "%~dp0"
python -B "..\development\tools\maps\taipei\editor.py" --map kinmen --open
if errorlevel 1 pause
