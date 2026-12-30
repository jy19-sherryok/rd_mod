@echo off
setlocal
call "C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\VC\Auxiliary\Build\vcvars32.bat" >nul
if errorlevel 1 exit /b 1
pushd "%~dp0..\build\unfinished-business" || exit /b 1
set "INCLUDE=%~dp0..\..\development\tools\runtime\weapon_targets;%~dp0..\..\development\build\weapon-targets;%INCLUDE%"
cl /nologo /W4 /WX /EHsc /std:c++17 /O2 "%~dp0test_camera.cpp" /Fe:test_camera.exe
if errorlevel 1 exit /b 1
.\test_camera.exe
if errorlevel 1 exit /b 1
cl /nologo /W4 /WX /LD /EHsc /std:c++17 /O2 /I "%~dp0..\..\development\build\wrg-patcher\include" "%~dp0camera.cpp" /Fe:unfinished_business\ub_camera.wrgp.dll /link /MACHINE:X86 /IMPLIB:ub_camera.lib user32.lib
set "result=%errorlevel%"
popd
exit /b %result%
