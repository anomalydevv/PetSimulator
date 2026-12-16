@echo off
setlocal EnableExtensions
cd /d "%~dp0"

set "PYCMD="
where py >nul 2>nul
if not errorlevel 1 (
  py -3 --version >nul 2>nul
  if not errorlevel 1 set "PYCMD=py -3"
)
if not defined PYCMD (
  where python >nul 2>nul
  if not errorlevel 1 (
    python --version >nul 2>nul
    if not errorlevel 1 set "PYCMD=python"
  )
)
if not defined PYCMD (
  if exist "%LocalAppData%\Programs\Python\Python313\python.exe" set "PYCMD=%LocalAppData%\Programs\Python\Python313\python.exe"
)
if not defined PYCMD (
  if exist "%LocalAppData%\Programs\Python\Python312\python.exe" set "PYCMD=%LocalAppData%\Programs\Python\Python312\python.exe"
)
if not defined PYCMD (
  echo Python bulunamadi, otomatik kuruluyor...
  where winget >nul 2>nul
  if not errorlevel 1 (
    winget install -e --id Python.Python.3.13 --silent --accept-package-agreements --accept-source-agreements
  )
  if exist "%LocalAppData%\Programs\Python\Python313\python.exe" set "PYCMD=%LocalAppData%\Programs\Python\Python313\python.exe"
)
if not defined PYCMD (
  echo Python kurulamadi. Lutfen https://www.python.org/downloads/ adresinden kurun.
  pause
  exit /b 1
)

%PYCMD% -c "import pyray" >nul 2>nul
if errorlevel 1 (
  echo Eksik kutuphaneler kuruluyor...
  %PYCMD% -m pip install --disable-pip-version-check --quiet -r requirements.txt
  if errorlevel 1 %PYCMD% -m pip install --disable-pip-version-check --quiet raylib
)

%PYCMD% main.py
if errorlevel 1 pause
endlocal
