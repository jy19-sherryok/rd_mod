@echo off
setlocal
set "PYTHONPATH=%~dp0..;%PYTHONPATH%"
python "%~dp0test_elite_fire.py"
if errorlevel 1 exit /b 1
call "C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\VC\Auxiliary\Build\vcvars32.bat" >nul
if errorlevel 1 exit /b 1
set "WT_TEST_BUILD=%~dp0..\..\..\build\weapon-targets\tests"
if not "%~2"=="" (
    if not exist "%~f2\weapon_targets_data.h" exit /b 1
    set "WT_TEST_BUILD=%~f2\tests"
)
if not exist "%WT_TEST_BUILD%" mkdir "%WT_TEST_BUILD%"
pushd "%WT_TEST_BUILD%"
cl /nologo /W4 /WX /EHsc /std:c++17 /Od /RTC1 "%~dp0test_mp_contacts.cpp" /Fe:test_mp_contacts.exe
if errorlevel 1 (popd & exit /b 1)
test_mp_contacts.exe
if errorlevel 1 (popd & exit /b 1)
cl /nologo /W4 /WX /EHsc /std:c++17 /O2 "%~dp0test_cruise.cpp" /Fe:test_cruise.exe
if errorlevel 1 (popd & exit /b 1)
test_cruise.exe
if errorlevel 1 (popd & exit /b 1)
cl /nologo /W4 /WX /EHsc /std:c++17 /Od /RTC1 "%~dp0test_airdrop.cpp" /Fe:test_airdrop.exe
if errorlevel 1 (popd & exit /b 1)
test_airdrop.exe
if errorlevel 1 (popd & exit /b 1)
cl /nologo /W4 /WX /EHsc /std:c++17 /O2 "%~dp0test_sea_purchase.cpp" /Fe:test_sea_purchase.exe
if errorlevel 1 (popd & exit /b 1)
test_sea_purchase.exe
if errorlevel 1 (popd & exit /b 1)
cl /nologo /W4 /WX /EHsc /std:c++17 /Od /RTC1 "%~dp0test_policy.cpp" /Fe:test_policy.exe
if errorlevel 1 (popd & exit /b 1)
test_policy.exe
if errorlevel 1 (popd & exit /b 1)
if /i "%~1"=="catalog" (
    cl /nologo /W4 /WX /EHsc /std:c++17 /O2 /I ".." "%~dp0test_water_speed.cpp" /Fe:test_water_speed.exe
    if errorlevel 1 (popd & exit /b 1)
    test_water_speed.exe || (popd & exit /b 1)
    cl /nologo /W4 /WX /EHsc /std:c++17 /Od /RTC1 /I ".." "%~dp0test_tag_index.cpp" /Fe:test_tag_index.exe
    if errorlevel 1 (popd & exit /b 1)
    test_tag_index.exe || (popd & exit /b 1)
    cl /nologo /W4 /WX /EHsc /std:c++17 /Od /RTC1 /I ".." /I "%~dp0..\..\..\build\fpv\data" "%~dp0test_salvo.cpp" /Fe:test_salvo.exe
    if errorlevel 1 (popd & exit /b 1)
    test_salvo.exe
)
set "WT_TEST_EXIT=%ERRORLEVEL%"
popd
exit /b %WT_TEST_EXIT%
