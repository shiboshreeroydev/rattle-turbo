@echo off
REM Fetch pinned anthropics/rattle (100%% same upstream) + apply Turbo overlay.
REM Usage: bootstrap-windows.bat [--profile rattle] [--dry-run]
setlocal
cd /d "%~dp0"
where python >nul 2>nul
if errorlevel 1 (
  echo Python not found. Install Python 3.10+ from https://www.python.org/downloads/
  pause
  exit /b 1
)
where git >nul 2>nul
if errorlevel 1 (
  echo Git not found. Install Git for Windows from https://git-scm.com/download/win
  pause
  exit /b 1
)
python bootstrap.py %*
pause
