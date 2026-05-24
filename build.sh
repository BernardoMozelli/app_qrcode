#!/bin/bash
# build.sh — Gera o executável do Gerador de Identificação
# Uso: chmod +x build.sh && ./build.sh

set -e

echo "========================================"
echo "  Gerador de Identificação — Build"
echo "  Prefeitura Municipal de Santa Lúzia"
echo "========================================"
echo ""

# Verificar dependências
echo "[1/4] Verificando dependências..."
pip install pyinstaller --quiet
pip install -r requirements.txt --quiet
echo "      OK"

# Limpar builds anteriores
echo "[2/4] Limpando builds anteriores..."
rm -rf build/ dist/
echo "      OK"

# Gerar executável
echo "[3/4] Gerando executável..."
pyinstaller main.spec
echo "      OK"

# Copiar arquivos de configuração e assets para dist/
echo "[4/4] Copiando config e assets..."
DIST_DIR="dist/GeradordIdentificacao"

cp config.json "$DIST_DIR/"

mkdir -p "$DIST_DIR/assets"
cp assets/logo.png      "$DIST_DIR/assets/" 2>/dev/null || echo "      Aviso: logo.png não encontrado"
cp assets/favicon.ico   "$DIST_DIR/assets/" 2>/dev/null || echo "      Aviso: favicon.ico não encontrado"

mkdir -p "$DIST_DIR/carteirinhas"

echo ""
echo "========================================"
echo "  Build concluído!"
echo "  Executável em: dist/GeradordIdentificacao/"
echo ""
echo "  Estrutura gerada:"
echo "  dist/GeradordIdentificacao/"
echo "  ├── GeradordIdentificacao   (executável)"
echo "  ├── config.json             (editável)"
echo "  ├── assets/"
echo "  │   ├── logo.png"
echo "  │   └── favicon.ico"
echo "  └── carteirinhas/           (geradas automaticamente)"
echo "========================================"
