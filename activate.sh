#!/bin/bash
# Script para ativar o ambiente virtual no Linux/Mac

cd "$(dirname "$0")" || exit
source venv/bin/activate
echo "✅ Ambiente virtual ativado!"
echo "Python: $(python --version)"
echo "Localização: $(which python)"
echo ""
echo "Para executar a aplicação, digite: python main.py"
