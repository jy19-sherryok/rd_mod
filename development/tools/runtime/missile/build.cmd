@echo off
setlocal
python "%~dp0build_data.py" %*
if errorlevel 1 exit /b 1
python "%~dp0verify_data.py"
if errorlevel 1 exit /b 1
call "%~dp0test.cmd"
if errorlevel 1 exit /b 1
python "%~dp0test_deployment.py"
if errorlevel 1 exit /b 1
call "%~dp0..\smoke_self\build-capture.cmd" missile
if errorlevel 1 exit /b 1
python "%~dp0seal_candidate.py"
exit /b %ERRORLEVEL%
