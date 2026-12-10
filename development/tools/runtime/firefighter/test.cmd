@echo off
setlocal
call "C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\VC\Auxiliary\Build\vcvars32.bat" >nul
if errorlevel 1 exit /b 1
set "FIREFIGHTER_TEST=%~dp0..\..\..\build\firefighter\tests"
if not exist "%FIREFIGHTER_TEST%" mkdir "%FIREFIGHTER_TEST%"
pushd "%FIREFIGHTER_TEST%"
cl /nologo /W4 /WX /EHsc /std:c++17 /Od /RTC1 "%~dp0test_policy.cpp" /Fe:firefighter_policy.exe
if errorlevel 1 (popd & exit /b 1)
firefighter_policy.exe
set "FIREFIGHTER_RESULT=%ERRORLEVEL%"
popd
exit /b %FIREFIGHTER_RESULT%
