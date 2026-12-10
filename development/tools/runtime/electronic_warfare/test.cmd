@echo off
setlocal
call "C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\VC\Auxiliary\Build\vcvars32.bat" >nul
if errorlevel 1 exit /b 1
set "EW_TEST_BUILD=%~dp0..\..\..\build\electronic-warfare\tests"
if not exist "%EW_TEST_BUILD%" mkdir "%EW_TEST_BUILD%"
pushd "%EW_TEST_BUILD%"
cl /nologo /W4 /WX /EHsc /std:c++17 /Od /RTC1 "%~dp0test_policy.cpp" /Fe:ew_policy.exe
if errorlevel 1 (popd & exit /b 1)
ew_policy.exe
set "EW_RESULT=%ERRORLEVEL%"
popd
exit /b %EW_RESULT%
