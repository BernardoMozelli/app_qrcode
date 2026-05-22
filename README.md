# Sistema Gerador de QR Code de Identificação
## Prefeitura Municipal de Santa Lúzia - MG

### Descrição
Sistema de geração de QR Code para identificação de servidores públicos, integrado com Active Directory (LDAP) com suporte a LDAPS (porta 636) e criptografia AES-256-CBC.

---

## 📋 Requisitos

- **Python 3.8+**
- **Windows 7+** (para empacotamento como .exe)
- **Acesso ao servidor Active Directory** da Prefeitura (10.1.100.2:636)

---

## 🚀 Instalação

### 1. Clonar ou extrair o projeto
```bash
cd qrcode_sistema
```

### 2. Criar ambiente virtual (recomendado)
```bash
python -m venv venv
venv\Scripts\activate  # No Windows
source venv/bin/activate  # No Linux/Mac
```

### 3. Instalar dependências
```bash
pip install -r requirements.txt
```

### 4. Configurar arquivo config.json
Edite o arquivo `config.json` com as configurações desejadas. Todas as configurações estão centralizadas neste arquivo:

```json
{
  "app": {
    "title": "Sistema de Identificação - Santa Lúzia",
    "window_width": 1200,
    "window_height": 900
  },
  "ldap": {
    "enabled": true,
    "server": "10.1.100.2",
    "port": 636,
    "user": "testesistemas@santaluzia.int",
    "password": "pmsls1st3m@s@",
    "base_dn": "dc=santaluzia,dc=int"
  },
  "security": {
    "aes_password": "sua_senha_secreta_aqui_minimo_32_caracteres"
  },
  "qrcode": {
    "base_url": "https://www.santaluzia.mg.gov.br/qrcode/"
  }
}
```

---

## ▶️ Executar a Aplicação

### Modo desenvolvimento
```bash
python main.py
```

### Empacotar como .exe (Windows)
```bash
pip install pyinstaller
pyinstaller --onefile --windowed --add-data "assets:assets" --icon=favicon.ico main.py
```

O executável será gerado em `dist/main.exe`

Ou use o script automatizado:
```bash
build.bat
```

---

## 📁 Estrutura de Arquivos

```
qrcode_sistema/
├── main.py                 # Código principal
├── config_loader.py        # Carregador de configurações
├── config.json             # Arquivo de configurações (CENTRALIZADO)
├── requirements.txt        # Dependências
├── .env                    # Configurações de backup (opcional)
├── .gitignore             # Proteção de credenciais
├── README.md              # Este arquivo
├── build.bat              # Script para gerar .exe
├── activate.sh            # Script para ativar venv (Linux/Mac)
├── assets/
│   └── logo.png           # Logo da Prefeitura
└── qrcodes_salvos/        # QR Codes gerados (criado automaticamente)
```

---

## ⚙️ Configurações (config.json)

### Seção: app
```json
"app": {
  "title": "Sistema de Identificação - Santa Lúzia",
  "window_width": 1200,
  "window_height": 900,
  "version": "1.0.0"
}
```

### Seção: ldap
```json
"ldap": {
  "enabled": true,
  "server": "10.1.100.2",
  "port": 636,
  "user": "testesistemas@santaluzia.int",
  "password": "pmsls1st3m@s@",
  "base_dn": "dc=santaluzia,dc=int",
  "protocol": "ldaps",
  "tls_version": "TLSv1.2",
  "verify_certificate": false
}
```

### Seção: security
```json
"security": {
  "aes_password": "sua_senha_secreta_aqui_minimo_32_caracteres",
  "aes_algorithm": "AES-256-CBC"
}
```

### Seção: qrcode
```json
"qrcode": {
  "base_url": "https://www.santaluzia.mg.gov.br/qrcode/",
  "version": 1,
  "error_correction": "L",
  "box_size": 10,
  "border": 4,
  "save_directory": "qrcodes_salvos"
}
```

### Seção: colors
```json
"colors": {
  "background": "#f4f6f9",
  "primary_blue": "#004b87",
  "footer_blue": "#1B3D8F",
  "orange_border": "#E8680A",
  "borders": "#d2d6de",
  "text_secondary": "#6c757d",
  "text_light": "#999999",
  "white": "#ffffff"
}
```

### Seção: layout
```json
"layout": {
  "max_width": 800,
  "header_logo_width": 140,
  "header_logo_height": 50,
  "footer_logo_width": 24,
  "footer_logo_height": 28,
  "qrcode_display_width": 220,
  "qrcode_display_height": 220
}
```

