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
from dotenv import load_dotenv
from Crypto.Cipher import AES
from Crypto.Util.Padding import pad
import qrcode
from ldap3 import Server, Connection, ALL, Tls
import ssl

from config_loader import config
from gerador_carteirinha import gerar_carteirinha, salvar_carteirinha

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
# Usuários de teste — a chave é o login que será digitado no campo de busca
USUARIOS_TESTE = {
    'bmozelli': {
        'login':      'bmozelli',
        'nome':       'Bernardo Mozelli de Medeiros',
        'matricula':  '270138',
        'email':      'bmozelli@santaluzia.mg.gov.br',
        'cargo':      'Analista de Tecnologia da Informação',
        'secretaria': 'Secretaria Municipal de Planejamento, Ciência, Tecnologia e Inovação',
    },
    'bernardomedeiros': {
        'login':      'bernardomedeiros',
        'nome':       'Bernardo Mozelli de Medeiros',
        'matricula':  '270138',
        'email':      'bernardomedeiros@santaluzia.mg.gov.br',
        'cargo':      'Analista de Tecnologia da Informação',
        'secretaria': 'Secretaria Municipal de Planejamento, Ciência, Tecnologia e Inovação',
    },
    'teste': {
        'login':      'teste',
        'nome':       'Usuário de Teste Silva',
        'matricula':  '000001',
        'email':      'teste@santaluzia.mg.gov.br',
        'cargo':      'Servidor Público Municipal',
        'secretaria': 'Secretaria Municipal de Administração',
    },
}

AES_SECRET_PASSWORD     = config.get('security.aes_password', 'sua_senha_secreta_aqui_minimo_32_caracteres')
BASE_URL                = config.get('qrcode.base_url', 'https://www.santaluzia.mg.gov.br/info-carteirinha/')
QRCODE_VERSION          = config.get('qrcode.version', 1)
QRCODE_ERROR_CORRECTION = config.get('qrcode.error_correction', 'L')
QRCODE_BOX_SIZE         = config.get('qrcode.box_size', 10)
QRCODE_BORDER           = config.get('qrcode.border', 4)
QRCODES_DIR             = Path(config.get('qrcode.save_directory', 'qrcodes_salvos'))

APP_TITLE     = config.get('app.title', 'Sistema de Identificação - Santa Lúzia')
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

QRCODES_DIR.mkdir(exist_ok=True)
Path("carteirinhas").mkdir(exist_ok=True)

SERVIDOR_PORT = config.get('app.servidor_port', 8765)


def _get_ip_local():
    """Retorna o IP local da máquina na rede."""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


class _Handler(SimpleHTTPRequestHandler):
    """Serve arquivos da pasta carteirinhas silenciosamente."""
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory="carteirinhas", **kwargs)

    def log_message(self, format, *args):
        pass  # suprimir logs do servidor


_servidor_http = None

def iniciar_servidor_http():
    """Inicia servidor HTTP local em thread separada (singleton)."""
    global _servidor_http
    if _servidor_http:
        return
    try:
        _servidor_http = HTTPServer(("0.0.0.0", SERVIDOR_PORT), _Handler)
        t = threading.Thread(target=_servidor_http.serve_forever, daemon=True)
        t.start()
        print(f"Servidor carteirinha em http://{_get_ip_local()}:{SERVIDOR_PORT}/")
    except Exception as e:
        print(f"Erro ao iniciar servidor: {e}")


