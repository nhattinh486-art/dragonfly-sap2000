@echo off
chcp 65001 >nul
title Cai dat Dragonfly SAP2000 Plugin cho Antigravity
echo ============================================================
echo   DRAGONFLY - SAP2000 Multi-Agent Automation Installer
echo ============================================================
echo.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0install.ps1"
echo.
pause
