@echo off
setlocal
call "C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\VC\Auxiliary\Build\vcvars32.bat" >nul
if errorlevel 1 exit /b 1
set "FPV_TEST_BUILD=%~dp0..\..\..\build\fpv\tests"
if not exist "%FPV_TEST_BUILD%" mkdir "%FPV_TEST_BUILD%"
pushd "%FPV_TEST_BUILD%"
cl /nologo /W4 /WX /EHsc /std:c++17 /Od /RTC1 "%~dp0test_controller.cpp" /Fe:fpv_tests.exe
if errorlevel 1 (popd & exit /b 1)
fpv_tests.exe
if not "%ERRORLEVEL%"=="0" (popd & exit /b 1)
if not exist "%~dp0..\..\..\build\fpv\data\fpv_data.h" (popd & exit /b 1)
cl /nologo /W4 /WX /EHsc /std:c++17 /Od /RTC1 /I "%~dp0..\..\..\build\fpv\data" "%~dp0compile_native.cpp" /Fe:fpv_native_compile.exe
set "FPV_TEST_EXIT=%ERRORLEVEL%"
popd
exit /b %FPV_TEST_EXIT%
