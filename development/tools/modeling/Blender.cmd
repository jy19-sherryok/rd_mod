@echo off
setlocal
set "BLENDER_USER_RESOURCES=%~dp0blender-profile"
start "" "%~dp0blender-4.5.17-windows-x64\blender.exe" %*
