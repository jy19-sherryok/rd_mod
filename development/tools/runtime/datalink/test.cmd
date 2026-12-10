@echo off
setlocal
call "C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\VC\Auxiliary\Build\vcvars32.bat" >nul
if errorlevel 1 exit /b 1
if not exist "%~dp0..\..\..\build\datalink\tests" mkdir "%~dp0..\..\..\build\datalink\tests"
pushd "%~dp0..\..\..\build\datalink\tests"
cl /nologo /W4 /WX /EHsc /std:c++17 /Od /RTC1 "%~dp0test_policy.cpp" /Fe:test_policy.exe
if errorlevel 1 (popd & exit /b 1)
test_policy.exe
set "DATALINK_EXIT=%ERRORLEVEL%"
popd
exit /b %DATALINK_EXIT%
