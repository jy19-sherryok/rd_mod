@echo off
setlocal
call "C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\VC\Auxiliary\Build\vcvars32.bat" >nul
if errorlevel 1 exit /b 1
set "SPECIAL_BUILD=%~dp0..\..\..\build\special-category\runtime"
if not exist "%SPECIAL_BUILD%" mkdir "%SPECIAL_BUILD%"
pushd "%SPECIAL_BUILD%"
cl /nologo /W4 /WX /LD /EHsc /std:c++17 /O2 /I "%~dp0..\..\..\build\wrg-patcher\include" "%~dp0runtime.cpp" /Fe:special_category.wrgp.dll /link /MACHINE:X86
set "SPECIAL_BUILD_EXIT=%ERRORLEVEL%"
popd
exit /b %SPECIAL_BUILD_EXIT%