def url_carteirinha(login: str) -> str:
    """Retorna a URL pública da carteirinha para o QR Code."""
    ip = _get_ip_local()
    return f"http://{ip}:{SERVIDOR_PORT}/carteirinha_{login}.png"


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
        # ── Modo de teste (sem AD) ────────────────────────────────
        if MODO_TESTE:
            login_lower = login.lower().strip()
            if login_lower in USUARIOS_TESTE:
                return USUARIOS_TESTE[login_lower], None
            # Gerar usuário genérico para qualquer login em modo teste
            return {
                'login':      login,
                'nome':       f'Usuário {login.title()} da Silva',
                'matricula':  '123456',
                'email':      f'{login}@santaluzia.mg.gov.br',
                'cargo':      'Servidor Público Municipal',
                'secretaria': 'Secretaria Municipal de Administração',
            }, None

        # ── Busca real no AD ──────────────────────────────────────
        try:
            if not self.server:
                return None, "Servidor LDAP não configurado"
            conn = Connection(self.server, user=AD_USER, password=AD_PASS, auto_bind=True)
            conn.search(AD_BASE_DN, f'(sAMAccountName={login})',
                        attributes=['displayName', 'initials', 'userAccountControl', 'mail', 'department', 'title'])
            if not conn.entries:
                return None, MESSAGES.get('error_user_not_found', 'Usuário não encontrado').format(login=login)
            u = conn.entries[0]
            uac = int(u.userAccountControl.value) if hasattr(u, 'userAccountControl') else 0
            if bool(uac & 2):
                return None, MESSAGES.get('error_account_disabled', 'Conta desabilitada')
            result = {
                'login':      login,
                'nome':       str(u.displayName.value)  if hasattr(u, 'displayName')  else "Não informado",
                'matricula':  str(u.initials.value)     if hasattr(u, 'initials')      else "Não informada",
                'email':      str(u.mail.value)         if hasattr(u, 'mail')          else "",
                'cargo':      str(u.title.value)        if hasattr(u, 'title')         else "Servidor Público",
                'secretaria': str(u.department.value)   if hasattr(u, 'department')    else "Prefeitura Municipal",
            }
            conn.unbind()
            return result, None
        except Exception as e:
            return None, MESSAGES.get('error_ldap_connection', 'Erro ao buscar').format(error=str(e))


class CriptografiaAES:
    @staticmethod
    def criptografar(dados):
        try:
            chave  = hashlib.sha256(AES_SECRET_PASSWORD.encode()).digest()
            iv     = os.urandom(16)
            cipher = AES.new(chave, AES.MODE_CBC, iv)
            cript  = cipher.encrypt(pad(dados.encode('utf-8'), AES.block_size))
            return base64.urlsafe_b64encode(iv + cript).decode('utf-8'), None
        except Exception as e:
            return None, f"Erro ao criptografar: {e}"


