@echo off
cd /d "%~dp0"
call ScholarIQ.bat --setup-agent
exit /b %errorlevel%
