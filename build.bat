@echo off
setlocal

title Build - Gerador de Identificacao

echo ========================================
echo   Gerador de Identificacao - Build
echo   Prefeitura Municipal de Santa Luzia
echo ========================================
echo.

set ROOT=%~dp0
cd /d "%ROOT%"

REM ==================================================
REM [1/5] VERIFICAR PYTHON
REM ==================================================

echo [1/5] Verificando se o Python esta instalado...

python --version >nul 2>&1

if errorlevel 1 (
    echo.
    echo [!] Python nao encontrado. Baixando Python 3.11...
    powershell -Command "Invoke-WebRequest -Uri 'https://www.python.org/ftp/python/3.11.8/python-3.11.8-amd64.exe' -OutFile 'python_installer.exe'"
    if not exist python_installer.exe (
        echo [ERRO] Nao foi possivel baixar o Python.
        pause
        exit /b 1
    )
    start /wait python_installer.exe /quiet InstallAllUsers=0 PrependPath=1 Include_test=0
    del python_installer.exe
    echo Python instalado. Feche e execute build.bat novamente.
    pause
    exit /b 0
)

echo       OK
echo.

REM ==================================================
REM [2/5] CRIAR VENV ISOLADO
REM Necessario para isolar do flet 0.84 instalado no sistema
REM ==================================================

echo [2/5] Criando ambiente virtual isolado...

if exist build_venv rmdir /s /q build_venv

python -m venv build_venv

if errorlevel 1 (
    echo [ERRO] Falha ao criar venv.
    pause
    exit /b 1
)

echo       Instalando dependencias...

build_venv\Scripts\python.exe -m pip install --upgrade pip --quiet

build_venv\Scripts\python.exe -m pip install pyinstaller --quiet

if exist requirements.txt (
    build_venv\Scripts\python.exe -m pip install -r requirements.txt --quiet
)

if errorlevel 1 (
    echo [ERRO] Falha ao instalar dependencias.
    pause
    exit /b 1
)

echo       OK
echo.

REM ==================================================
REM [3/5] LIMPAR BUILDS ANTIGOS
REM ==================================================

echo [3/5] Limpando builds anteriores...

if exist build rmdir /s /q build
if exist dist  rmdir /s /q dist
if exist __pycache__ rmdir /s /q __pycache__

echo       OK
echo.

REM ==================================================
REM [4/5] PREPARAR ICONE E GERAR EXECUTAVEL
REM ==================================================

echo [4/5] Preparando icone...

build_venv\Scripts\python.exe -c "from PIL import Image; img=Image.open('icon.png').convert('RGBA'); img.save('icon.ico', format='ICO', sizes=[(256,256),(128,128),(64,64),(48,48),(32,32),(16,16)])" 2>nul

if not exist icon.ico (
    if exist assets\favicon.ico (
        copy /Y assets\favicon.ico icon.ico >nul
        echo       Usando favicon.ico como icone.
    ) else (
        echo       [AVISO] icon.png nao encontrado. Usando padrao do Flet.
    )
)

echo [4/5] Gerando executavel com suporte a DPI awareness...

REM CORREÇÃO: Adicionar --manifest=manifest.xml para DPI awareness no Windows
build_venv\Scripts\python.exe -m PyInstaller ^
--noconfirm ^
--clean ^
--windowed ^
--icon=icon.ico ^
--version-file=version_info.txt ^
--name=GeradordeCredenciais ^
--add-data "config.json;." ^
--add-data "assets;assets" ^
--manifest=manifest.xml ^
--hidden-import=numpy ^
--hidden-import=PIL ^
--hidden-import=PIL.Image ^
--hidden-import=PIL.ImageDraw ^
--hidden-import=PIL.ImageFont ^
--hidden-import=Crypto ^
--hidden-import=Crypto.Cipher ^
--hidden-import=Crypto.Cipher.AES ^
--hidden-import=Crypto.Util.Padding ^
--hidden-import=ldap3 ^
--hidden-import=flet ^
--hidden-import=flet_core ^
--hidden-import=qrcode ^
--hidden-import=qrcode.image.pil ^
main.py

if errorlevel 1 (
    echo.
    echo [ERRO] Falha ao gerar executavel.
    echo.
    pause
    exit /b 1
)

echo       OK
echo.

REM ==================================================
REM [5/5] COPIAR ARQUIVOS
REM ==================================================

echo [5/5] Copiando arquivos...

set DIST=dist\GeradordeCredenciais

if not exist "%DIST%" (
    echo [ERRO] Pasta dist nao encontrada.
    pause
    exit /b 1
)

if exist config.json         copy /Y config.json "%DIST%\" >nul
if exist version_info.txt    copy /Y version_info.txt "%DIST%\" >nul

mkdir "%DIST%\assets" 2>nul

if exist assets\logo.png              copy /Y assets\logo.png "%DIST%\assets\" >nul
if exist assets\favicon.ico           copy /Y assets\favicon.ico "%DIST%\assets\" >nul
if exist assets\template_credencial.png copy /Y assets\template_credencial.png "%DIST%\assets\" >nul

if exist icon.png (
    copy /Y icon.png "%DIST%\assets\favicon.png" >nul
)

mkdir "%DIST%\credenciais" 2>nul

REM Limpar venv de build
if exist build_venv rmdir /s /q build_venv

echo.
echo ========================================
echo   BUILD CONCLUIDO COM SUCESSO!
echo ========================================
echo.
echo Executavel em: %DIST%
echo.
echo IMPORTANTE:
echo - Certifique-se de que o arquivo manifest.xml esta na raiz do projeto
echo - A pasta 'credenciais' sera criada automaticamente ao gerar credenciais
echo - Teste em diferentes escalas de DPI (100%%, 125%%, 150%%, 200%%)
echo.

pause
