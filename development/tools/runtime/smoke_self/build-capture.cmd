@echo off
setlocal
call "C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\VC\Auxiliary\Build\vcvars32.bat" >nul
if errorlevel 1 exit /b 1
set "SMOKE_CAPTURE_FLAGS="
set "SMOKE_CAPTURE_SOURCE=%~dp0capture.cpp"
set "SMOKE_CAPTURE_BUILD=%~dp0..\..\..\build\smoke-self\capture"
if /i "%~1"=="proof" (
    set "SMOKE_CAPTURE_FLAGS=/DSMOKE_CREATE_PROOF"
    set "SMOKE_CAPTURE_BUILD=%~dp0..\..\..\build\smoke-self\capture-proof"
)
if /i "%~1"=="unit-proof" (
    set "SMOKE_CAPTURE_FLAGS=/DSMOKE_UNIT_PROOF"
    set "SMOKE_CAPTURE_BUILD=%~dp0..\..\..\build\smoke-self\capture-unit-proof"
)
if /i "%~1"=="ability" (
    set "SMOKE_CAPTURE_SOURCE=%~dp0runtime.cpp"
    set "SMOKE_CAPTURE_BUILD=%~dp0..\..\..\build\smoke-self\ability"
)
if /i "%~1"=="fpv" (
    set "SMOKE_CAPTURE_SOURCE=%~dp0runtime.cpp"
    set "SMOKE_CAPTURE_FLAGS=/DRD_FPV /I %~dp0..\..\..\build\fpv\data"
    set "SMOKE_CAPTURE_BUILD=%~dp0..\..\..\build\fpv\runtime"
)
if /i "%~1"=="missile" (
    set "SMOKE_CAPTURE_SOURCE=%~dp0runtime.cpp"
    set "SMOKE_CAPTURE_FLAGS=/DRD_FPV /DRD_MISSILES /I %~dp0..\..\..\build\fpv\data /I %~dp0..\..\..\build\missile\data"
    set "SMOKE_CAPTURE_BUILD=%~dp0..\..\..\build\missile\runtime"
)
if /i "%~1"=="awacs" (
    set "SMOKE_CAPTURE_SOURCE=%~dp0runtime.cpp"
    set "SMOKE_CAPTURE_FLAGS=/DRD_FPV /DRD_AWACS /I %~dp0..\..\..\build\fpv\data /I %~dp0..\..\..\build\awacs\data"
    set "SMOKE_CAPTURE_BUILD=%~dp0..\..\..\build\awacs\runtime"
)
if /i "%~1"=="ew" (
    set "SMOKE_CAPTURE_SOURCE=%~dp0runtime.cpp"
    set "SMOKE_CAPTURE_FLAGS=/DRD_FPV /DRD_AWACS /DRD_EW /I %~dp0..\..\..\build\fpv\data /I %~dp0..\..\..\build\awacs\data /I %~dp0..\..\..\build\electronic-warfare"
    set "SMOKE_CAPTURE_BUILD=%~dp0..\..\..\build\electronic-warfare\runtime"
)
if /i "%~1"=="air-ew" (
    set "SMOKE_CAPTURE_SOURCE=%~dp0runtime.cpp"
    set "SMOKE_CAPTURE_FLAGS=/DRD_FPV /DRD_AWACS /DRD_EW /DRD_AIR_EW /I %~dp0..\..\..\build\airborne-ew /I %~dp0..\..\..\build\fpv\data /I %~dp0..\..\..\build\electronic-warfare"
    set "SMOKE_CAPTURE_BUILD=%~dp0..\..\..\build\airborne-ew\runtime"
)
if /i "%~1"=="firefighter" (
    set "SMOKE_CAPTURE_SOURCE=%~dp0runtime.cpp"
    set "SMOKE_CAPTURE_FLAGS=/DRD_FPV /DRD_AWACS /DRD_EW /DRD_AIR_EW /DRD_FIREFIGHTER /I %~dp0..\..\..\build\firefighter /I %~dp0..\..\..\build\fpv\data /I %~dp0..\..\..\build\electronic-warfare"
    set "SMOKE_CAPTURE_BUILD=%~dp0..\..\..\build\firefighter\runtime"
)
if /i "%~1"=="illumination" (
    set "SMOKE_CAPTURE_SOURCE=%~dp0runtime.cpp"
    set "SMOKE_CAPTURE_FLAGS=/DRD_FPV /DRD_AWACS /DRD_EW /DRD_AIR_EW /DRD_FIREFIGHTER /DRD_ILLUMINATION /I %~dp0..\..\..\build\illumination /I %~dp0..\..\..\build\fpv\data /I %~dp0..\..\..\build\electronic-warfare"
    set "SMOKE_CAPTURE_BUILD=%~dp0..\..\..\build\illumination\runtime"
)
if /i "%~1"=="datalink" (
    set "SMOKE_CAPTURE_SOURCE=%~dp0runtime.cpp"
    set "SMOKE_CAPTURE_FLAGS=/DRD_FPV /DRD_AWACS /DRD_EW /DRD_AIR_EW /DRD_FIREFIGHTER /DRD_ILLUMINATION /DRD_DATALINK /I %~dp0..\..\..\build\datalink /I %~dp0..\..\..\build\fpv\data /I %~dp0..\..\..\build\electronic-warfare"
    set "SMOKE_CAPTURE_BUILD=%~dp0..\..\..\build\datalink\runtime"
)
if /i "%~1"=="engineer" (
    set "SMOKE_CAPTURE_SOURCE=%~dp0runtime.cpp"
    set "SMOKE_CAPTURE_FLAGS=/DRD_FPV /DRD_AWACS /DRD_EW /DRD_AIR_EW /DRD_FIREFIGHTER /DRD_ILLUMINATION /DRD_DATALINK /DRD_ENGINEER /I %~dp0..\..\..\build\engineer /I %~dp0..\..\..\build\fpv\data /I %~dp0..\..\..\build\electronic-warfare"
    set "SMOKE_CAPTURE_BUILD=%~dp0..\..\..\build\engineer\runtime"
)
if /i "%~1"=="datalink-revision" (
    set "SMOKE_CAPTURE_SOURCE=%~dp0runtime.cpp"
    set "SMOKE_CAPTURE_FLAGS=/DRD_FPV /DRD_AWACS /DRD_EW /DRD_AIR_EW /DRD_FIREFIGHTER /DRD_ILLUMINATION /DRD_DATALINK /DRD_ENGINEER /DRD_DATALINK_REVISION /I %~dp0..\..\..\build\datalink-revision /I %~dp0..\..\..\build\fpv\data /I %~dp0..\..\..\build\electronic-warfare"
    set "SMOKE_CAPTURE_BUILD=%~dp0..\..\..\build\datalink-revision\runtime"
)
if /i "%~1"=="fpv-variants" (
    set "SMOKE_CAPTURE_SOURCE=%~dp0runtime.cpp"
    set "SMOKE_CAPTURE_FLAGS=/DRD_FPV /DRD_AWACS /DRD_EW /DRD_AIR_EW /DRD_FIREFIGHTER /DRD_ILLUMINATION /DRD_DATALINK /DRD_ENGINEER /DRD_FPV_VARIANTS /I %~dp0..\..\..\build\fpv-variants /I %~dp0..\..\..\build\fpv\data /I %~dp0..\..\..\build\electronic-warfare"
    set "SMOKE_CAPTURE_BUILD=%~dp0..\..\..\build\fpv-variants\runtime"
)
if /i "%~1"=="weapon-targets" (
    set "SMOKE_CAPTURE_SOURCE=%~dp0runtime.cpp"
    set "SMOKE_CAPTURE_FLAGS=/DRD_FPV /DRD_AWACS /DRD_EW /DRD_AIR_EW /DRD_FIREFIGHTER /DRD_ILLUMINATION /DRD_DATALINK /DRD_ENGINEER /DRD_FPV_VARIANTS /DRD_WEAPON_TARGETS /DRD_MISSILES /DRD_LOITERING /I %~dp0..\..\..\build\weapon-targets /I %~dp0..\..\..\build\fpv\data /I %~dp0..\..\..\build\electronic-warfare"
    set "SMOKE_CAPTURE_BUILD=%~dp0..\..\..\build\weapon-targets\runtime"
)
if /i "%~1:%~2"=="weapon-targets:ordnance60" (
    set "SMOKE_CAPTURE_FLAGS=/I %~dp0..\..\..\build\weapon-targets\ordnance60 %SMOKE_CAPTURE_FLAGS%"
    set "SMOKE_CAPTURE_BUILD=%~dp0..\..\..\build\weapon-targets\ordnance60\runtime"
)
set "RD_STAGED_HEADERS="
if /i "%~1:%~2"=="weapon-targets:artillery" set "RD_STAGED_HEADERS=1"
if /i "%~1:%~2"=="weapon-targets:strike-vision" set "RD_STAGED_HEADERS=1"
if /i "%~1:%~2"=="weapon-targets:zubr-motion" set "RD_STAGED_HEADERS=1"
if /i "%~1:%~2"=="weapon-targets:combat-update" set "RD_STAGED_HEADERS=1"
if defined RD_STAGED_HEADERS (
    if not exist "%~f3\weapon_targets_data.h" exit /b 1
    if not exist "%~f3\datalink_data.h" exit /b 1
    set "SMOKE_CAPTURE_FLAGS=/I "%~f3" %SMOKE_CAPTURE_FLAGS%"
    set "SMOKE_CAPTURE_BUILD=%~f3\runtime"
)
if not exist "%SMOKE_CAPTURE_BUILD%" mkdir "%SMOKE_CAPTURE_BUILD%"
pushd "%SMOKE_CAPTURE_BUILD%"
cl /nologo /W4 /WX /LD /EHsc /std:c++17 /O2 %SMOKE_CAPTURE_FLAGS% /I "%~dp0..\..\..\build\wrg-patcher\include" "%SMOKE_CAPTURE_SOURCE%" /Fe:smoke_capture.wrgp.dll /link /MACHINE:X86
set "SMOKE_CAPTURE_EXIT=%ERRORLEVEL%"
popd
exit /b %SMOKE_CAPTURE_EXIT%
