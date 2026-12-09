@echo off
rem Komfort-Aufruf: baut den portablen Release (siehe README, Abschnitt "Selbst bauen")
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0build_release.ps1" %*
pause
