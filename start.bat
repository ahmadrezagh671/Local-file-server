@echo off
where python >nul 2>nul
if %errorlevel%==0 (
    python "%~dp0fileserver.py" %*
) else (
    py "%~dp0fileserver.py" %*
)
pause
