@echo off
rem Instalacao a partir do codigo-fonte (requer Python 3.10 ou superior instalado).
setlocal
cd /d "%~dp0\.."
where py >nul 2>nul && (set PY=py -3) || (set PY=python)
echo A criar ambiente Python local em .venv ...
%PY% -m venv .venv || goto erro
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip
python -m pip install -e . || goto erro
python -m pip install pywin32
echo.
echo Instalacao concluida. Para iniciar: scripts\executar.bat
goto fim
:erro
echo Ocorreu um erro na instalacao.
:fim
pause
