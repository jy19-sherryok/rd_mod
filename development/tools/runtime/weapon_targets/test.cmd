@echo off
setlocal
call "C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\VC\Auxiliary\Build\vcvars32.bat" >nul
if errorlevel 1 exit /b 1
set "WT_TEST_BUILD=%~dp0..\..\..\build\weapon-targets\tests"
if not exist "%WT_TEST_BUILD%" mkdir "%WT_TEST_BUILD%"
pushd "%WT_TEST_BUILD%"
cl /nologo /W4 /WX /EHsc /std:c++17 /Od /RTC1 "%~dp0test_policy.cpp" /Fe:test_policy.exe
if errorlevel 1 (popd & exit /b 1)
test_policy.exe
set "WT_TEST_EXIT=%ERRORLEVEL%"
popd
exit /b %WT_TEST_EXIT%
