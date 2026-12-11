@echo off
setlocal
call "C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\VC\Auxiliary\Build\vcvars32.bat" >nul
if errorlevel 1 exit /b 1
set "LOITERING_TEST_BUILD=%~dp0..\..\..\build\loitering-tests"
if not exist "%LOITERING_TEST_BUILD%" mkdir "%LOITERING_TEST_BUILD%"
cl /nologo /W4 /WX /EHsc /std:c++17 /O2 "%~dp0test_policy.cpp" /Fo:"%LOITERING_TEST_BUILD%\policy.obj" /Fe:"%LOITERING_TEST_BUILD%\policy.exe"
if errorlevel 1 exit /b 1
"%LOITERING_TEST_BUILD%\policy.exe"
exit /b %ERRORLEVEL%
