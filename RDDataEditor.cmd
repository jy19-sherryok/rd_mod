@echo off
cd /d "%~dp0"
start "" pythonw "%~dp0development\tools\editor\server.py" --open
