@echo off
setlocal
call "C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\VC\Auxiliary\Build\vcvars32.bat" >nul
if errorlevel 1 exit /b 1
set "AIR_EW_TEST=%~dp0..\..\..\build\airborne-ew\tests"
if not exist "%AIR_EW_TEST%" mkdir "%AIR_EW_TEST%"
pushd "%AIR_EW_TEST%"
cl /nologo /W4 /WX /EHsc /std:c++17 /Od /RTC1 "%~dp0test_policy.cpp" /Fe:air_ew_policy.exe
if errorlevel 1 (popd & exit /b 1)
air_ew_policy.exe
set "AIR_EW_RESULT=%ERRORLEVEL%"
popd
exit /b %AIR_EW_RESULT%
