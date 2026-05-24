@echo off
REM build.bat — Gera o executável no Windows
REM Uso: build.bat

echo ========================================
echo   Gerador de Identificação — Build
echo   Prefeitura Municipal de Santa Luzia
echo ========================================
echo.

echo [1/4] Verificando dependencias...
pip install pyinstaller --quiet
pip install -r requirements.txt --quiet
echo       OK

echo [2/4] Limpando builds anteriores...
if exist build rmdir /s /q build
if exist dist  rmdir /s /q dist
echo       OK

echo [3/4] Gerando executavel...
pyinstaller main.spec
echo       OK

echo [4/4] Copiando config e assets...
set DIST=dist\GeradordIdentificacao

copy config.json "%DIST%\"

mkdir "%DIST%\assets" 2>nul
copy assets\logo.png    "%DIST%\assets\" 2>nul
copy assets\favicon.ico "%DIST%\assets\" 2>nul

mkdir "%DIST%\carteirinhas" 2>nul

echo.
echo ========================================
echo   Build concluido!
echo   Executavel em: dist\GeradordIdentificacao\
echo ========================================
pause