class GeradorQRCode:
    @staticmethod
    def _make(url):
        """Gera QR Code PIL a partir de uma URL."""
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
        """QR Code com payload criptografado (fluxo antigo)."""
        try:
            url = BASE_URL + payload
            pil, b64 = GeradorQRCode._make(url)
            return pil, b64, None
        except Exception as e:
            return None, None, f"Erro ao gerar QR Code: {e}"

    @staticmethod
    def gerar_url(url):
        """QR Code apontando diretamente para uma URL (novo fluxo)."""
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
    page.title      = APP_TITLE
    page.window_width  = WINDOW_WIDTH
    page.window_height = WINDOW_HEIGHT
    page.bgcolor    = COR_FUNDO
    page.theme_mode = ft.ThemeMode.LIGHT
    page.scroll     = ft.ScrollMode.AUTO
    page.padding    = 0

    ldap_manager = LDAPManager()

    # Inicia servidor HTTP local para servir carteirinhas via QR Code
    iniciar_servidor_http()

    # Estado compartilhado
    _estado = {
        'usuario':    None,
        'qr_pil':     None,
        'foto_path':  None,
    }

    # ── Header ────────────────────────────────────────────────────────────────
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

    # ── Snackbars ─────────────────────────────────────────────────────────────
    def mostrar_erro(msg):
        sb = ft.SnackBar(ft.Text(msg, color="white", size=12), bgcolor="#e63946")
        page.overlay.append(sb); sb.open = True; page.update()

    def mostrar_sucesso(msg):
        sb = ft.SnackBar(ft.Text(msg, color="white", size=12), bgcolor=COR_VERDE)
        page.overlay.append(sb); sb.open = True; page.update()

    # ── Containers reativos ───────────────────────────────────────────────────
    card_dados_container      = ft.Container(visible=False)
    card_foto_container       = ft.Container(visible=False)
    card_carteirinha_container = ft.Container(visible=False)

    # ── ETAPA 3 — Gerar carteirinha e exibir QR Code para escaneamento ──────
    def gerar_e_exibir_carteirinha(e=None):
        usuario   = _estado['usuario']
        foto_path = _estado['foto_path']

        if not usuario:
            mostrar_erro("Busque um usuário primeiro.")
            return

        try:
            # 1. Gerar carteirinha SEM QR Code interno
            card_img = gerar_carteirinha(
                nome=usuario['nome'],
                matricula=usuario['matricula'],
                cargo=usuario.get('cargo', 'Servidor Público'),
                secretaria=usuario.get('secretaria', 'Prefeitura Municipal de Santa Lúzia'),
                foto_path=foto_path,
                qrcode_img=None,   # sem QR dentro da carteirinha
                logo_path="assets/logo.png",
            )

            # 2. Salvar PNG — servidor HTTP já serve esse arquivo
            caminho = salvar_carteirinha(card_img, usuario['login'])

            # 3. QR Code aponta para a URL da carteirinha no servidor local
            url = url_carteirinha(usuario['login'])
            qr_pil, qr_b64, erro_q = GeradorQRCode.gerar_url(url)
            if erro_q:
                mostrar_erro(erro_q)
                return

            # 4. Salvar QR Code em disco na pasta carteirinhas/
            qr_path = str(Path("carteirinhas") / f"qr_{usuario['login']}.png")
            try:
                qr_pil.save(qr_path)
            except Exception as ex:
                print(f"Aviso: não foi possível salvar QR Code: {ex}")

            def abrir_pasta(e):
                import subprocess
                subprocess.Popen(['xdg-open', str(Path(caminho).parent)])

            def imprimir(e):
                import subprocess
                # QR Code já salvo em disco no passo anterior
                qr_path_imp = str(Path("carteirinhas") / f"qr_{usuario['login']}.png")
                if not Path(qr_path_imp).exists():
                    mostrar_erro("QR Code não encontrado. Gere a carteirinha primeiro.")
                    return

                if sys.platform == 'win32':
                    import ctypes
                    try:
                        ctypes.windll.shell32.ShellExecuteW(
                            None, "printto", qr_path_imp, None, None, 0
                        )
                    except Exception:
                        os.startfile(qr_path_imp, "print")
                    mostrar_sucesso("Diálogo de impressão aberto!")
                else:
                    aberto = False
                    for cmd in [
                        ['gtklp', qr_path_imp],
                        ['xdg-open', qr_path_imp],
                        ['eog', qr_path_imp],
                    ]:
                        try:
                            subprocess.Popen(cmd, stderr=subprocess.DEVNULL)
                            aberto = True
                            mostrar_sucesso("Arquivo aberto — use Arquivo → Imprimir para selecionar a impressora.")
                            break
                        except FileNotFoundError:
                            continue
                    if not aberto:
                        mostrar_erro("Nenhum visualizador encontrado. Abra manualmente: " + qr_path_imp)

            card_carteirinha_container.content = ft.Column(
                controls=[
                    # Título
                    ft.Container(
                        content=_titulo_card(
                            ft.icons.QR_CODE_2,
                            "Carteirinha Gerada",
                            "Escaneie o QR Code para visualizar",
                        ),
                        padding=ft.padding.only(left=24, right=24, top=18, bottom=14),
                    ),
                    ft.Divider(height=1, color=COR_BORDAS,
                               leading_indent=24, trailing_indent=24),
                    ft.Container(
                        content=ft.Row(
                            controls=[
                                # QR Code grande para escanear
                                ft.Column(
                                    controls=[
                                        ft.Container(
                                            content=ft.Image(
                                                src_base64=qr_b64,
                                                width=220,
                                                height=220,
                                                fit=ft.ImageFit.CONTAIN,
                                            ),
                                            border=ft.Border(
                                                left=ft.BorderSide(1, COR_BORDAS),
                                                right=ft.BorderSide(1, COR_BORDAS),
                                                top=ft.BorderSide(1, COR_BORDAS),
                                                bottom=ft.BorderSide(1, COR_BORDAS),
                                            ),
                                            border_radius=8,
                                            padding=8,
                                            bgcolor="white",
                                        ),
                                        ft.Container(height=8),
                                        ft.Text(
                                            "Aponte a câmera para o qr code",
                                            size=11, color=COR_TEXTO_LEVE,
                                            text_align=ft.TextAlign.CENTER,
                                        ),
                                    ],
                                    spacing=0,
                                    horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                                ),
                                ft.Container(width=30),
                                # Dados resumidos + ações
                                ft.Column(
                                    controls=[
                                        ft.Text("CARTEIRINHA GERADA COM SUCESSO",
                                                size=10, weight=ft.FontWeight.BOLD,
                                                color=COR_VERDE),
                                        ft.Container(height=12),
                                        ft.Text(usuario['nome'],
                                                size=16, weight=ft.FontWeight.BOLD,
                                                color=COR_TEXTO_PRINCIPAL),
                                        ft.Text(usuario.get('cargo', ''),
                                                size=12, color=COR_TEXTO_SECUNDARIO),
                                        ft.Text(f"Matrícula: {usuario['matricula']}",
                                                size=12, color=COR_TEXTO_SECUNDARIO),
                                        ft.Container(height=20),
                                        ft.Text(f"Arquivo: carteirinha_{usuario['login']}.png",
                                                size=10, color=COR_TEXTO_LEVE),
                                        ft.Container(height=16),
                                        ft.Row(
                                            controls=[
                                                _btn("Abrir Pasta",
                                                     ft.icons.FOLDER_OPEN_OUTLINED,
                                                     abrir_pasta,
                                                     bgcolor=COR_AZUL_PRINCIPAL,
                                                     height=38),
                                                _btn("Imprimir",
                                                     ft.icons.PRINT_OUTLINED,
                                                     imprimir,
                                                     bgcolor="#555e6d",
                                                     height=38),
                                            ],
                                            spacing=8,
                                        ),
                                        ft.Container(height=8),
                                        _btn("Nova Busca", ft.icons.REFRESH,
                                             lambda e: reiniciar(),
                                             bgcolor=COR_VERDE,
                                             width=200, height=38),
                                    ],
                                    spacing=2,
                                    expand=True,
                                ),
                            ],
                            spacing=0,
                            vertical_alignment=ft.CrossAxisAlignment.START,
                        ),
                        padding=ft.padding.symmetric(horizontal=24, vertical=20),
                    ),
                ],
                spacing=0,
            )
            card_carteirinha_container.bgcolor       = "white"
            card_carteirinha_container.border_radius  = 12
            card_carteirinha_container.border = ft.Border(
                left=ft.BorderSide(1, COR_BORDAS), right=ft.BorderSide(1, COR_BORDAS),
                top=ft.BorderSide(1, COR_BORDAS),  bottom=ft.BorderSide(1, COR_BORDAS),
            )
            card_carteirinha_container.shadow = ft.BoxShadow(
                blur_radius=16, spread_radius=0, color="rgba(0,0,0,0.07)")
            card_carteirinha_container.width   = LARGURA_MAXIMA
            card_carteirinha_container.visible = True
            card_foto_container.visible        = False
            page.update()
            mostrar_sucesso("Carteirinha gerada! Escaneie o QR Code.")

        except Exception as ex:
            mostrar_erro(f"Erro ao gerar carteirinha: {ex}")

    # ── ETAPA 2 — Card seleção de foto ────────────────────────────────────────
    preview_foto = ft.Image(width=120, height=150, fit=ft.ImageFit.COVER, visible=False)
    texto_foto   = ft.Text("Nenhuma foto selecionada", size=12, color=COR_TEXTO_LEVE)

    def on_foto_selecionada(e: ft.FilePickerResultEvent):
        if e.files:
            _estado['foto_path'] = e.files[0].path
            preview_foto.src     = e.files[0].path
            preview_foto.visible = True
            texto_foto.value     = e.files[0].name
            page.update()

    file_picker = ft.FilePicker(on_result=on_foto_selecionada)
    page.overlay.append(file_picker)

    card_foto_container.content = _card(
        _titulo_card(ft.icons.PHOTO_CAMERA_OUTLINED, "Foto do Servidor",
                     "Opcional — JPG ou PNG"),
        ft.Column(
            controls=[
                ft.Row(
                    controls=[
                        # Área de preview
                        ft.Container(
                            content=ft.Stack(
                                controls=[
                                    ft.Container(
                                        content=ft.Icon(ft.icons.PERSON_OUTLINED,
                                                        size=48, color=COR_TEXTO_LEVE),
                                        alignment=ft.alignment.center,
                                        width=120, height=150,
                                        bgcolor=COR_AZUL_CLARO,
                                        border_radius=8,
                                    ),
                                    preview_foto,
                                ],
                            ),
                            border_radius=8,
                            clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
                        ),
                        ft.Container(width=20),
                        ft.Column(
                            controls=[
                                texto_foto,
                                ft.Container(height=12),
                                _btn("Selecionar Foto", ft.icons.UPLOAD_OUTLINED,
                                     lambda e: file_picker.pick_files(
                                         allowed_extensions=["jpg", "jpeg", "png"],
                                         dialog_title="Selecionar foto do servidor",
                                     ),
                                     bgcolor=COR_AZUL_PRINCIPAL, width=180),
                                ft.Container(height=8),
                                ft.Text("Sem foto, a carteirinha\nserá gerada com placeholder.",
                                        size=10, color=COR_TEXTO_LEVE),
                            ],
                            spacing=0,
                        ),
                    ],
                    spacing=0,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                ),
                ft.Container(height=16),
                ft.Row(
                    controls=[
                        _btn("Gerar Carteirinha", ft.icons.CREDIT_CARD_OUTLINED,
                             gerar_e_exibir_carteirinha,
                             bgcolor=COR_VERDE, width=200, height=46),
                    ],
                    alignment=ft.MainAxisAlignment.CENTER,
                ),
            ],
            spacing=0,
        ),
        largura=LARGURA_MAXIMA,
    ).content
    card_foto_container.bgcolor      = "white"
    card_foto_container.border_radius = 12
    card_foto_container.border = ft.Border(
        left=ft.BorderSide(1, COR_BORDAS), right=ft.BorderSide(1, COR_BORDAS),
        top=ft.BorderSide(1, COR_BORDAS),  bottom=ft.BorderSide(1, COR_BORDAS),
    )
    card_foto_container.shadow = ft.BoxShadow(blur_radius=16, spread_radius=0,
                                               color="rgba(0,0,0,0.07)")
    card_foto_container.width  = LARGURA_MAXIMA

    # ── ETAPA 1 — Busca e exibição de dados ───────────────────────────────────
    input_login  = ft.TextField(
        label=TEXT_CONFIG.get('search_label', 'Login de Rede'),
        hint_text=TEXT_CONFIG.get('search_hint', 'Digite o sAMAccountName'),
        width=340, border_color=COR_BORDAS,
        focused_border_color=COR_AZUL_PRINCIPAL,
        label_style=ft.TextStyle(color=COR_TEXTO_SECUNDARIO, size=12),
        text_size=13, prefix_icon=ft.icons.PERSON_SEARCH_OUTLINED,
        border_radius=8, bgcolor="white", filled=True, fill_color="white",
    )
    progress_ring = ft.ProgressRing(width=20, height=20, stroke_width=2,
                                    color=COR_AZUL_PRINCIPAL, visible=False)

    def exibir_dados_usuario(usuario, img_b64):
        _estado['usuario'] = usuario

        card_dados_container.content = _card(
            _titulo_card(ft.icons.VERIFIED_USER_OUTLINED, "Usuário Encontrado",
                         "Verifique os dados antes de continuar"),
            ft.Column(
                controls=[
                    ft.Row(
                        controls=[
                            _info_col("NOME COMPLETO", usuario['nome']),
                        ],
                    ),
                    ft.Container(height=12),
                    ft.Row(
                        controls=[
                            _info_col("MATRÍCULA", usuario['matricula']),
                            ft.Container(width=40),
                            _info_col("LOGIN", usuario['login']),
                        ],
                    ),
                    ft.Container(height=12),
                    ft.Row(
                        controls=[
                            _info_col("CARGO", usuario.get('cargo', '—')),
                            ft.Container(width=40),
                            _info_col("SECRETARIA", usuario.get('secretaria', '—')),
                        ],
                    ),
                    ft.Container(height=4),
                    ft.Divider(color=COR_BORDAS),
                    ft.Container(height=4),
                    # QR Code pequeno + botão continuar
                    ft.Row(
                        controls=[
                            ft.Container(
                                content=ft.Image(src_base64=img_b64, width=80, height=80,
                                                 fit=ft.ImageFit.CONTAIN),
                                border=ft.Border(
                                    left=ft.BorderSide(1, COR_BORDAS),
                                    right=ft.BorderSide(1, COR_BORDAS),
                                    top=ft.BorderSide(1, COR_BORDAS),
                                    bottom=ft.BorderSide(1, COR_BORDAS),
                                ),
                                border_radius=6, padding=4,
                            ),
                            ft.Container(width=16),
                            ft.Column(
                                controls=[
                                    ft.Text("QR Code gerado com sucesso.",
                                            size=12, color=COR_TEXTO_SECUNDARIO),
                                    ft.Text("Próximo passo: adicionar a foto.",
                                            size=11, color=COR_TEXTO_LEVE),
                                    ft.Container(height=8),
                                    _btn("Continuar → Adicionar Foto",
                                         ft.icons.ARROW_FORWARD,
                                         lambda e: avancar_para_foto(),
                                         bgcolor=COR_VERDE, width=240),
                                ],
                                spacing=2,
                            ),
                        ],
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                        spacing=0,
                    ),
                ],
                spacing=0,
            ),
            largura=LARGURA_MAXIMA,
        ).content
        card_dados_container.bgcolor      = "white"
        card_dados_container.border_radius = 12
        card_dados_container.border = ft.Border(
            left=ft.BorderSide(1, COR_BORDAS), right=ft.BorderSide(1, COR_BORDAS),
            top=ft.BorderSide(1, COR_BORDAS),  bottom=ft.BorderSide(1, COR_BORDAS),
        )
        card_dados_container.shadow = ft.BoxShadow(blur_radius=16, spread_radius=0,
                                                    color="rgba(0,0,0,0.07)")
        card_dados_container.width   = LARGURA_MAXIMA
        card_dados_container.visible = True

    def avancar_para_foto():
        card_foto_container.visible        = True
        card_carteirinha_container.visible = False
        _estado['foto_path'] = None
        preview_foto.src     = ""
        preview_foto.visible = False
        texto_foto.value     = "Nenhuma foto selecionada"
        page.update()

    def buscar_usuario(e):
        if not input_login.value.strip():
            mostrar_erro("Por favor, digite um login")
            return
        progress_ring.visible = True
        btn_buscar.disabled   = True
        card_dados_container.visible       = False
        card_foto_container.visible        = False
        card_carteirinha_container.visible = False
        page.update()
        try:
            usuario, erro = ldap_manager.buscar_usuario(input_login.value.strip())
            if erro:
                mostrar_erro(erro)
                return
            # QR Code temporário (URL real será gerada após montar a carteirinha)
            url_temp = url_carteirinha(usuario['login'])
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
        card_foto_container.visible        = False
        card_carteirinha_container.visible = False
        _estado.update({'usuario': None, 'qr_pil': None, 'foto_path': None})
        page.update()

    btn_buscar = ft.ElevatedButton(
        content=ft.Row(
            controls=[
                ft.Icon(ft.icons.SEARCH, color="white", size=16),
                ft.Container(width=6),
                ft.Text(TEXT_CONFIG.get('search_button', 'Buscar'), color="white", size=13,
                        weight=ft.FontWeight.W_500),
            ],
            spacing=0,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            tight=True,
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
                    content=_titulo_card(ft.icons.MANAGE_SEARCH, "Buscar Usuário",
                                         "Consulta via Active Directory"),
                    padding=ft.padding.only(left=24, right=24, top=18, bottom=14),
                ),
                ft.Divider(height=1, color=COR_BORDAS, leading_indent=24, trailing_indent=24),
                ft.Container(
                    content=ft.Row(
                        controls=[input_login, progress_ring, btn_buscar],
                        alignment=ft.MainAxisAlignment.CENTER,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                        spacing=12,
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

    # ── Rodapé ────────────────────────────────────────────────────────────────
    # Barra tricolor (substitui a borda laranja — fica no topo do rodapé)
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
                ft.Text(
                    "Prefeitura Municipal de Santa Luzia - MG  |  www.santaluzia.mg.gov.br  |  Gerador de Identificação",
                    size=11,
                    color="white",
                    text_align=ft.TextAlign.CENTER,
                ),
                ft.Container(height=3),
                ft.Row(
                    controls=[
                        ft.Image(
                            src="assets/favicon.ico",
                            height=22,
                            fit=ft.ImageFit.CONTAIN,
                        ),
                        ft.Container(width=8),
                        ft.Text(
                            "Desenvolvido pela Secretaria Municipal de Planejamento, Ciência, Tecnologia e Inovação",
                            size=11,
                            weight=ft.FontWeight.BOLD,
                            color="white",
                        ),
                    ],
                    alignment=ft.MainAxisAlignment.CENTER,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    spacing=0,
                ),
                ft.Container(height=8),
            ],
            spacing=0,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        ),
        bgcolor=COR_AZUL_RODAPE,
        padding=ft.padding.symmetric(horizontal=20, vertical=0),
    )

    # ── Layout ────────────────────────────────────────────────────────────────
    # Layout: page.scroll cuida do scroll geral
    # Rodapé via overlay (position fixed) — sempre visível na base
    area_central = ft.Column(
        controls=[
            card_busca,
            ft.Container(height=14),
            card_dados_container,
            ft.Container(height=14),
            card_foto_container,
            ft.Container(height=14),
            card_carteirinha_container,
        ],
        spacing=0,
        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
    )

    FOOTER_HEIGHT = 68

    # Rodapé no overlay — sempre fixo na base, não scrolla
    page.overlay.append(
        ft.Container(
            content=rodape.content,
            bgcolor=COR_AZUL_RODAPE,
            padding=ft.padding.symmetric(horizontal=20, vertical=0),
            bottom=0,
            left=0,
            right=0,
            height=FOOTER_HEIGHT,
        )
    )

    page.scroll = ft.ScrollMode.AUTO
    page.padding = 0
    page.add(header)
    page.add(
        ft.Container(
            content=area_central,
            padding=ft.padding.only(left=20, right=20, top=24, bottom=FOOTER_HEIGHT+16),
            alignment=ft.alignment.top_center,
        )
    )


if __name__ == "__main__":
    ft.app(target=main)