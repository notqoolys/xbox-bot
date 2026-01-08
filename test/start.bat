@echo off
title GT-FINDER PRO // DEBUG
chcp 65001 >nul

echo Installing requirements...
py -m pip install --upgrade pip --quiet
py -m pip install pywebview requests pillow --quiet

echo.
echo Running start.py (debug)...
echo -------------------------------------------------
py start.py
echo -------------------------------------------------
echo.
pause
