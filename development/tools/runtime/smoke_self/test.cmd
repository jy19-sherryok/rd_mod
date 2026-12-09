@echo off
setlocal
call "C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\VC\Auxiliary\Build\vcvars32.bat" >nul
if errorlevel 1 exit /b 1
set "SMOKE_TEST_BUILD=%~dp0..\..\..\build\smoke-self\tests"
if not exist "%SMOKE_TEST_BUILD%" mkdir "%SMOKE_TEST_BUILD%"
pushd "%SMOKE_TEST_BUILD%"
cl /nologo /W4 /WX /EHsc /std:c++17 /Od /RTC1 "%~dp0test_ability.cpp" /Fe:smoke_self_tests.exe
if errorlevel 1 (popd & exit /b 1)
smoke_self_tests.exe
set "SMOKE_TEST_EXIT=%ERRORLEVEL%"
popd
exit /b %SMOKE_TEST_EXIT%
