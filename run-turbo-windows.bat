@echo off
REM Rattle Turbo - Advanced Edition (Windows runner)
REM Turbo runs natively on Windows. The Rattle compiler itself is x86-64
REM Linux only - build/run that part inside WSL2 (Ubuntu).
setlocal
cd /d "%~dp0"
where python >nul 2>nul
if errorlevel 1 (
  echo Python not found. Install Python 3.10+ from https://www.python.org/downloads/
  echo and tick "Add python.exe to PATH", then run this again.
  pause
  exit /b 1
)
echo === Rattle Turbo doctor ===
python tools\turbo\rattle_turbo.py doctor
echo.
echo === Incremental plan for your current changes ===
python tools\turbo\rattle_turbo.py plan
echo.
echo === Fingerprint (parallel hash + cache) ===
python tools\turbo\rattle_turbo.py fingerprint
echo.
echo Done. More: python tools\turbo\rattle_turbo.py --help
echo Full upstream tree: python bootstrap.py --dry-run   (then without --dry-run)
pause
