"""
Gerador de Credencial — Prefeitura de Santa Lúzia
Suporte a Layout Dinâmico (Upload de PNG) ou Design Padrão via código.
"""

import io
import os
import base64
import numpy as np
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

W, H = 1012, 638

AZUL        = (  0,  75, 135)
AZUL_CLARO  = (  0,  75, 135)
LARANJA     = (232, 104,  10)
BRANCO      = (255, 255, 255)
CINZA_BG    = (245, 247, 250)
CINZA_LINHA = (220, 225, 232)
CINZA_LABEL = (150, 160, 175)
PRETO_NOME  = ( 25,  30,  45)

LOGO_PNG = Path(__file__).parent / "assets" / "logo.png"


def _fnt(tam, bold=False):
    for p in [
        f"/usr/share/fonts/truetype/dejavu/DejaVuSans{'-Bold' if bold else ''}.ttf",
        f"/usr/share/fonts/truetype/liberation/LiberationSans-{'Bold' if bold else 'Regular'}.ttf",
    ]:
        if os.path.exists(p):
            return ImageFont.truetype(p, tam)
    return ImageFont.load_default()


def _centralizar(draw, texto, y, f, cor, x0=0, x1=W):
    bb = draw.textbbox((0, 0), texto, font=f)
    x = x0 + (x1 - x0 - (bb[2] - bb[0])) // 2
    draw.text((x, y), texto, font=f, fill=cor)


def _quebrar(draw, texto, f, max_w):
    palavras = texto.split()
    linhas, linha = [], ""
    for p in palavras:
        t = (linha + " " + p).strip()
        if draw.textbbox((0, 0), t, font=f)[2] <= max_w:
            linha = t
        else:
            if linha:
                linhas.append(linha)
            linha = p
    if linha:
        linhas.append(linha)
    return linhas or [texto]


