@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"
if not exist "%~dp0release\RDController.exe" (
  echo 未找到 release\RDController.exe，请先构建发布包。
  pause
  exit /b 1
)
start "" "%~dp0release\RDController.exe" %*
