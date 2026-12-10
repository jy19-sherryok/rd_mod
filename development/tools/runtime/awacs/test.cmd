@echo off
setlocal
call "C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\VC\Auxiliary\Build\vcvars32.bat" >nul
if errorlevel 1 exit /b 1
set "AWACS_BUILD=%~dp0..\..\..\build\awacs\tests"
if not exist "%AWACS_BUILD%" mkdir "%AWACS_BUILD%"
pushd "%AWACS_BUILD%"
cl /nologo /W4 /WX /EHsc /std:c++17 /O2 "%~dp0test_policy.cpp" /Fe:test_policy.exe
if errorlevel 1 (popd & exit /b 1)
test_policy.exe
set "AWACS_RESULT=%ERRORLEVEL%"
popd
exit /b %AWACS_RESULT%
