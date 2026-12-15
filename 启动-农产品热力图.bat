@echo off
title Agri Heatmap
cd /d "D:\调研\农业"
where node >nul 2>&1
if errorlevel 1 (
  echo [ERROR] Node.js not found. Install from https://nodejs.org
  pause
  exit /b 1
)
node "D:\调研\农业\scripts\agri_heatmap\launch.mjs"
if errorlevel 1 pause
