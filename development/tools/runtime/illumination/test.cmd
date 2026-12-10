@echo off
setlocal
call "C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\VC\Auxiliary\Build\vcvars32.bat" >nul
if errorlevel 1 exit /b 1
set "ILLUMINATION_TEST=%~dp0..\..\..\build\illumination\tests"
if not exist "%ILLUMINATION_TEST%" mkdir "%ILLUMINATION_TEST%"
pushd "%ILLUMINATION_TEST%"
cl /nologo /W4 /WX /EHsc /std:c++17 /Od /RTC1 "%~dp0test_policy.cpp" /Fe:illumination_policy.exe
if errorlevel 1 (popd & exit /b 1)
illumination_policy.exe
set "ILLUMINATION_RESULT=%ERRORLEVEL%"
popd
exit /b %ILLUMINATION_RESULT%
