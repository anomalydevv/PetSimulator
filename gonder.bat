@echo off
rem gonder.bat - PetSimulator'i GIT OLMADAN GitHub REST API ile yukler.
rem Sifre calisirken sorulur; kasada saklanmaz.
rem Kullanim: gonder.bat
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0gonder.ps1" %*
pause
