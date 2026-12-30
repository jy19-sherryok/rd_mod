@echo off
setlocal
rem Supply the matching integrated header directory and a fresh development/build directory.
if "%~2"=="" exit /b 1
set "ARTILLERY_ORIGINAL=%~f1"
set "ARTILLERY_STAGE=%~f2"
set "PYTHONDONTWRITEBYTECODE=1"
pushd "%~dp0.." || exit /b 1
python -B -m weapon_targets.artillery_overlay "%ARTILLERY_ORIGINAL%" "%ARTILLERY_STAGE%"
if errorlevel 1 goto failed
call "%~dp0test.cmd" catalog "%ARTILLERY_STAGE%"
if errorlevel 1 goto failed
call "%~dp0..\smoke_self\build-capture.cmd" weapon-targets artillery "%ARTILLERY_STAGE%"
if errorlevel 1 goto failed
popd
exit /b 0
:failed
popd
exit /b 1
