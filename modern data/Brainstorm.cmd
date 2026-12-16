@echo off
setlocal
if "%~1"=="" echo Restarting Brainstorm...
if exist "%~dp0runtime\python\python.exe" (
  "%~dp0runtime\python\python.exe" -B "%~dp0brainstorm\launch.py" %*
  if errorlevel 1 goto failed
  exit /b 0
)
where py >nul 2>nul
if not errorlevel 1 (
  py -3 -B "%~dp0brainstorm\launch.py" %*
  if errorlevel 1 goto failed
  exit /b 0
)
echo Bundled Python is missing. Please extract the entire modern data folder.
:failed
echo Check the message above and "%~dp0.local\brainstorm-server.log".
pause
exit /b 1
