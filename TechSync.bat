@echo off
cd /d "%~dp0"
where pyw >nul 2>nul
if errorlevel 1 (start "" pythonw main.py) else (start "" pyw -3 main.py)
