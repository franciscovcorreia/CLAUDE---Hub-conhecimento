@echo off
rem Gera dist\KnowledgeHub\KnowledgeHub.exe e, se o Inno Setup estiver instalado, o instalador.
cd /d "%~dp0\.."
call .venv\Scripts\activate.bat
python -m pip install pyinstaller
pyinstaller packaging\knowledge_hub.spec --noconfirm --distpath dist --workpath build || exit /b 1
where iscc >nul 2>nul && iscc packaging\installer.iss
if exist "%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe" "%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe" packaging\installer.iss
echo Concluido. Ver pasta dist.
pause
