@echo off
setlocal
set "PY=D:\SoftWare\Anaconda\workspace\.conda\envs\agent\python.exe"
if not exist "%PY%" (echo Conda agent Python not found. & exit /b 1)
"%PY%" -B -X utf8 "%~dp0guided_gui.py" %*
exit /b %errorlevel%
