@echo off
setlocal
python "%~dp0build_banks.py" %*
if errorlevel 1 exit /b 1
call "C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\VC\Auxiliary\Build\vcvars32.bat" >nul
if errorlevel 1 exit /b 1
set "AIR_BUILD=%~dp0..\..\..\build\air-command\runtime"
if not exist "%AIR_BUILD%" mkdir "%AIR_BUILD%"
pushd "%AIR_BUILD%"
cl /nologo /W4 /WX /LD /EHsc /std:c++17 /O2 /I "%AIR_BUILD%" /I "%~dp0..\..\..\build\wrg-patcher\include" "%~dp0runtime.cpp" /Fe:air_command.wrgp.dll /link /MACHINE:X86
set "AIR_BUILD_EXIT=%ERRORLEVEL%"
popd
if not "%AIR_BUILD_EXIT%"=="0" exit /b %AIR_BUILD_EXIT%
python "%~dp0seal_build.py"
exit /b %ERRORLEVEL%
