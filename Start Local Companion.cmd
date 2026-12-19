@echo off
cd /d "%~dp0"
python tools\restore_local_native_audio.py
python helper\server.py
pause