def _carregar_logo(logo_path=None):
    path = logo_path or LOGO_PNG
    if not Path(str(path)).exists():
        return None
    try:
        src = Image.open(str(path)).convert("RGBA")
        if src.height > src.width * 0.7:
            src = src.crop((0, 0, src.width, src.height // 2))
        arr = np.array(src)
        white = (arr[:, :, 0] > 235) & (arr[:, :, 1] > 235) & (arr[:, :, 2] > 235)
        arr[white, 3] = 0
        logo = Image.fromarray(arr)
        mask = arr[:, :, 3] > 10
        if mask.any():
            ys, xs = np.where(mask)
            logo = logo.crop((xs.min(), ys.min(), xs.max(), ys.max()))
        return logo
    except Exception:
        return None


def _redimensionar_foto(foto_path, fw, fh):
    foto = Image.open(foto_path).convert("RGB")
    w, h = foto.size
    alvo = fw / fh
    atual = w / h
    if atual > alvo:
        nw = int(h * alvo)
        foto = foto.crop(((w - nw) // 2, 0, (w - nw) // 2 + nw, h))
    else:
        nh = int(w / alvo)
        foto = foto.crop((0, (h - nh) // 2, w, (h - nh) // 2 + nh))
    return foto.resize((fw, fh), Image.LANCZOS)


def gerar_credencial(
    nome: str,
    matricula: str,
    secretaria: str,
    foto_path: str | None,
    qrcode_img=None,
    logo_path: str | None = None,
    template_path: str | None = None,
) -> Image.Image:
    
    usar_template = template_path and Path(template_path).exists()

    if usar_template:
        # Se o usuário enviou um template, carrega ele e redimensiona para garantir proporção
        img = Image.open(template_path).convert("RGB")
        img = img.resize((W, H), Image.LANCZOS)
        draw = ImageDraw.Draw(img)
    else:
        # Fundo Branco Padrão
        img  = Image.new("RGB", (W, H), BRANCO)
        draw = ImageDraw.Draw(img)

        # ── DESENHO DO FUNDO E ESTILO PADRÃO (Apenas se não houver template) ──
        BARRA_TOP = 4
        terco = W // 3
        draw.rectangle([0,         0, terco,     BARRA_TOP], fill=AZUL)
        draw.rectangle([terco,     0, terco * 2, BARRA_TOP], fill=(76, 175, 80))
        draw.rectangle([terco * 2, 0, W,         BARRA_TOP], fill=LARANJA)

        HEADER_H = 90
        logo = _carregar_logo(logo_path)
        if logo:
            logo_h = 62
            logo_w = int(logo.width * (logo_h / logo.height))
            logo_r = logo.resize((logo_w, logo_h), Image.LANCZOS)
            logo_y = BARRA_TOP + (HEADER_H - logo_h) // 2
            img.paste(logo_r, (28, logo_y), logo_r)
            sep_x = logo_w + 46
        else:
            sep_x = 46

        draw.line([(sep_x, BARRA_TOP + 16), (sep_x, BARRA_TOP + HEADER_H - 10)], fill=CINZA_LINHA, width=1)
        draw.text((sep_x + 14, BARRA_TOP + 18), "CARTEIRA DE IDENTIFICAÇÃO FUNCIONAL", font=_fnt(14, True), fill=AZUL)
        draw.text((sep_x + 14, BARRA_TOP + 42), "Prefeitura Municipal de Santa Lúzia  ·  MG", font=_fnt(11), fill=CINZA_LABEL)
        draw.text((sep_x + 14, BARRA_TOP + 60), "Gestão 2025 – 2028", font=_fnt(10), fill=CINZA_LABEL)

        tam_badge = 10
        badge_txt = secretaria
        bb        = draw.textbbox((0, 0), badge_txt, font=_fnt(tam_badge, True))
        bw        = bb[2] - bb[0] + 24
        bh        = 26
        while bw > W // 2 and tam_badge > 8:
            tam_badge -= 1
            bb  = draw.textbbox((0, 0), badge_txt, font=_fnt(tam_badge, True))
            bw  = bb[2] - bb[0] + 24
        bx = W - bw - 24 
        by = BARRA_TOP + (HEADER_H - bh) // 2
        draw.rounded_rectangle([bx, by, bx + bw, by + bh], radius=13, fill=AZUL)
        draw.text((bx + 12, by + 5), badge_txt, font=_fnt(tam_badge, True), fill=BRANCO)

        draw.rectangle([0, BARRA_TOP + HEADER_H, W, BARRA_TOP + HEADER_H + 1], fill=CINZA_LINHA)

        BODY_Y   = BARRA_TOP + HEADER_H + 1
        FOOTER_H = 58
        FOOTER_Y = H - FOOTER_H

        draw.rectangle([0, BODY_Y, W, FOOTER_Y], fill=CINZA_BG)

        # Rodapé
        draw.rectangle([0, FOOTER_Y, W, H], fill=AZUL)
        BARRA_H = 4
        terco   = W // 3
        draw.rectangle([0,         FOOTER_Y, terco,     FOOTER_Y + BARRA_H], fill=AZUL)
        draw.rectangle([terco,     FOOTER_Y, terco * 2, FOOTER_Y + BARRA_H], fill=(76, 175, 80))
        draw.rectangle([terco * 2, FOOTER_Y, W,         FOOTER_Y + BARRA_H], fill=LARANJA)

        linha1 = "Prefeitura Municipal de Santa Luzia - MG  |  www.santaluzia.mg.gov.br  |  Gerador de Identificação"
        _centralizar(draw, linha1, FOOTER_Y + BARRA_H + 4, _fnt(10, False), BRANCO)

        f_sec  = _fnt(11, True)
        bb_sec = draw.textbbox((0, 0), secretaria, font=f_sec)
        txt_w  = bb_sec[2] - bb_sec[0]
        txt_h  = bb_sec[3] - bb_sec[1]
        LOGO_H = 20
        GAP    = 8
        txt_y  = FOOTER_Y + BARRA_H + 20

        logo_ico_path = Path(__file__).parent / "assets" / "favicon.ico"
        if not logo_ico_path.exists():
            logo_ico_path = Path(__file__).parent / "favicon.ico"

        if logo_ico_path.exists():
            try:
                ico = Image.open(str(logo_ico_path)).convert("RGBA")
                logo_w = int(ico.width * (LOGO_H / ico.height))
                ico = ico.resize((logo_w, LOGO_H), Image.LANCZOS)
                total_w = logo_w + GAP + txt_w
                start_x = (W - total_w) // 2
                logo_y2 = txt_y + (txt_h - LOGO_H) // 2
                img_rgba2 = img.convert("RGBA")
                img_rgba2.alpha_composite(ico, (start_x, logo_y2))
                img = img_rgba2.convert("RGB")
                draw = ImageDraw.Draw(img)
                txt_x = start_x + logo_w + GAP
            except Exception:
                txt_x = (W - txt_w) // 2
        else:
            txt_x = (W - txt_w) // 2

        draw.text((txt_x, txt_y), secretaria, font=f_sec, fill=BRANCO)


    # ── ELEMENTOS DE SOBREPOSIÇÃO (Carimbados sempre: com ou sem template) ──
    BODY_Y = 95 # Posição base equivalente à altura do header
    
    # ── Foto ──
    FX, FY, FW, FH = 24, BODY_Y + 36, 220, 280
    if foto_path and Path(foto_path).exists():
        foto = _redimensionar_foto(foto_path, FW, FH)
        draw.rounded_rectangle([FX, FY, FX + FW, FY + FH], radius=6, fill=CINZA_LINHA)
        img.paste(foto, (FX, FY))
        draw = ImageDraw.Draw(img)
        draw.rounded_rectangle([FX, FY, FX + FW, FY + FH], radius=6, outline=CINZA_LINHA, width=1)
    else:
        draw.rounded_rectangle([FX, FY, FX + FW, FY + FH], radius=6, fill=(210, 218, 230))
        s   = min(FW, FH) * 0.28
        cx  = FX + FW // 2
        cy  = FY + int(FH * 0.42)
        hr  = int(s * 0.30)
        hcy = cy - int(s * 0.20)
        draw.ellipse([cx-hr, hcy-hr, cx+hr, hcy+hr], fill=(175, 190, 210))
        nw  = int(s * 0.10)
        ny1 = hcy + hr - 2
        ny2 = hcy + hr + int(s * 0.12)
        draw.rectangle([cx-nw, ny1, cx+nw, ny2], fill=(175, 190, 210))
        bw  = int(s * 0.58)
        draw.ellipse([cx-bw, ny2, cx+bw, ny2 + int(s * 0.72)], fill=(175, 190, 210))

    # ── Dados ──
    DX    = FX + FW + 40
    MAX_W = W - DX - 330
    dy    = BODY_Y + 36

    def campo(label, valor, tam_valor, tam_label=12, negrito=True):
        nonlocal dy
        draw.text((DX, dy), label.upper(), font=_fnt(tam_label), fill=CINZA_LABEL)
        dy += tam_label + 8
        for linha in _quebrar(draw, valor, _fnt(tam_valor, negrito), MAX_W):
            draw.text((DX, dy), linha, font=_fnt(tam_valor, negrito), fill=PRETO_NOME)
            dy += tam_valor + 8

    from datetime import datetime
    LARGURA_LINHA = 390 

    campo("Nome completo", nome, 30, 12, True)
    draw.line([(DX, dy + 10), (DX + LARGURA_LINHA, dy + 10)], fill=CINZA_LINHA, width=1)
    dy += 34

    campo("Matrícula", matricula, 24, 12, True)
    draw.line([(DX, dy + 10), (DX + LARGURA_LINHA, dy + 10)], fill=CINZA_LINHA, width=1)
    dy += 34

    campo("Secretaria", secretaria, 20, 12, True)
    draw.line([(DX, dy + 10), (DX + LARGURA_LINHA, dy + 10)], fill=CINZA_LINHA, width=1)
    dy += 34

    data_emissao = datetime.now().strftime("%d/%m/%Y")
    campo("Data de emissão", data_emissao, 16, 12, True)

    # ── QR Code ──
    if qrcode_img is not None:
        QS = 280
        QX = W - QS - 24
        QY = BODY_Y + 36
        draw.rounded_rectangle([QX - 8, QY - 8, QX + QS + 8, QY + QS + 8], radius=8, fill=BRANCO, outline=CINZA_LINHA, width=1)
        img.paste(qrcode_img.convert("RGB").resize((QS, QS)), (QX, QY))
        _centralizar(draw, "Escaneie para verificar", QY + QS + 20, _fnt(12), CINZA_LABEL, QX - 20, QX + QS + 20)

    return img


def credencial_para_base64(card: Image.Image) -> str:
    buf = io.BytesIO()
    card.save(buf, format="PNG", dpi=(300, 300))
    return base64.b64encode(buf.getvalue()).decode()


def salvar_credencial(card: Image.Image, login: str, diretorio: str = "credencials") -> str:
    Path(diretorio).mkdir(exist_ok=True)
    caminho = str(Path(diretorio) / f"credencial_{login}.pdf")
    card.convert("RGB").save(caminho, format="PDF", resolution=300)
    return caminho


import flet as ft
import os
import sys
import base64
import hashlib
import io
import socket
import threading
from http.server import HTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
import shutil
from dotenv import load_dotenv
from Crypto.Cipher import AES
from Crypto.Util.Padding import pad
import qrcode
from ldap3 import Server, Connection, ALL, Tls
import ssl

from config_loader import config
from gerador_credencial import gerar_credencial, salvar_credencial

load_dotenv()

# ==================== CONFIGURAÇÕES ====================
AD_SERVER    = config.get('ldap.server', '10.1.100.2')
AD_USER      = config.get('ldap.user', 'testesistemas@santaluzia.int')
AD_PASS      = config.get('ldap.password', 'pmsls1st3m@s@')
AD_BASE_DN   = config.get('ldap.base_dn', 'dc=santaluzia,dc=int')
AD_PORT      = config.get('ldap.port', 636)
AD_PROTOCOL  = config.get('ldap.protocol', 'ldaps')

# Modo de teste — ativo quando fora da rede do AD
MODO_TESTE = config.get('app.modo_teste', False)

# Usuários fictícios para teste offline
USUARIOS_TESTE = {
    'bmozelli': {
        'login':      'bmozelli',
        'nome':       'Bernardo Mozelli de Medeiros',
        'matricula':  '270138',
        'email':      'bmozelli@santaluzia.mg.gov.br',
        'secretaria': 'Secretaria Municipal de Planejamento, Ciência, Tecnologia e Inovação',
    },
    'bernardomedeiros': {
        'login':      'bernardomedeiros',
        'nome':       'Bernardo Mozelli de Medeiros',
        'matricula':  '270138',
        'email':      'bernardomedeiros@santaluzia.mg.gov.br',
        'secretaria': 'Secretaria Municipal de Planejamento, Ciência, Tecnologia e Inovação',
    },
    'teste': {
        'login':      'teste',
        'nome':       'Usuário de Teste Silva',
        'matricula':  '000001',
        'email':      'teste@santaluzia.mg.gov.br',
        'secretaria': 'Secretaria Municipal de Administração',
    },
}

AES_SECRET_PASSWORD     = config.get('security.aes_password', 'pm2sl0@')
BASE_URL                = config.get('qrcode.base_url', 'https://www.santaluzia.mg.gov.br/info-credencial/')
QRCODE_VERSION          = config.get('qrcode.version', 1)
QRCODE_ERROR_CORRECTION = config.get('qrcode.error_correction', 'L')
QRCODE_BOX_SIZE         = config.get('qrcode.box_size', 10)
QRCODE_BORDER           = config.get('qrcode.border', 4)

APP_TITLE     = config.get('app.title', 'Gerador de Credencial | Santa Luzia-MG')
WINDOW_WIDTH  = config.get('app.window_width', 1200)
WINDOW_HEIGHT = config.get('app.window_height', 900)

# Paleta
COR_FUNDO            = '#f0f2f5'
COR_AZUL_PRINCIPAL   = '#004b87'
COR_AZUL_CLARO       = '#e8f0f8'
COR_AZUL_RODAPE      = '#1B3D8F'
COR_LARANJA_BORDA    = '#E8680A'
COR_BORDAS           = '#dde1e7'
COR_TEXTO_PRINCIPAL  = '#1a1a2e'
COR_TEXTO_SECUNDARIO = '#555e6d'
COR_TEXTO_LEVE       = '#9aa3af'
COR_VERDE            = '#2a9d5c'

LARGURA_MAXIMA    = config.get('layout.max_width', 620)
HEADER_LOGO_WIDTH = config.get('layout.header_logo_width', 120)
HEADER_LOGO_HEIGHT= config.get('layout.header_logo_height', 44)
FOOTER_LOGO_WIDTH = config.get('layout.footer_logo_width', 20)
FOOTER_LOGO_HEIGHT= config.get('layout.footer_logo_height', 24)

TEXT_CONFIG = config.get_section('text')
MESSAGES    = config.get_section('messages')

Path("credencials").mkdir(exist_ok=True)
Path("qrcodes").mkdir(exist_ok=True)

SERVIDOR_PORT = config.get('app.servidor_port', 8765)


def _get_ip_local():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


class _Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory="credencials", **kwargs)

    def log_message(self, format, *args):
        pass


_servidor_http = None

def iniciar_servidor_http():
    global _servidor_http
    if _servidor_http:
        return
    try:
        _servidor_http = HTTPServer(("0.0.0.0", SERVIDOR_PORT), _Handler)
        t = threading.Thread(target=_servidor_http.serve_forever, daemon=True)
        t.start()
        print(f"Servidor credencial em http://{_get_ip_local()}:{SERVIDOR_PORT}/")
    except Exception as e:
        print(f"Erro ao iniciar servidor: {e}")


def url_credencial(login: str) -> str:
    ip = _get_ip_local()
    return f"http://{ip}:{SERVIDOR_PORT}/credencial_{login}.pdf"


# ==================== CLASSES ====================

class LDAPManager:
    def __init__(self):
        try:
            tls = Tls(validate=ssl.CERT_NONE, version=ssl.PROTOCOL_TLSv1_2)
            self.server = Server(f'{AD_PROTOCOL}://{AD_SERVER}:{AD_PORT}', get_info=ALL, tls=tls)
        except Exception as e:
            print(f"Erro LDAP init: {e}")
            self.server = None

    def buscar_usuario(self, login):
        if MODO_TESTE:
            login_lower = login.lower().strip()
            if login_lower in USUARIOS_TESTE:
                return USUARIOS_TESTE[login_lower], None
            return {
                'login':      login,
                'nome':       f'Usuário {login.title()} da Silva',
                'matricula':  '123456',
                'email':      f'{login}@santaluzia.mg.gov.br',
                        'secretaria': 'Secretaria Municipal de Administração',
            }, None

        try:
            if not self.server:
                return None, "Servidor LDAP não configurado"
            conn = Connection(self.server, user=AD_USER, password=AD_PASS, auto_bind=True)
            conn.search(AD_BASE_DN, f'(sAMAccountName={login})',
                        attributes=['displayName', 'initials', 'userAccountControl',
                                    'mail', 'distinguishedName'])
            if not conn.entries:
                return None, MESSAGES.get('error_user_not_found', 'Usuário não encontrado').format(login=login)
            u = conn.entries[0]
            uac = int(u.userAccountControl.value) if hasattr(u, 'userAccountControl') else 0
            if bool(uac & 2):
                return None, MESSAGES.get('error_account_disabled', 'Conta desabilitada')

            OU_RAIZ_DOMINIO = config.get('ldap.ou_raiz', 'SantaLuzia')
            secretaria = "Prefeitura Municipal de Santa Lúzia"
            if hasattr(u, 'distinguishedName') and u.distinguishedName.value:
                dn = str(u.distinguishedName.value)
                ous = [p.split('=', 1)[1] for p in dn.split(',') if p.strip().upper().startswith('OU=')]
                ous_filtradas = [ou for ou in ous if ou.lower() != OU_RAIZ_DOMINIO.lower()]
                if ous_filtradas:
                    secretaria = ous_filtradas[-1]

            matricula_raw = str(u.initials.value).strip() if hasattr(u, 'initials') and u.initials.value else ""
            matricula = ''.join(c for c in matricula_raw if c.isalnum())

            result = {
                'login':      login,
                'nome':       str(u.displayName.value).strip() if hasattr(u, 'displayName') else "Nao informado",
                'matricula':  matricula if matricula else "0",
                'email':      str(u.mail.value).strip() if hasattr(u, 'mail') else "",
                'secretaria': secretaria,
            }
            conn.unbind()
            return result, None
        except Exception as e:
            return None, MESSAGES.get('error_ldap_connection', 'Erro ao buscar').format(error=str(e))


class CriptografiaAES:
    @staticmethod
    def _chave():
        senha_bytes = AES_SECRET_PASSWORD.encode('utf-8')
        return senha_bytes.ljust(32, b'\x00')[:32]

    @staticmethod
    def criptografar(dados):
        try:
            chave  = CriptografiaAES._chave()
            iv     = os.urandom(16)
            cipher = AES.new(chave, AES.MODE_CBC, iv)
            cript  = cipher.encrypt(pad(dados.encode('utf-8'), AES.block_size))
            payload = base64.urlsafe_b64encode(iv + cript).decode('utf-8')
            return payload, None
        except Exception as e:
            return None, f"Erro ao criptografar: {e}"


class GeradorQRCode:
    @staticmethod
    def _make(url):
        from PIL import Image as PILImage
        qr = qrcode.QRCode(
            version=QRCODE_VERSION,
            error_correction=getattr(qrcode.constants, f'ERROR_CORRECT_{QRCODE_ERROR_CORRECTION}'),
            box_size=QRCODE_BOX_SIZE,
            border=QRCODE_BORDER,
        )
        qr.add_data(url)
        qr.make(fit=True)
        img = qr.make_image(fill_color="black", back_color="white")
        buf = io.BytesIO()
        img.save(buf, format='PNG')
        buf.seek(0)
        pil_img = PILImage.open(buf).copy()
        b64 = base64.b64encode(buf.getvalue()).decode()
        return pil_img, b64

    @staticmethod
    def gerar(payload):
        try:
            url = BASE_URL + payload
            pil, b64 = GeradorQRCode._make(url)
            return pil, b64, None
        except Exception as e:
            return None, None, f"Erro ao gerar QR Code: {e}"

    @staticmethod
    def gerar_url(url):
        try:
            pil, b64 = GeradorQRCode._make(url)
            return pil, b64, None
        except Exception as e:
            return None, None, f"Erro ao gerar QR Code: {e}"


# ==================== UI HELPERS ====================

def _btn(label, icon, on_click, bgcolor=None, width=None, height=42):
    return ft.ElevatedButton(
        content=ft.Row(
            controls=[
                ft.Icon(icon, color="white", size=15),
                ft.Container(width=6),
                ft.Text(label, color="white", size=13, weight=ft.FontWeight.W_500),
            ],
            spacing=0,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            tight=True,
        ),
        on_click=on_click,
        bgcolor=bgcolor or COR_AZUL_PRINCIPAL,
        style=ft.ButtonStyle(shape=ft.RoundedRectangleBorder(radius=8), elevation=0),
        height=height,
        width=width,
    )


def _card(titulo_row, corpo, largura=None):
    return ft.Container(
        content=ft.Column(
            controls=[
                ft.Container(
                    content=titulo_row,
                    padding=ft.padding.only(left=24, right=24, top=18, bottom=14),
                ),
                ft.Divider(height=1, color=COR_BORDAS, leading_indent=24, trailing_indent=24),
                ft.Container(
                    content=corpo,
                    padding=ft.padding.symmetric(horizontal=24, vertical=20),
                ),
            ],
            spacing=0,
        ),
        bgcolor="white",
        border_radius=12,
        width=largura or LARGURA_MAXIMA,
        border=ft.Border(
            left=ft.BorderSide(1, COR_BORDAS), right=ft.BorderSide(1, COR_BORDAS),
            top=ft.BorderSide(1, COR_BORDAS),  bottom=ft.BorderSide(1, COR_BORDAS),
        ),
        shadow=ft.BoxShadow(blur_radius=16, spread_radius=0, color="rgba(0,0,0,0.07)"),
    )


def _titulo_card(icone, titulo, subtitulo=""):
    return ft.Row(
        controls=[
            ft.Container(
                content=ft.Icon(icone, color=COR_AZUL_PRINCIPAL, size=18),
                bgcolor=COR_AZUL_CLARO, padding=8, border_radius=8,
            ),
            ft.Container(width=12),
            ft.Column(
                controls=[
                    ft.Text(titulo, size=14, weight=ft.FontWeight.BOLD, color=COR_TEXTO_PRINCIPAL),
                    ft.Text(subtitulo, size=11, color=COR_TEXTO_LEVE),
                ],
                spacing=2,
            ),
        ],
        spacing=0,
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
    )


def _info_col(label, valor):
    return ft.Column(
        controls=[
            ft.Text(label, size=10, weight=ft.FontWeight.BOLD, color=COR_TEXTO_LEVE),
            ft.Text(valor, size=13, weight=ft.FontWeight.W_500, color=COR_TEXTO_PRINCIPAL),
        ],
        spacing=2,
    )


# ==================== MAIN ====================

def main(page: ft.Page):
    page.title         = APP_TITLE
    page.window.width  = WINDOW_WIDTH
    page.window.height = WINDOW_HEIGHT
    page.bgcolor       = COR_FUNDO
    page.theme_mode    = ft.ThemeMode.LIGHT
    page.scroll        = ft.ScrollMode.AUTO
    page.padding       = 0


    ldap_manager = LDAPManager()
    iniciar_servidor_http()

    _estado = {
        'usuario':    None,
        'qr_pil':     None,
        'foto_path':  None,
        'template_path': None, # Novo estado para armazenar o fundo customizado
    }

    # ── Header ──
    logo = ft.Image(src="assets/logo.png", width=HEADER_LOGO_WIDTH,
                    height=HEADER_LOGO_HEIGHT, fit=ft.ImageFit.CONTAIN)

    header = ft.Container(
        content=ft.Column(
            controls=[
                ft.Row(
                    controls=[
                        ft.Container(width=720, height=4, bgcolor=COR_AZUL_PRINCIPAL),
                        ft.Container(width=720, height=4, bgcolor="#4CAF50"),
                        ft.Container(width=720, height=4, bgcolor=COR_LARANJA_BORDA),
                    ],
                    spacing=0,
                ),
                ft.Container(
                    content=ft.Row(
                        controls=[
                            ft.Row(
                                controls=[
                                    ft.Column(
                                        controls=[
                                            logo,
                                            ft.Text("Incluir, educar e prosperar", size=9,
                                                    color=COR_TEXTO_SECUNDARIO, italic=True,
                                                    text_align=ft.TextAlign.CENTER),
                                            ft.Text("GESTÃO 2025 · 2028", size=8,
                                                    color=COR_TEXTO_LEVE,
                                                    text_align=ft.TextAlign.CENTER),
                                        ],
                                        spacing=2,
                                        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                                    ),
                                    ft.Container(width=1, height=50, bgcolor=COR_BORDAS,
                                                 margin=ft.margin.symmetric(horizontal=20)),
                                    ft.Column(
                                        controls=[
                                            ft.Text(TEXT_CONFIG.get('header_title', 'Gerador de Identificação'),
                                                    size=15, weight=ft.FontWeight.BOLD, color=COR_AZUL_PRINCIPAL),
                                            ft.Text(TEXT_CONFIG.get('header_subtitle',
                                                'Secretaria de Planejamento, Ciência, Tecnologia e Inovação'),
                                                    size=10, color=COR_TEXTO_SECUNDARIO),
                                        ],
                                        spacing=3,
                                    ),
                                ],
                                spacing=0,
                                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                            ),
                        ],
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    ),
                    padding=ft.padding.symmetric(horizontal=32, vertical=10),
                ),
            ],
            spacing=0,
        ),
        bgcolor="white",
        border=ft.Border(bottom=ft.BorderSide(1, COR_BORDAS)),
        shadow=ft.BoxShadow(blur_radius=6, spread_radius=0, color="rgba(0,0,0,0.06)"),
    )

    def mostrar_erro(msg):
        sb = ft.SnackBar(ft.Text(msg, color="white", size=12), bgcolor="#e63946")
        page.overlay.append(sb); sb.open = True; page.update()

    def mostrar_sucesso(msg):
        sb = ft.SnackBar(ft.Text(msg, color="white", size=12), bgcolor=COR_VERDE)
        page.overlay.append(sb); sb.open = True; page.update()

    card_dados_container      = ft.Container(visible=False)
    card_personaliza_container= ft.Container(visible=False) # Renomeado para Personaliza
    card_credencial_container = ft.Container(visible=False)

    # ── ETAPA 3 — Gerar credencial ──
    def gerar_e_exibir_credencial(e=None):
        usuario       = _estado['usuario']
        foto_path     = _estado['foto_path']
        template_path = _estado['template_path']

        if not usuario:
            mostrar_erro("Busque um usuário primeiro.")
            return

        try:
            dados = f"{usuario['nome']}|{usuario['matricula']}"
            payload, erro_c = CriptografiaAES.criptografar(dados)
            if erro_c:
                mostrar_erro(erro_c)
                return

            qr_pil, qr_b64, erro_q = GeradorQRCode.gerar(payload)
            if erro_q:
                mostrar_erro(erro_q)
                return

            url = BASE_URL + payload

            # Passa o template_path (se existir) para a engine de desenho
            card_img = gerar_credencial(
                nome=usuario['nome'],
                matricula=usuario['matricula'],
                secretaria=usuario.get('secretaria', 'Prefeitura Municipal de Santa Lucia'),
                foto_path=foto_path,
                qrcode_img=qr_pil,
                logo_path="assets/logo.png",
                template_path=template_path
            )

            caminho = salvar_credencial(card_img, usuario['login'])
            qr_path = str(Path("qrcodes") / f"qr_{usuario['login']}.png")
            try:
                qr_pil.convert("RGB").save(qr_path, format="PNG", resolution=300)
            except Exception as ex:
                print(f"Aviso: nao foi possivel salvar QR Code: {ex}")

            def abrir_pasta(e):
                pasta = str(Path(caminho).parent.resolve())
                try:
                    if sys.platform == 'win32':
                        os.startfile(pasta)
                    elif sys.platform == 'darwin':
                        import subprocess
                        subprocess.Popen(['open', pasta])
                    else:
                        import subprocess
                        subprocess.Popen(['xdg-open', pasta])
                except Exception as ex:
                    mostrar_erro(f"Erro ao abrir pasta: {ex}")
            
            def imprimir(e):
                carteira_path = Path("credencials") / f"credencial_{usuario['login']}.pdf"
                if not carteira_path.exists():
                    mostrar_erro("Carteirinha nao encontrada. Tente gerar novamente.")
                    return
                try:
                    carteira_abs = str(carteira_path.resolve())
                    if sys.platform == 'win32':
                        # Windows: abre com aplicativo padrão e imprime
                        import subprocess
                        subprocess.Popen(['start', '', carteira_abs], shell=True)
                        mostrar_sucesso("Arquivo aberto para impressao!")
                    elif sys.platform == 'darwin':
                        import subprocess
                        subprocess.Popen(['open', carteira_abs])
                        mostrar_sucesso("Arquivo aberto no Preview.")
                    else:
                        import subprocess
                        try:
                            subprocess.Popen(['xdg-open', carteira_abs])
                            mostrar_sucesso("Arquivo aberto para impressao.")
                        except Exception:
                            mostrar_erro(f"Abra manualmente: {carteira_abs}")
                except Exception as ex:
                    mostrar_erro(f"Erro ao imprimir: {ex}")

            card_credencial_container.content = ft.Column(
                controls=[
                    ft.Container(
                        content=_titulo_card(ft.icons.QR_CODE_2, "Credencial Gerada", "Escaneie o QR Code para visualizar"),
                        padding=ft.padding.only(left=24, right=24, top=18, bottom=14),
                    ),
                    ft.Divider(height=1, color=COR_BORDAS, leading_indent=24, trailing_indent=24),
                    ft.Container(
                        content=ft.Column(
                            controls=[
                                ft.Text(usuario['nome'], size=16, weight=ft.FontWeight.BOLD, color=COR_TEXTO_PRINCIPAL),
                                ft.Text(f"Matrícula: {usuario['matricula']}", size=12, color=COR_TEXTO_SECUNDARIO),
                                ft.Text(f"Arquivo: credencial_{usuario['login']}.pdf", size=10, color=COR_TEXTO_LEVE),
                                ft.Container(height=16),
                                ft.Row(
                                    controls=[
                                        ft.Column(
                                            controls=[
                                                ft.Container(
                                                    content=ft.Image(src_base64=qr_b64, width=200, height=200, fit=ft.ImageFit.CONTAIN),
                                                    border=ft.Border(
                                                        left=ft.BorderSide(1, COR_BORDAS), right=ft.BorderSide(1, COR_BORDAS),
                                                        top=ft.BorderSide(1, COR_BORDAS), bottom=ft.BorderSide(1, COR_BORDAS),
                                                    ),
                                                    border_radius=8, padding=8, bgcolor="white",
                                                ),
                                                ft.Container(height=6),
                                                ft.Text("Aponte a câmera para visualizar", size=10, color=COR_TEXTO_LEVE, text_align=ft.TextAlign.CENTER),
                                            ],
                                            spacing=0, horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                                        ),
                                    ],
                                    alignment=ft.MainAxisAlignment.CENTER,
                                ),
                                ft.Container(height=16),
                                ft.Row(
                                    controls=[
                                        _btn("Abrir Pasta", ft.icons.FOLDER_OPEN_OUTLINED, abrir_pasta, bgcolor=COR_AZUL_PRINCIPAL, height=38),
                                        _btn("Imprimir", ft.icons.PRINT_OUTLINED, imprimir, bgcolor="#555e6d", height=38),
                                        _btn("Nova Busca", ft.icons.REFRESH, lambda e: reiniciar(), bgcolor=COR_VERDE, height=38),
                                    ],
                                    spacing=8, alignment=ft.MainAxisAlignment.CENTER,
                                ),
                            ],
                            spacing=4, horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                        ),
                        padding=ft.padding.symmetric(horizontal=24, vertical=20),
                    ),
                ],
                spacing=0,
            )
            card_credencial_container.bgcolor = "white"
            card_credencial_container.border_radius = 12
            card_credencial_container.border = ft.Border(
                left=ft.BorderSide(1, COR_BORDAS), right=ft.BorderSide(1, COR_BORDAS),
                top=ft.BorderSide(1, COR_BORDAS),  bottom=ft.BorderSide(1, COR_BORDAS),
            )
            card_credencial_container.shadow = ft.BoxShadow(blur_radius=16, spread_radius=0, color="rgba(0,0,0,0.07)")
            card_credencial_container.width = LARGURA_MAXIMA
            card_credencial_container.visible = True
            card_personaliza_container.visible = False
            page.update()
            mostrar_sucesso("Credencial gerada com sucesso!")

        except Exception as ex:
            mostrar_erro(f"Erro ao gerar credencial: {ex}")

    # ── ETAPA 2 — Card Personalização (Foto + Template) ──
    preview_foto     = ft.Image(width=120, height=150, fit=ft.ImageFit.COVER, visible=False)
    texto_foto       = ft.Text("Nenhuma foto selecionada", size=12, color=COR_TEXTO_LEVE)
    preview_template = ft.Image(width=120, height=80, fit=ft.ImageFit.CONTAIN, visible=False)
    texto_template   = ft.Text("Fundo padrão do sistema", size=12, color=COR_TEXTO_LEVE)

    def on_foto_selecionada(e: ft.FilePickerResultEvent):
        if e.files:
            _estado['foto_path'] = e.files[0].path
            preview_foto.src     = e.files[0].path
            preview_foto.visible = True
            texto_foto.value     = e.files[0].name
            page.update()

    def on_template_selecionado(e: ft.FilePickerResultEvent):
        if e.files:
            _estado['template_path'] = e.files[0].path
            preview_template.src     = e.files[0].path
            preview_template.visible = True
            texto_template.value     = e.files[0].name
            page.update()

    file_picker_foto     = ft.FilePicker(on_result=on_foto_selecionada)
    file_picker_template = ft.FilePicker(on_result=on_template_selecionado)
    page.overlay.extend([file_picker_foto, file_picker_template])

    # ── Dropdown de Layouts pré-definidos ──
    LAYOUTS_DIR = Path(__file__).parent / "assets" / "layouts"
    _layouts_disponiveis = sorted(
        [
            f.name for f in LAYOUTS_DIR.iterdir()
            if f.is_file() and f.suffix.lower() in (".png", ".jpg", ".jpeg")
        ]
        if LAYOUTS_DIR.exists() else []
    )

    CONFIG_LAYOUT_PATH = Path(__file__).parent / "config_layout.json"

    def _ler_layout_padrao() -> str:
        try:
            import json
            if CONFIG_LAYOUT_PATH.exists():
                data = json.loads(CONFIG_LAYOUT_PATH.read_text(encoding="utf-8"))
                return data.get("layout_padrao", "")
        except Exception:
            pass
        return ""

    def _salvar_layout_padrao(nome: str):
        import json
        CONFIG_LAYOUT_PATH.write_text(
            json.dumps({"layout_padrao": nome}, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    _opcoes_dropdown = [
        ft.dropdown.Option(key="__padrao__", text="Fundo padrão do sistema"),
    ] + [
        ft.dropdown.Option(key=nome, text=nome)
        for nome in _layouts_disponiveis
    ]

    def on_layout_dropdown_changed(e):
        selecionado = dropdown_layouts.value
        if selecionado and selecionado != "__padrao__":
            caminho = str(LAYOUTS_DIR / selecionado)
            if Path(caminho).exists():
                _estado['template_path'] = caminho
                preview_template.src     = caminho
                preview_template.visible = True
                texto_template.value     = selecionado
            else:
                _estado['template_path'] = None
                preview_template.src     = ""
                preview_template.visible = False
                texto_template.value     = f"Arquivo '{selecionado}' não encontrado em assets/layouts/"
        else:
            _estado['template_path'] = None
            preview_template.src     = ""
            preview_template.visible = False
            texto_template.value     = "Fundo padrão do sistema"
        page.update()

    _layout_padrao_salvo = _ler_layout_padrao()
    _valor_inicial = _layout_padrao_salvo if _layout_padrao_salvo in _layouts_disponiveis else "__padrao__"

    # Aplica o layout padrão no estado e nos widgets ao iniciar
    if _valor_inicial:
        _caminho_inicial = str(LAYOUTS_DIR / _valor_inicial)
        if Path(_caminho_inicial).exists():
            _estado['template_path'] = _caminho_inicial
            preview_template.src     = _caminho_inicial
            preview_template.visible = True
            texto_template.value     = _valor_inicial

    def _label_status_padrao(nome: str) -> str:
        if not nome:
            return "Padrão atual: Fundo padrão do sistema"
        return f"Padrão atual: {nome}"

    texto_layout_padrao_status = ft.Text(
        _label_status_padrao(_valor_inicial),
        size=10,
        color=COR_TEXTO_LEVE,
        italic=True,
    )

    def _on_definir_padrao():
        selecionado = dropdown_layouts.value or "__padrao__"
        # Salvar "" para o fundo padrão do sistema, nome do arquivo para os demais
        valor_salvar = "" if selecionado == "__padrao__" else selecionado
        try:
            _salvar_layout_padrao(valor_salvar)
            texto_layout_padrao_status.value = _label_status_padrao(valor_salvar)
            label = valor_salvar if valor_salvar else "Fundo padrão do sistema"
            mostrar_sucesso(f"Layout padrão definido: {label}")
        except Exception as ex:
            mostrar_erro(f"Erro ao salvar padrão: {ex}")
        page.update()

    dropdown_layouts = ft.Dropdown(
        options=_opcoes_dropdown,
        value=_valor_inicial,
        on_change=on_layout_dropdown_changed,
        width=280,
        bgcolor="white",
        filled=True,
        border_radius=8,
        border_color=COR_BORDAS,
        focused_border_color=COR_AZUL_PRINCIPAL,
        text_size=13,
        label_style=ft.TextStyle(color=COR_TEXTO_SECUNDARIO, size=12),
    )

    card_personaliza_container.content = _card(
        _titulo_card(ft.icons.TUNE, "Personalização da Credencial", "Adicione a foto e escolha um layout customizado (opcional)"),
        ft.Column(
            controls=[
                # Linha da Foto
                ft.Row(
                    controls=[
                        ft.Container(
                            content=ft.Stack(
                                controls=[
                                    ft.Container(
                                        content=ft.Icon(ft.icons.PERSON_OUTLINED, size=48, color=COR_TEXTO_LEVE),
                                        alignment=ft.alignment.center, width=120, height=150,
                                        bgcolor=COR_AZUL_CLARO, border_radius=8,
                                    ),
                                    preview_foto,
                                ],
                            ),
                            border_radius=8, clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
                        ),
                        ft.Container(width=20),
                        ft.Column(
                            controls=[
                                texto_foto,
                                ft.Container(height=12),
                                _btn("Selecionar Foto", ft.icons.UPLOAD_OUTLINED,
                                     lambda e: file_picker_foto.pick_files(
                                         allowed_extensions=["jpg", "jpeg", "png"],
                                         dialog_title="Selecionar foto do servidor",
                                     ),
                                     bgcolor=COR_AZUL_PRINCIPAL, width=220),
                                ft.Container(height=8),
                                ft.Text("Foto recomendada: Vertical (Retrato)", size=10, color=COR_TEXTO_LEVE),
                            ],
                            spacing=0,
                        ),
                    ],
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                ),
                
                ft.Divider(height=40, color=COR_BORDAS),

                # Linha do Template de Fundo (upload manual)
                ft.Row(
                    controls=[
                        ft.Container(
                            content=ft.Stack(
                                controls=[
                                    ft.Container(
                                        content=ft.Icon(ft.icons.IMAGE_OUTLINED, size=32, color=COR_TEXTO_LEVE),
                                        alignment=ft.alignment.center, width=120, height=80,
                                        bgcolor=COR_AZUL_CLARO, border_radius=8,
                                    ),
                                    preview_template,
                                ],
                            ),
                            border_radius=8, clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
                        ),
                        ft.Container(width=20),
                        ft.Column(
                            controls=[
                                texto_template,
                                ft.Container(height=12),
                                _btn("Alterar Layout de Fundo", ft.icons.IMAGE_SEARCH,
                                     lambda e: file_picker_template.pick_files(
                                         allowed_extensions=["png", "jpg", "jpeg"],
                                         dialog_title="Selecione a imagem de fundo",
                                     ),
                                     bgcolor="#555e6d", width=220),
                                ft.Container(height=8),
                                ft.Text("Deixe vazio para usar o fundo padrão.\nProporção ideal: 1012x638", size=10, color=COR_TEXTO_LEVE),
                            ],
                            spacing=0,
                        ),
                    ],
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                ),

                ft.Divider(height=40, color=COR_BORDAS),

                # ── Seletor de Layout (Dropdown) ──
                ft.Column(
                    controls=[
                        ft.Text(
                            "Modelo da Credencial",
                            size=13,
                            weight=ft.FontWeight.W_600,
                            color=COR_TEXTO_PRINCIPAL,
                        ),
                        ft.Container(height=12),  # Espaçamento entre título e dropdown
                        ft.Row(
                            controls=[
                                dropdown_layouts,
                                ft.Container(width=10),
                                ft.ElevatedButton(
                                    content=ft.Row(
                                        controls=[
                                            ft.Icon(ft.icons.BOOKMARK_OUTLINED, color="white", size=14),
                                            ft.Container(width=5),
                                            ft.Text("Definir Padrão", color="white", size=12, weight=ft.FontWeight.W_500),
                                        ],
                                        spacing=0,
                                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                                        tight=True,
                                    ),
                                    on_click=lambda e: _on_definir_padrao(),
                                    bgcolor=COR_AZUL_PRINCIPAL,
                                    style=ft.ButtonStyle(shape=ft.RoundedRectangleBorder(radius=8), elevation=0),
                                    height=42,
                                ),
                            ],
                            vertical_alignment=ft.CrossAxisAlignment.CENTER,
                            spacing=0,
                        ),
                        ft.Container(height=6),
                        texto_layout_padrao_status,
                    ],
                    spacing=0,
                ),

                ft.Container(height=24),
                ft.Row(
                    controls=[
                        _btn("Gerar Credencial", ft.icons.CREDIT_CARD_OUTLINED, gerar_e_exibir_credencial, bgcolor=COR_VERDE, width=220, height=46),
                    ],
                    alignment=ft.MainAxisAlignment.CENTER,
                ),
            ],
            spacing=0,
        ),
        largura=LARGURA_MAXIMA,
    ).content
    card_personaliza_container.bgcolor = "white"
    card_personaliza_container.border_radius = 12
    card_personaliza_container.border = ft.Border(
        left=ft.BorderSide(1, COR_BORDAS), right=ft.BorderSide(1, COR_BORDAS),
        top=ft.BorderSide(1, COR_BORDAS),  bottom=ft.BorderSide(1, COR_BORDAS),
    )
    card_personaliza_container.shadow = ft.BoxShadow(blur_radius=16, spread_radius=0, color="rgba(0,0,0,0.07)")
    card_personaliza_container.width  = LARGURA_MAXIMA

    # ── ETAPA 1 — Busca e exibição de dados ──
    input_login  = ft.TextField(
        label=TEXT_CONFIG.get('search_label', 'Login de Rede'),
        hint_text=TEXT_CONFIG.get('search_hint', 'Digite o sAMAccountName'),
        width=340, border_color=COR_BORDAS, focused_border_color=COR_AZUL_PRINCIPAL,
        label_style=ft.TextStyle(color=COR_TEXTO_SECUNDARIO, size=12),
        text_size=13, prefix_icon=ft.icons.PERSON_SEARCH_OUTLINED,
        border_radius=8, bgcolor="white", filled=True, fill_color="white",
    )
    progress_ring = ft.ProgressRing(width=20, height=20, stroke_width=2, color=COR_AZUL_PRINCIPAL, visible=False)

    def exibir_dados_usuario(usuario, img_b64):
        _estado['usuario'] = usuario

        card_dados_container.content = _card(
            _titulo_card(ft.icons.VERIFIED_USER_OUTLINED, "Usuário Encontrado", "Verifique os dados antes de continuar"),
            ft.Column(
                controls=[
                    ft.Row(controls=[_info_col("NOME COMPLETO", usuario['nome'])]),
                    ft.Container(height=12),
                    ft.Row(controls=[
                        _info_col("MATRÍCULA", usuario['matricula']),
                        ft.Container(width=40),
                        _info_col("LOGIN", usuario['login']),
                    ]),
                    ft.Container(height=12),
                    ft.Row(controls=[_info_col("SECRETARIA", usuario.get('secretaria', '—'))]),
                    ft.Container(height=4),
                    ft.Divider(color=COR_BORDAS),
                    ft.Container(height=4),
                    ft.Row(
                        controls=[
                            ft.Container(
                                content=ft.Image(src_base64=img_b64, width=80, height=80, fit=ft.ImageFit.CONTAIN),
                                border=ft.Border(
                                    left=ft.BorderSide(1, COR_BORDAS), right=ft.BorderSide(1, COR_BORDAS),
                                    top=ft.BorderSide(1, COR_BORDAS), bottom=ft.BorderSide(1, COR_BORDAS),
                                ),
                                border_radius=6, padding=4,
                            ),
                            ft.Container(width=16),
                                    ft.Column(
                                        controls=[
                                            ft.Text("QR Code gerado com sucesso.", size=12, color=COR_TEXTO_SECUNDARIO),
                                            ft.Text("Próximo passo: adicionar imagem/layout.", size=11, color=COR_TEXTO_LEVE),
                                            ft.Container(height=8),
                                            ft.Container(
                                                content=ft.ElevatedButton(
                                                    content=ft.Row(
                                                        controls=[
                                                            ft.Icon(ft.icons.ARROW_FORWARD, color="white", size=15),
                                                            ft.Container(width=6),
                                                            ft.Text("Continuar → Personalizar", color="white", size=13, weight=ft.FontWeight.W_500),
                                                        ],
                                                        spacing=0, vertical_alignment=ft.CrossAxisAlignment.CENTER, tight=True,
                                                    ),
                                                    on_click=lambda e: avancar_para_personalizacao(),
                                                    bgcolor=COR_VERDE,
                                                    style=ft.ButtonStyle(shape=ft.RoundedRectangleBorder(radius=8), elevation=0),
                                                    height=42,
                                                    width=240,
                                                ),
                            ),
                                        ],
                                        spacing=2,
                                    ),
                        ],
                        vertical_alignment=ft.CrossAxisAlignment.CENTER, spacing=0,
                    ),
                ],
                spacing=0,
            ),
            largura=LARGURA_MAXIMA,
        ).content
        card_dados_container.bgcolor = "white"
        card_dados_container.border_radius = 12
        card_dados_container.border = ft.Border(
            left=ft.BorderSide(1, COR_BORDAS), right=ft.BorderSide(1, COR_BORDAS),
            top=ft.BorderSide(1, COR_BORDAS),  bottom=ft.BorderSide(1, COR_BORDAS),
        )
        card_dados_container.shadow = ft.BoxShadow(blur_radius=16, spread_radius=0, color="rgba(0,0,0,0.07)")
        card_dados_container.width = LARGURA_MAXIMA
        card_dados_container.visible = True
        card_personaliza_container.visible = False
        page.update()
        
        # Scroll para o botão Continuar
        try:
            page.scroll_to(offset=0.3, duration=300)
        except Exception:
            pass

    def avancar_para_personalizacao():
        card_personaliza_container.visible = True
        card_credencial_container.visible  = False
        # Resetar foto mas preservar o layout padrão salvo
        _estado['foto_path'] = None
        preview_foto.src = ""
        preview_foto.visible = False
        texto_foto.value = "Nenhuma foto selecionada"
        # Restaurar layout padrão salvo
        _padrao = _ler_layout_padrao()
        _padrao_val = _padrao if _padrao in _layouts_disponiveis else ""
        dropdown_layouts.value = _padrao_val if _padrao_val else "__padrao__" 
        if _padrao_val:
            _c = str(LAYOUTS_DIR / _padrao_val)
            if Path(_c).exists():
                _estado['template_path'] = _c
                preview_template.src     = _c
                preview_template.visible = True
                texto_template.value     = _padrao_val
            else:
                _estado['template_path'] = None
                preview_template.src     = ""
                preview_template.visible = False
                texto_template.value     = "Fundo padrão do sistema"
        else:
            _estado['template_path'] = None
            preview_template.src     = ""
            preview_template.visible = False
            texto_template.value     = "Fundo padrão do sistema"
        page.update()

    def buscar_usuario(e):
        if not input_login.value.strip():
            mostrar_erro("Por favor, digite um login")
            return
        progress_ring.visible = True
        btn_buscar.disabled   = True
        card_dados_container.visible       = False
        card_personaliza_container.visible = False
        card_credencial_container.visible  = False
        page.update()
        try:
            usuario, erro = ldap_manager.buscar_usuario(input_login.value.strip())
            if erro:
                mostrar_erro(erro)
                return
            dados_temp = f"{usuario['nome']}|{usuario['matricula']}"
            payload_temp, _ = CriptografiaAES.criptografar(dados_temp)
            url_temp = BASE_URL + (payload_temp or 'preview')
            qr_pil, img_b64, erro_q = GeradorQRCode.gerar_url(url_temp)
            if erro_q:
                mostrar_erro(erro_q)
                return
            _estado['qr_pil'] = qr_pil
            _estado['qr_b64'] = img_b64
            exibir_dados_usuario(usuario, img_b64)
        except Exception as ex:
            mostrar_erro(f"Erro inesperado: {ex}")
        finally:
            progress_ring.visible = False
            btn_buscar.disabled   = False
            page.update()

    def reiniciar():
        input_login.value                  = ""
        card_dados_container.visible       = False
        card_personaliza_container.visible = False
        card_credencial_container.visible  = False
        # Restaurar template_path com o padrão salvo
        _padrao_r = _ler_layout_padrao()
        _padrao_r_val = _padrao_r if _padrao_r in _layouts_disponiveis else ""
        _template_reset = str(LAYOUTS_DIR / _padrao_r_val) if _padrao_r_val and Path(str(LAYOUTS_DIR / _padrao_r_val)).exists() else None
        _estado.update({'usuario': None, 'qr_pil': None, 'foto_path': None, 'template_path': _template_reset})
        page.update()

    btn_buscar = ft.ElevatedButton(
        content=ft.Row(
            controls=[
                ft.Icon(ft.icons.SEARCH, color="white", size=16),
                ft.Container(width=6),
                ft.Text(TEXT_CONFIG.get('search_button', 'Buscar'), color="white", size=13, weight=ft.FontWeight.W_500),
            ],
            spacing=0, vertical_alignment=ft.CrossAxisAlignment.CENTER, tight=True,
        ),
        on_click=buscar_usuario,
        bgcolor=COR_AZUL_PRINCIPAL,
        style=ft.ButtonStyle(shape=ft.RoundedRectangleBorder(radius=8), elevation=0),
        height=48, width=120,
    )

    card_busca = ft.Container(
        content=ft.Column(
            controls=[
                ft.Container(
                    content=_titulo_card(ft.icons.MANAGE_SEARCH, "Buscar Usuário", "Consulta via Active Directory"),
                    padding=ft.padding.only(left=24, right=24, top=18, bottom=14),
                ),
                ft.Divider(height=1, color=COR_BORDAS, leading_indent=24, trailing_indent=24),
                ft.Container(
                    content=ft.Row(
                        controls=[input_login, progress_ring, btn_buscar],
                        alignment=ft.MainAxisAlignment.CENTER, vertical_alignment=ft.CrossAxisAlignment.CENTER, spacing=12,
                    ),
                    padding=ft.padding.symmetric(horizontal=24, vertical=22),
                ),
            ],
            spacing=0,
        ),
        bgcolor="white", border_radius=12, width=LARGURA_MAXIMA,
        border=ft.Border(
            left=ft.BorderSide(1, COR_BORDAS), right=ft.BorderSide(1, COR_BORDAS),
            top=ft.BorderSide(1, COR_BORDAS),  bottom=ft.BorderSide(1, COR_BORDAS),
        ),
        shadow=ft.BoxShadow(blur_radius=16, spread_radius=0, color="rgba(0,0,0,0.07)"),
    )

    # ── Rodapé ──
    barra_rodape = ft.Row(
        controls=[
            ft.Container(expand=True, height=4, bgcolor=COR_AZUL_PRINCIPAL),
            ft.Container(expand=True, height=4, bgcolor="#4CAF50"),
            ft.Container(expand=True, height=4, bgcolor=COR_LARANJA_BORDA),
        ],
        spacing=0,
    )

    rodape = ft.Container(
        content=ft.Column(
            controls=[
                barra_rodape,
                ft.Container(height=8),
                ft.Text("Prefeitura Municipal de Santa Luzia - MG  |  www.santaluzia.mg.gov.br  |  Gerador de Identificação", size=11, color="white", text_align=ft.TextAlign.CENTER),
                ft.Container(height=3),
                ft.Row(
                    controls=[
                        ft.Image(src="assets/favicon.ico", height=22, fit=ft.ImageFit.CONTAIN),
                        ft.Container(width=8),
                        ft.Text("Desenvolvido pela Secretaria Municipal de Planejamento, Ciência, Tecnologia e Inovação", size=11, weight=ft.FontWeight.BOLD, color="white"),
                    ],
                    alignment=ft.MainAxisAlignment.CENTER, vertical_alignment=ft.CrossAxisAlignment.CENTER, spacing=0,
                ),
                ft.Container(height=8),
            ],
            spacing=0, horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        ),
        bgcolor=COR_AZUL_RODAPE, padding=ft.padding.symmetric(horizontal=20, vertical=0),
    )

    # ── Layout ──
    area_central = ft.Column(
        controls=[
            card_busca,
            ft.Container(height=14),
            card_dados_container,
            ft.Container(height=14),
            card_personaliza_container,
            ft.Container(height=14),
            card_credencial_container,
        ],
        spacing=0, horizontal_alignment=ft.CrossAxisAlignment.CENTER,
    )

    FOOTER_HEIGHT = 68
    page.overlay.append(
        ft.Container(content=rodape.content, bgcolor=COR_AZUL_RODAPE, padding=ft.padding.symmetric(horizontal=20, vertical=0), bottom=0, left=0, right=0, height=FOOTER_HEIGHT)
    )

    page.scroll = ft.ScrollMode.AUTO
    page.padding = 0
    page.add(header)
    page.add(
        ft.Container(
            content=area_central, padding=ft.padding.only(left=20, right=20, top=24, bottom=FOOTER_HEIGHT+16), alignment=ft.alignment.top_center,
        )
    )

if __name__ == "__main__":
    ft.app(
        target=main,
        assets_dir="assets",
    )
