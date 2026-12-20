@echo off
setlocal
call "C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\VC\Auxiliary\Build\vcvars32.bat" >nul
if errorlevel 1 exit /b 1
set "SPECIAL_BUILD=%~dp0..\..\..\build\special-category\runtime"
set "CATEGORY_FLAGS="
if /i "%~1"=="airborne" (
    set "SPECIAL_BUILD=%~dp0..\..\..\build\weapon-targets\runtime"
    set "CATEGORY_FLAGS=/DRD_AIRBORNE"
    if /i "%~2"=="showroom" set "CATEGORY_FLAGS=/DRD_AIRBORNE /DRD_SHOWROOM /DRD_INFANTRY_FIRE /DRD_ANTIAIR"
)
if not exist "%SPECIAL_BUILD%" mkdir "%SPECIAL_BUILD%"
pushd "%SPECIAL_BUILD%"
if /i "%~2"=="showroom" (
    cl /nologo /W4 /WX /EHsc /std:c++17 /O2 /I ".." "%~dp0test_showroom.cpp" /Fe:test_showroom.exe
    if errorlevel 1 (popd & exit /b 1)
    test_showroom.exe
    if errorlevel 1 (popd & exit /b 1)
    cl /nologo /W4 /WX /EHsc /std:c++17 /O2 /I ".." "%~dp0test_infantry.cpp" /Fe:test_infantry.exe
    if errorlevel 1 (popd & exit /b 1)
    test_infantry.exe
    if errorlevel 1 (popd & exit /b 1)
)
cl /nologo /W4 /WX /LD /EHsc /std:c++17 /O2 %CATEGORY_FLAGS% /I "%~dp0..\..\..\build\weapon-targets" /I "%~dp0..\..\..\build\wrg-patcher\include" "%~dp0runtime.cpp" /Fe:special_category.wrgp.dll /link /MACHINE:X86
set "SPECIAL_BUILD_EXIT=%ERRORLEVEL%"
popd
exit /b %SPECIAL_BUILD_EXIT%
