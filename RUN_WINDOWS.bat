@echo off
cd /d "%~dp0"
echo Installing project dependencies...
call npm install
if errorlevel 1 goto error
call npm run install:all
if errorlevel 1 goto error
echo Starting FOODIE AI. Keep this window open.
call npm run dev
goto end
:error
echo Setup failed. Check your Node.js installation and internet connection.
:end
pause
