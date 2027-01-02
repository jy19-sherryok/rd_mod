@echo off
setlocal
call "C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\VC\Auxiliary\Build\vcvars32.bat" >nul
if errorlevel 1 exit /b 1
set "MISSILE_TEST_BUILD=%~dp0..\..\..\build\missile\tests"
if not exist "%MISSILE_TEST_BUILD%" mkdir "%MISSILE_TEST_BUILD%"
pushd "%MISSILE_TEST_BUILD%"
cl /nologo /W4 /WX /EHsc /std:c++17 /Od /RTC1 "%~dp0test_trajectory.cpp" /Fe:missile_tests.exe
if errorlevel 1 (popd & exit /b 1)
missile_tests.exe
if errorlevel 1 (popd & exit /b 1)
cl /nologo /W4 /WX /EHsc /std:c++17 /Od /RTC1 "%~dp0test_retarget.cpp" /Fe:retarget_tests.exe
if errorlevel 1 (popd & exit /b 1)
retarget_tests.exe
if errorlevel 1 (popd & exit /b 1)
if exist "..\data\missile_data.h" (
    cl /nologo /W4 /WX /EHsc /std:c++17 /Od /RTC1 /I "..\data" "%~dp0test_guidance.cpp" /Fe:guidance_tests.exe
    if errorlevel 1 (popd & exit /b 1)
    guidance_tests.exe || (popd & exit /b 1)
)
set "MISSILE_TEST_EXIT=%ERRORLEVEL%"
popd
exit /b %MISSILE_TEST_EXIT%
