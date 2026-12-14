@echo off
setlocal
chcp 65001 >nul
set "PYTHONUTF8=1"
cd /d "%~dp0"
set "EXE=%LOCALAPPDATA%\Programs\Python\Python311\python.exe"
if not exist "%EXE%" set "EXE=python"
"%EXE%" development\tools\campaign\campaign_editor.py %*
if errorlevel 1 pause
