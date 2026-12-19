@echo off
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0Link-Account.ps1" -Config "%~dp0config.json"
if errorlevel 1 pause