### Seção: text
Todos os textos da interface podem ser customizados:
```json
"text": {
  "header_title": "Gerador de Identificação",
  "header_subtitle": "Secretaria de Planejamento, Ciência, Tecnologia e Inovação",
  "access_button": "ACESSO 2026",
  "search_title": "Buscar Usuário",
  "search_label": "Login de Rede",
  "search_hint": "Digite seu login (sAMAccountName)",
  "search_button": "Buscar",
  "result_title": "Resultado",
  "result_name_label": "Nome Completo",
  "result_id_label": "Matrícula",
  "result_save_button": "Salvar Cópia",
  "result_print_button": "Imprimir",
  "footer_text": "Desenvolvido pela Secretaria de Planejamento, Ciência, Tecnologia e Inovação"
}
```

### Seção: messages
Todas as mensagens de erro e sucesso podem ser customizadas:
```json
"messages": {
  "error_empty_login": "Por favor, digite um login",
  "error_user_not_found": "Usuário '{login}' não encontrado no Active Directory",
  "error_account_disabled": "Conta desabilitada. Por favor, contate o departamento de TI.",
  "success_save": "QR Code salvo em: {path}",
  "success_print": "Enviado para impressão!"
}
```

---

## 🔐 Segurança

### Configurações LDAP
- **Servidor**: 10.1.100.2
- **Porta**: 636 (LDAPS - SSL/TLS)
- **Usuário**: testesistemas@santaluzia.int
- **Base DN**: dc=santaluzia,dc=int
- **Protocolo**: TLSv1.2

### Criptografia
- **Algoritmo**: AES-256-CBC
- **Chave**: Derivada via SHA-256 da senha configurada
- **IV**: Aleatório de 16 bytes
- **Encoding**: Base64

### Proteção de Dados
- **Arquivo config.json**: Contém configurações (não versionado em Git recomendado)
- **Validação LDAP**: Consulta com credenciais de serviço
- **Verificação de Status**: Detecta contas desabilitadas
- **QR Code**: Contém dados criptografados e URL verificável

---

## 🎨 Design

| Elemento | Especificação |
|----------|---------------|
| **Cores** | Azul #004b87, Fundo #f4f6f9, Bordas #d2d6de, Texto #6c757d |
| **Cabeçalho** | Logo + Título + "ACESSO 2026" em container azul |
| **Corpo** | Cards com entrada centralizada + resultado |
| **Rodapé** | Fixo com logo, borda laranja e texto |
| **Largura** | Máximo 800px |
| **Fonte** | Padrão do sistema |

---

## ⚙️ Fluxo de Funcionamento

1. **Entrada**: Usuário digita seu login (sAMAccountName)
2. **Validação LDAP**: Sistema consulta Active Directory via LDAPS
3. **Verificação de Status**: Confirma se a conta existe e está ativa
4. **Extração de Dados**: Obtém Nome Completo (displayName) e Matrícula (initials)
5. **Criptografia**: Formata "Nome|Matricula" e criptografa com AES-256-CBC
6. **Geração QR**: Cria QR Code apontando para URL + payload criptografado
7. **Salvamento**: Salva automaticamente em `qrcodes_salvos/qr_{login}.png`
8. **Exibição**: Mostra resultado com opções de salvar cópia ou imprimir

---

## 🛠️ Tratamento de Erros

| Erro | Mensagem | Ação |
|------|----------|------|
| Usuário não encontrado | "Usuário 'X' não encontrado no Active Directory" | Verificar login digitado |
| Conta desabilitada | "Conta desabilitada. Por favor, contate o departamento de TI." | Contatar TI |
| Erro LDAP | "Erro ao conectar com o servidor LDAP: ..." | Verificar conectividade |
| Erro de criptografia | "Erro ao criptografar: ..." | Verificar configuração AES |
| Erro ao salvar | "Erro ao salvar QR Code: ..." | Verificar permissões de pasta |

---

## 📦 Dependências

```
flet==0.23.1              # Interface gráfica
ldap3==2.9.1              # Integração LDAP
pycryptodome==3.19.0      # Criptografia AES-256-CBC
qrcode[pil]==7.4.2        # Geração de QR Code
python-dotenv==1.0.0      # Configurações
Pillow==10.1.0            # Processamento de imagens
```

---

## 🔄 Usando o ConfigLoader

O módulo `config_loader.py` fornece uma interface simples para acessar configurações:

```python
from config_loader import config

# Obter valor com notação de ponto
server = config.get('ldap.server')
port = config.get('ldap.port')

# Obter seção completa
ldap_config = config.get_section('ldap')

# Obter todas as configurações
all_config = config.get_all()

# Obter com valor padrão
custom_value = config.get('custom.key', 'valor_padrao')

# Recarregar configurações do arquivo
config.reload()
```

---

## 📞 Suporte

Para dúvidas ou problemas, contate o departamento de TI da Prefeitura Municipal de Santa Lúzia.

---

## 📄 Licença

Desenvolvido para uso interno da Prefeitura Municipal de Santa Lúzia - MG.

**Desenvolvido pela TI** | GESTÃO 2025 - 2028
