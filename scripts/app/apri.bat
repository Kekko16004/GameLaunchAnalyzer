@echo off
rem Apre l'app di game-launch-strategist nel browser, sull'ultimo gioco usato.
setlocal
set "APP=%~dp0..\research\app.py"
where py >nul 2>nul && (py -3 "%APP%" %* & goto fine)
where python >nul 2>nul && (python "%APP%" %* & goto fine)
echo Serve Python 3.9 o successivo: https://www.python.org/downloads/
:fine
if errorlevel 1 pause
