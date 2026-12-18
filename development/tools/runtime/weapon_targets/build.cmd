@echo off
setlocal
rem Unified offline build only: never install or launch the game here.
python "%~dp0build_data.py"
if errorlevel 1 exit /b 1
python "%~dp0verify_data.py"
if errorlevel 1 exit /b 1
call "%~dp0test.cmd" catalog
if errorlevel 1 exit /b 1
call "%~dp0..\smoke_self\build-capture.cmd" weapon-targets
if errorlevel 1 exit /b 1
call "%~dp0..\air_command\build.cmd" "%~dp0..\..\..\build\weapon-targets\NDF_Win.dat"
if errorlevel 1 exit /b 1
call "%~dp0..\special_category\build.cmd" airborne showroom
if errorlevel 1 exit /b 1
set "WEAPON_CONTROLLER_BUILD=%~dp0..\..\..\build\weapon-targets\controller"
if not exist "%WEAPON_CONTROLLER_BUILD%" mkdir "%WEAPON_CONTROLLER_BUILD%"
"%WINDIR%\Microsoft.NET\Framework64\v4.0.30319\csc.exe" /nologo /optimize+ /target:winexe /platform:x64 /utf8output /codepage:65001 /r:System.Windows.Forms.dll /r:System.Drawing.dll "/out:%WEAPON_CONTROLLER_BUILD%\RDController.exe" "%~dp0..\..\controller\Controller.cs"
if errorlevel 1 exit /b 1
python "%~dp0seal.py"
exit /b %ERRORLEVEL%
