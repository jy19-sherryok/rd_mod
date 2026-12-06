@echo off
setlocal
chcp 65001 >nul
set "PYTHONUTF8=1"
cd /d "%~dp0"
if exist "%USERPROFILE%\AppData\Local\Programs\Python\Python311\python.exe" (
  "%USERPROFILE%\AppData\Local\Programs\Python\Python311\python.exe" "%~dp0development\tools\editor\launch.py" %*
  if errorlevel 1 goto failed
  exit /b 0
)
if exist "%SystemRoot%\py.exe" (
  "%SystemRoot%\py.exe" -3.11 "%~dp0development\tools\editor\launch.py" %*
  if errorlevel 1 goto failed
  exit /b 0
)
echo 未找到 Python 3.11。请先安装 Python 3.11，再运行此入口。
:failed
echo.
echo 启动未完成。详细日志：%~dp0development\logs\editor\
pause
exit /b 1
