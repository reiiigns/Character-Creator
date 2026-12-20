@echo off
setlocal
set "CHARACTER_PYTHON=%~dp0..\..\.venv\Scripts\python.exe"
if exist "%CHARACTER_PYTHON%" (
    "%CHARACTER_PYTHON%" "%~dp0build_face.py" %*
) else (
    python "%~dp0build_face.py" %*
)
exit /b %ERRORLEVEL%
