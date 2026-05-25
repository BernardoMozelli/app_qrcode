@echo off
REM build.bat — Gera o executável no Windows
REM Uso: build.bat

echo ========================================
echo   Gerador de Identificacao — Build
echo   Prefeitura Municipal de Santa Luzia
echo ========================================
echo.

echo [1/5] Verificando se o Python esta instalado...
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo [!] Python nao encontrado no sistema.
    echo [!] Baixando o instalador oficial do Python 3.11 via PowerShell...
    
    powershell -Command "Invoke-WebRequest -Uri 'https://www.python.org/ftp/python/3.11.8/python-3.11.8-amd64.exe' -OutFile 'python_installer.exe'"
    
    if not exist python_installer.exe (
        echo [!] ERRO: Nao foi possivel baixar o Python. O download pode ter sido bloqueado.
        echo [!] Por favor, baixe e instale manualmente de: https://www.python.org/downloads/
        echo [!] Lembre-se de marcar a opcao "Add python.exe to PATH" durante a instalacao.
        pause
        exit /b
    )

    echo [!] Instalando Python silenciosamente (isso pode demorar alguns minutos)...
    start /wait python_installer.exe /quiet InstallAllUsers=0 PrependPath=1 Include_test=0
    del python_installer.exe
    
    echo.
    echo ===================================================================
    echo [!] INSTALACAO DO PYTHON CONCLUIDA! 
    echo [!] Por favor, FECHE esta janela e ABRA O SCRIPT NOVAMENTE 
    echo [!] para que o Windows reconheca o novo comando 'python'.
    echo ===================================================================
    pause
    exit /b
)
echo       OK (Python detectado)

echo [2/5] Verificando dependencias (isso pode demorar na primeira vez)...
pip install pyinstaller --quiet
pip install -r requirements.txt --quiet
echo       OK

echo [3/5] Limpando builds anteriores...
if exist build rmdir /s /q build
if exist dist  rmdir /s /q dist
echo       OK

echo [4/5] Gerando executavel com icone customizado...
pyinstaller --noconfirm --windowed --icon=logo.ico --name="GeradordIdentificacao" main.py
echo       OK

echo [5/5] Copiando config e assets...
set DIST=dist\GeradordIdentificacao

copy config.json "%DIST%\" >nul

mkdir "%DIST%\assets" 2>nul
copy assets\logo.png    "%DIST%\assets\" 2>nul
copy assets\favicon.ico "%DIST%\assets\" 2>nul
copy logo.ico           "%DIST%\assets\" 2>nul

REM Cria as pastas necessarias para a execucao
mkdir "%DIST%\layout" 2>nul
mkdir "%DIST%\credencials" 2>nul

echo.
echo ========================================
echo   Build concluido com sucesso!
echo   Executavel gerado na pasta: dist\GeradordIdentificacao\
echo ========================================
pause