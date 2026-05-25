# Sistema de Identificação — Prefeitura Municipal de Santa Lúzia

> Gerador de credenciais funcionais digitais com QR Code, integração com Active Directory e suporte a layout personalizado.

![Versão](https://img.shields.io/badge/versão-1.0.0-blue)
![Python](https://img.shields.io/badge/python-3.10+-green)
![Flet](https://img.shields.io/badge/flet-0.23.1-orange)
![Licença](https://img.shields.io/badge/licença-interno-gray)

---

## Sumário

- [Visão Geral](#visão-geral)
- [Funcionalidades](#funcionalidades)
- [Requisitos](#requisitos)
- [Instalação](#instalação)
- [Configuração](#configuração)
- [Uso](#uso)
- [Layout Personalizado](#layout-personalizado)
- [Criptografia e QR Code](#criptografia-e-qr-code)
- [Estrutura do Projeto](#estrutura-do-projeto)
- [Gerar Executável](#gerar-executável)
- [Integração WordPress](#integração-wordpress)

---

## Visão Geral

O **Sistema de Identificação** é uma aplicação desktop desenvolvida para a Secretaria Municipal de Planejamento, Ciência, Tecnologia e Inovação de Santa Lúzia - MG. Permite gerar credenciais funcionais digitais para servidores municipais, com QR Code de verificação de autenticidade.

```
Busca no AD → Dados do servidor → Foto → Credencial PNG + QR Code
                                              ↓
                          QR Code aponta para página de verificação WordPress
```

---

## Funcionalidades

- Busca de servidores via **Active Directory** (LDAP/LDAPS)
- Geração de **credencial funcional em PNG** (300 DPI)
- **QR Code** com payload criptografado (AES-256-CBC)
- **Layout padrão** gerado via Pillow ou **layout personalizado** via PNG
- **Detecção automática** de cor do texto conforme luminosidade do template
- Posicionamento visual interativo dos campos no template
- Modo de teste offline com usuários fictícios
- Servidor HTTP local para servir credenciais na rede interna
- Impressão do QR Code via diálogo do sistema

---

## Requisitos

- Python 3.10 ou superior
- Acesso à rede do Active Directory (para uso em produção)

### Dependências Python

```
flet==0.23.1
ldap3==2.9.1
pycryptodome==3.19.0
qrcode[pil]==7.4.2
python-dotenv==1.0.0
Pillow==10.1.0
numpy>=1.24.0
```

---

## Instalação

```bash
# Clonar repositório
git clone https://github.com/BernardoMozelli/app_qrcode.git
cd app_qrcode

# Criar ambiente virtual
python -m venv venv
source venv/bin/activate        # Linux/Mac
venv\Scripts\activate           # Windows

# Instalar dependências
pip install -r requirements.txt

# Executar
python main.py
```

---

## Configuração

Todas as configurações ficam em **`config.json`** — editável sem tocar no código.

### Seções principais

#### `app`
```json
"app": {
  "title": "Sistema de Identificação - Santa Lúzia",
  "window_width": 1200,
  "window_height": 900,
  "modo_teste": false,
  "servidor_port": 8765
}
```

| Campo | Descrição |
|---|---|
| `modo_teste` | `true` para funcionar sem conexão com o AD |
| `servidor_port` | Porta do servidor HTTP local de credenciais |

#### `ldap`
```json
"ldap": {
  "server": "10.1.100.2",
  "port": 636,
  "user": "usuario@dominio.int",
  "password": "senha",
  "base_dn": "dc=dominio,dc=int",
  "protocol": "ldaps",
  "ou_raiz": "SantaLuzia"
}
```

| Campo | Descrição |
|---|---|
| `ou_raiz` | Nome da OU raiz do domínio (ignorada ao extrair secretaria) |
| `protocol` | `ldaps` (porta 636) ou `ldap` (porta 389) |

#### `security`
```json
"security": {
  "aes_password": "sua_senha_aqui",
  "aes_algorithm": "AES-256-CBC"
}
```

> A `aes_password` deve ser idêntica à configurada no WordPress para que a descriptografia funcione.

#### `qrcode`
```json
"qrcode": {
  "base_url": "https://www.santaluzia.mg.gov.br/info-credencial/",
  "box_size": 10,
  "border": 4
}
```

#### `credencial` (coordenadas do template personalizado)
```json
"credencial": {
  "foto":       { "x": 30,  "y": 160, "w": 200, "h": 260 },
  "nome":       { "x": 260, "y": 165, "tamanho": 18, "negrito": true  },
  "matricula":  { "x": 260, "y": 210, "tamanho": 16, "negrito": true  },
  "secretaria": { "x": 260, "y": 248, "tamanho": 13, "negrito": false },
  "data":       { "x": 260, "y": 280, "tamanho": 11, "negrito": false },
  "qrcode":     { "x": 820, "y": 160, "w": 160,  "h": 160 }
}
```

---

## Uso

### Fluxo normal (com AD)

1. Abra o sistema
2. Digite o login de rede do servidor (`sAMAccountName`)
3. Clique em **Buscar**
4. Verifique os dados retornados do AD
5. Clique em **Continuar → Adicionar Foto**
6. Selecione a foto (JPG/PNG) ou pule para usar placeholder
7. Clique em **Gerar Credencial**
8. O QR Code é exibido na tela para escaneamento
9. A credencial PNG é salva em `credenciais/credencial_login.png`

### Modo de teste (sem AD)

No `config.json`, ative:
```json
"app": { "modo_teste": true }
```

Logins disponíveis para teste:
- `bmozelli` — Bernardo Mozelli de Medeiros
- `teste` — Usuário de Teste Silva
- Qualquer outro login gera um usuário fictício genérico

---

## Layout Personalizado

O sistema suporta dois modos de layout:

### Modo Padrão
Gerado automaticamente via Pillow com a identidade visual da Prefeitura de Santa Lúzia (barra tricolor, logo, rodapé).

### Modo Template
Permite usar qualquer PNG como base da credencial.

**Configurar pelo app:**
1. Clique no ícone ⚙️ no canto direito do header
2. Clique em **Carregar Template PNG** (recomendado: 1011×636px)
3. Selecione o campo a posicionar (Foto, Nome, Matrícula, etc.)
4. Clique na imagem para marcar a posição
   - Campos de texto: **1 clique** define a posição
   - Foto e QR Code: **2 cliques** definem a área (canto superior-esquerdo → inferior-direito)
5. Ajuste tamanho e negrito da fonte
6. Clique **Salvar Coordenadas** — grava no `config.json`

**Detecção automática de cor:** o sistema analisa a luminosidade da região onde o texto será renderizado e automaticamente usa texto claro em fundos escuros e texto escuro em fundos claros.

**Template file:** `assets/template_credencial.png`

---

## Criptografia e QR Code

### Algoritmo

- **Cifra:** AES-256-CBC
- **Chave:** primeiros 32 bytes da senha (preenchida com `\0` se necessário)
- **IV:** 16 bytes aleatórios por geração
- **Encode:** Base64 URL-safe

### Payload

```
Nome Completo|Matrícula
```

### URL do QR Code

```
BASE_URL + base64_urlsafe(IV + AES(payload))
```

Exemplo:
```
https://www.santaluzia.mg.gov.br/info-credencial/ABEiM0RVZn...
```

### Descriptografia (Python)

```python
import hashlib, base64
from Crypto.Cipher import AES
from Crypto.Util.Padding import unpad

def descriptografar(payload, senha):
    chave   = senha.encode('utf-8').ljust(32, b'\x00')[:32]
    raw     = base64.urlsafe_b64decode(payload + '==')
    iv      = raw[:16]
    cifrado = raw[16:]
    dados   = unpad(AES.new(chave, AES.MODE_CBC, iv).decrypt(cifrado), 16)
    return dados.decode('utf-8')  # "Nome|Matricula"
```

---

## Estrutura do Projeto

```
app_qrcode/
├── main.py                  # Aplicação principal (interface Flet)
├── gerador_credencial.py    # Geração da credencial PNG
├── config_loader.py         # Loader de configurações (config.json + .env)
├── config.json              # Configurações editáveis
├── requirements.txt         # Dependências Python
├── main.spec                # Configuração PyInstaller
├── build.sh                 # Script de build Linux
├── build.bat                # Script de build Windows
├── README.md                # Este arquivo
├── assets/
│   ├── logo.png             # Logo da Prefeitura
│   ├── favicon.ico          # Ícone para rodapé
│   └── template_credencial.png  # Template personalizado (opcional)
├── credenciais/             # Credenciais geradas (criada automaticamente)
└── qrcodes_salvos/          # QR Codes salvos (criada automaticamente)
```

---

## Gerar Executável

### Linux
```bash
chmod +x build.sh
./build.sh
```

### Windows
```
build.bat
```

O executável ficará em `dist/GeradordIdentificacao/`.

**Distribuir:**
```
GeradordIdentificacao/
├── GeradordIdentificacao    # executável
├── config.json              # editável pelo usuário
└── assets/
    ├── logo.png
    └── favicon.ico
```

> Após distribuir, o usuário pode editar o `config.json` com qualquer editor de texto para ajustar servidor LDAP, URL do QR Code, etc.

---

## Integração WordPress

O plugin PHP `carteirinha-funcional.php` recebe o token do QR Code e exibe os dados do servidor após descriptografar e consultar o AD.

### Configuração do plugin

1. Copie `carteirinha-funcional.php` para `wp-content/plugins/credencial-funcional/`
2. Ative o plugin no painel WordPress
3. Crie uma página com o slug `info-credencial`
4. Configure a `$CHAVE_SECRETA` igual à `aes_password` do `config.json`

### Função de descriptografia PHP

```php
function descriptografarToken($token, $chave) {
    $base64      = str_replace(['-', '_'], ['+', '/'], $token);
    $padding     = strlen($base64) % 4;
    if ($padding)  $base64 .= str_repeat('=', 4 - $padding);
    $dados       = base64_decode($base64, true);
    if (!$dados || strlen($dados) < 17) return false;
    $iv          = substr($dados, 0, 16);
    $cifrado     = substr($dados, 16);
    $chaveBytes  = substr(str_pad($chave, 32, "\0"), 0, 32);
    return openssl_decrypt($cifrado, 'AES-256-CBC', $chaveBytes, OPENSSL_RAW_DATA, $iv);
}
```

---

## Desenvolvido por

**Secretaria Municipal de Planejamento, Ciência, Tecnologia e Inovação**  
Prefeitura Municipal de Santa Lúzia — MG  
Gestão 2025–2028