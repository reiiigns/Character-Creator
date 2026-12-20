@echo off
setlocal
set "CHARACTER_PYTHON=%~dp0..\..\..\.venv\Scripts\python.exe"
if exist "%CHARACTER_PYTHON%" (
    "%CHARACTER_PYTHON%" "%~dp0build.py" %*
) else (
    python "%~dp0build.py" %*
)
exit /b %ERRORLEVEL%
