@echo off
title Modu Reader - Publish to GitHub
cd /d "%~dp0"

echo.
echo  ================================================
echo    Modu Reader - Publish and build iOS IPA
echo  ================================================
echo.
echo  You need a GitHub account and an EMPTY repo first.
echo  See docs\08-iOS???.md (steps 1-3) if you don't.
echo.

powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0publish.ps1"

echo.
echo  ------------------------------------------------
echo  Press any key to close.
echo  ------------------------------------------------
pause >nul
