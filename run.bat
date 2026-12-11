@echo off
REM Career Quest - one-click start for Windows. Python only: the React app is
REM already built into frontend\dist and is served by the API.
REM
REM Interpreter choice matters. Very new Python releases often have no binary
REM wheels for pydantic yet, so pip tries to compile from source and fails on a
REM machine without a C/Rust toolchain. We therefore look for a known-good
REM version first and only fall back to whatever is on PATH.

setlocal
cd /d "%~dp0"

set "PY="
for %%V in (3.12 3.11 3.13 3.10) do (
  if not defined PY (
    py -%%V --version >nul 2>nul && set "PY=py -%%V"
  )
)
if not defined PY (
  python --version >nul 2>nul && set "PY=python"
)
if not defined PY (
  py -3 --version >nul 2>nul && set "PY=py -3"
)
if not defined PY goto :nopython

echo Using interpreter: %PY%
%PY% --version

if not exist ".venv\Scripts\python.exe" (
  echo [1/3] Creating virtual environment...
  %PY% -m venv .venv || goto :error
)

echo [2/3] Installing dependencies...
".venv\Scripts\python.exe" -m pip install --upgrade pip --quiet
".venv\Scripts\python.exe" -m pip install -r requirements.txt --quiet || goto :pipfail

echo [3/3] Starting Career Quest on http://127.0.0.1:8000
start "" http://127.0.0.1:8000
".venv\Scripts\python.exe" -m uvicorn backend.app:app --host 127.0.0.1 --port 8000
goto :eof

:nopython
echo.
echo No usable Python was found. Install Python 3.10-3.13 from python.org and
echo tick "Add python.exe to PATH" during setup, then run this file again.
pause
exit /b 1

:pipfail
echo.
echo Installing dependencies failed. The usual cause is a Python version with
echo no prebuilt wheels for pydantic. Delete the .venv folder and run this file
echo again, or create the environment with an older interpreter:
echo     py -3.12 -m venv .venv
pause
exit /b 1

:error
echo.
echo Startup failed. See the message above.
pause
exit /b 1
