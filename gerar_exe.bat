@echo off
rem Gera dist\TechSync.exe. O executavel nao vai para o Git.
cd /d "%~dp0"
set TCL_LIBRARY=
set TK_LIBRARY=
if "%PYTHON%"=="" set PYTHON=py -3
%PYTHON% -m PyInstaller --version >nul 2>nul || %PYTHON% -m pip install pyinstaller
%PYTHON% -m PyInstaller --noconfirm --clean --onefile --windowed --name TechSync --icon assets\techsync.ico --add-data "assets;assets" --add-data "LICENSE;." --add-data "NOTICE;." main.py
