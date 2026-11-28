@echo off
title VA Assist Chrome Integration
echo ========================================================
echo         VA ASSIST - CHROME EXTENSION BRIDGE
echo ========================================================
echo.
echo [NOTICE] VA Assist connects directly to your already-open
echo Google Chrome browser via the VA Assist Manifest V3 Extension.
echo.
echo - VA Assist does NOT need to close or restart Google Chrome.
echo - VA Assist does NOT require remote debugging port 9222.
echo - VA Assist does NOT create or use a separate Chrome profile.
echo - All your logged-in accounts and tabs are safely preserved.
echo.
echo Architecture:
echo   Existing Chrome -^> VA Assist Extension -^> ws://127.0.0.1:8000/api/extension/ws
echo.
echo To start VA Assist, run:
echo   powershell -ExecutionPolicy Bypass -File .\Start-VA-Assist.ps1
echo.
pause
