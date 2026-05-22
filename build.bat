@echo off
REM Script para empacotar o Sistema de QR Code como executável Windows

echo ========================================
echo Sistema Gerador de QR Code - Build
echo Prefeitura Municipal de Santa Luzia
echo ========================================
echo.

REM Verificar se Python está instalado
python --version >nul 2>&1
if errorlevel 1 (
    echo ERRO: Python não encontrado. Instale Python 3.8+
    pause
    exit /b 1
)

REM Verificar se PyInstaller está instalado
pip show pyinstaller >nul 2>&1
if errorlevel 1 (
    echo Instalando PyInstaller...
    pip install pyinstaller
)

echo.
echo Gerando executável...
echo.

REM Criar executável
pyinstaller --onefile ^
    --windowed ^
    --add-data "assets:assets" ^
    --icon=favicon.ico ^
    --name "QRCode_SantaLuzia" ^
    --distpath "./dist" ^
    main.py

if errorlevel 1 (
    echo ERRO ao gerar executável
    pause
    exit /b 1
)

echo.
echo ========================================
echo Executável criado com sucesso!
echo Localização: dist/QRCode_SantaLuzia.exe
echo ========================================
pause
