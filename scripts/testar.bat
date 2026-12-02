@echo off
cd /d "%~dp0\.."
call .venv\Scripts\activate.bat
python -m pip install pytest
python -m pytest
pause
