@echo off
cd /d "%~dp0"
where py >nul 2>nul && (py -3 dbtr_guidato.py %*) || (python dbtr_guidato.py %*)
pause
