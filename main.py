import flet as ft
import os
import sys
import base64
import hashlib
import io
from pathlib import Path
from dotenv import load_dotenv
from Crypto.Cipher import AES
from Crypto.Util.Padding import pad
import qrcode
from ldap3 import Server, Connection, ALL, SUBTREE, Tls
from datetime import datetime
import ssl

from config_loader import config

load_dotenv(override=True)

# ==================== CONFIGURAÇÕES ====================
AD_ENABLED    = config.get('ldap.enabled', True)
AD_SERVER     = config.get('ldap.server', '10.1.100.2')
AD_USER       = config.get('ldap.user', 'testesistemas@santaluzia.int')
AD_PASS       = config.get('ldap.password', 'pmsls1st3m@s@')
AD_BASE_DN    = config.get('ldap.base_dn', 'dc=santaluzia,dc=int')
AD_PORT       = config.get('ldap.port', 636)
AD_PROTOCOL   = config.get('ldap.protocol', 'ldaps')
AD_TLS_VERSION   = config.get('ldap.tls_version', 'TLSv1.2')
AD_VERIFY_CERT   = config.get('ldap.verify_certificate', False)

AES_SECRET_PASSWORD = config.get('security.aes_password', 'sua_senha_secreta_aqui_minimo_32_caracteres')
AES_ALGORITHM       = config.get('security.aes_algorithm', 'AES-256-CBC')

BASE_URL             = config.get('qrcode.base_url', 'https://www.santaluzia.mg.gov.br/info-carteirinha/')
QRCODE_VERSION       = config.get('qrcode.version', 1)
QRCODE_ERROR_CORRECTION = config.get('qrcode.error_correction', 'L')
QRCODE_BOX_SIZE      = config.get('qrcode.box_size', 10)
QRCODE_BORDER        = config.get('qrcode.border', 4)
QRCODES_DIR          = Path(config.get('qrcode.save_directory', 'qrcodes_salvos'))

APP_TITLE      = config.get('app.title', 'Sistema de Identificação - Santa Lúzia')
WINDOW_WIDTH   = config.get('app.window_width', 1200)
WINDOW_HEIGHT  = config.get('app.window_height', 900)

# Paleta
COR_FUNDO           = '#f0f2f5'
COR_AZUL_PRINCIPAL  = '#004b87'
COR_AZUL_CLARO      = '#e8f0f8'
COR_AZUL_RODAPE     = '#1B3D8F'
COR_LARANJA_BORDA   = '#E8680A'
COR_BORDAS          = '#dde1e7'
COR_TEXTO_PRINCIPAL = '#1a1a2e'
COR_TEXTO_SECUNDARIO = '#555e6d'
COR_TEXTO_LEVE      = '#9aa3af'

LARGURA_MAXIMA        = config.get('layout.max_width', 560)
HEADER_LOGO_WIDTH     = config.get('layout.header_logo_width', 180)
HEADER_LOGO_HEIGHT    = config.get('layout.header_logo_height', 65)
FOOTER_LOGO_WIDTH     = config.get('layout.footer_logo_width', 20)
FOOTER_LOGO_HEIGHT    = config.get('layout.footer_logo_height', 24)
QRCODE_DISPLAY_WIDTH  = config.get('layout.qrcode_display_width', 200)
QRCODE_DISPLAY_HEIGHT = config.get('layout.qrcode_display_height', 200)

TEXT_CONFIG = config.get_section('text')
MESSAGES    = config.get_section('messages')

QRCODES_DIR.mkdir(exist_ok=True)


# ==================== CLASSES ====================

class LDAPManager:
    def __init__(self):
        try:
            tls = Tls(validate=ssl.CERT_NONE, version=ssl.PROTOCOL_TLSv1_2)
            self.server = Server(f'{AD_PROTOCOL}://{AD_SERVER}:{AD_PORT}', get_info=ALL, tls=tls)
        except Exception as e:
            print(f"Erro LDAP init: {e}")
            self.server = None

    def conectar(self):
        try:
            if not self.server:
                return None, "Servidor LDAP não configurado"
            conn = Connection(self.server, user=AD_USER, password=AD_PASS, auto_bind=True)
            return conn, None
        except Exception as e:
            return None, MESSAGES.get('error_ldap_connection', 'Erro ao conectar').format(error=str(e))

    def buscar_usuario(self, login):
        conn, erro = self.conectar()
        if erro:
            return None, erro
        try:
            conn.search(AD_BASE_DN, f'(sAMAccountName={login})',
                        attributes=['displayName', 'initials', 'userAccountControl', 'mail'])
            if not conn.entries:
                return None, MESSAGES.get('error_user_not_found', 'Usuário não encontrado').format(login=login)
            u = conn.entries[0]
            uac = int(u.userAccountControl.value) if hasattr(u, 'userAccountControl') else 0
            if bool(uac & 2):
                return None, MESSAGES.get('error_account_disabled', 'Conta desabilitada')
            nome      = str(u.displayName.value) if hasattr(u, 'displayName') else "Não informado"
            matricula = str(u.initials.value)    if hasattr(u, 'initials')     else "Não informada"
            email     = str(u.mail.value)        if hasattr(u, 'mail')         else ""
            conn.unbind()
            return {'login': login, 'nome': nome, 'matricula': matricula, 'email': email}, None
        except Exception as e:
            return None, MESSAGES.get('error_ldap_connection', 'Erro ao buscar').format(error=str(e))
        finally:
            try:
                conn.unbind()
            except:
                pass


class CriptografiaAES:
    @staticmethod
    def gerar_chave():
        return hashlib.sha256(AES_SECRET_PASSWORD.encode()).digest()

    @staticmethod
    def criptografar(dados):
        try:
            chave = CriptografiaAES.gerar_chave()
            iv = os.urandom(16)
            cipher = AES.new(chave, AES.MODE_CBC, iv)
            dados_padded = pad(dados.encode('utf-8'), AES.block_size)
            criptografado = cipher.encrypt(dados_padded)
            return base64.b64encode(iv + criptografado).decode('utf-8'), None
        except Exception as e:
            return None, MESSAGES.get('error_encryption', 'Erro ao criptografar').format(error=str(e))


class GeradorQRCode:
    @staticmethod
    def gerar_qrcode(payload):
        try:
            url = BASE_URL + payload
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
            return img, base64.b64encode(buf.getvalue()).decode(), None
        except Exception as e:
            return None, None, MESSAGES.get('error_qrcode_generation', 'Erro ao gerar QR Code').format(error=str(e))

    @staticmethod
    def salvar_qrcode(img, login):
        try:
            caminho = QRCODES_DIR / f"qr_{login}.png"
            img.save(str(caminho))
            return str(caminho), None
        except Exception as e:
            return None, MESSAGES.get('error_save_qrcode', 'Erro ao salvar').format(error=str(e))


# ==================== UI HELPERS ====================

def _input_field(label, hint, width, icon):
    return ft.TextField(
        label=label,
        hint_text=hint,
        width=width,
        border_color=COR_BORDAS,
        focused_border_color=COR_AZUL_PRINCIPAL,
        label_style=ft.TextStyle(color=COR_TEXTO_SECUNDARIO, size=12),
        text_size=13,
        prefix_icon=icon,
        border_radius=8,
        bgcolor="white",
        filled=True,
        fill_color="white",
    )


def _btn_primary(label, icon, on_click, width=None, height=44):
    row = ft.Row(
        controls=[
            ft.Icon(icon, color="white", size=16),
            ft.Container(width=6),
            ft.Text(label, color="white", size=13, weight=ft.FontWeight.W_500),
        ],
        spacing=0,
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
        tight=True,
    )
    return ft.ElevatedButton(
        content=row,
        on_click=on_click,
        bgcolor=COR_AZUL_PRINCIPAL,
        style=ft.ButtonStyle(
            shape=ft.RoundedRectangleBorder(radius=8),
            elevation=0,
            overlay_color="rgba(255,255,255,0.12)",
        ),
        height=height,
        width=width,
    )


def _info_linha(label, valor):
    return ft.Column(
        controls=[
            ft.Text(label, size=10, weight=ft.FontWeight.BOLD,
                    color=COR_TEXTO_LEVE),
            ft.Text(valor, size=14, weight=ft.FontWeight.W_500,
                    color=COR_TEXTO_PRINCIPAL),
        ],
        spacing=2,
    )


# ==================== MAIN ====================

def main(page: ft.Page):
    page.title = APP_TITLE
    page.window_width = WINDOW_WIDTH
    page.window_height = WINDOW_HEIGHT
    page.bgcolor = COR_FUNDO
    page.theme_mode = ft.ThemeMode.LIGHT
    page.scroll = ft.ScrollMode.AUTO

    ldap_manager = LDAPManager()

    # ── Header ────────────────────────────────────────────────────────────────
    logo = ft.Image(
        src="assets/logo.png",
        width=HEADER_LOGO_WIDTH,
        height=HEADER_LOGO_HEIGHT,
        fit=ft.ImageFit.CONTAIN,
    )

    header = ft.Container(
        content=ft.Column(
            controls=[
                # Barra colorida topo: verde | laranja
                ft.Row(
                    controls=[
                        ft.Container(width=720, height=4, bgcolor="#4CAF50"),
                        ft.Container(width=720, height=4, bgcolor=COR_LARANJA_BORDA),
                    ],
                    spacing=0,
                ),
                # Conteúdo do header
                ft.Container(
                    content=ft.Row(
                        controls=[
                            ft.Row(
                                controls=[
                                    ft.Column(
                                        controls=[
                                            logo,
                                        ],
                                        spacing=2,
                                        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                                    ),
                                    ft.Container(
                                        width=1, height=100, bgcolor=COR_BORDAS,
                                        margin=ft.margin.symmetric(horizontal=20),
                                    ),
                                    ft.Column(
                                        controls=[
                                            ft.Text(
                                                TEXT_CONFIG.get('header_title', 'Gerador de Identificação'),
                                                size=17,
                                                weight=ft.FontWeight.BOLD,
                                                color=COR_AZUL_PRINCIPAL,
                                            ),
                                            ft.Text(
                                                TEXT_CONFIG.get('header_subtitle',
                                                    'Secretaria de Planejamento, Ciência, Tecnologia e Inovação'),
                                                size=13,
                                                color=COR_TEXTO_SECUNDARIO,
                                            ),
                                        ],
                                        spacing=3,
                                    ),
                                ],
                                spacing=0,
                                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                            ),
                            ft.Container(
                                content=ft.Text(
                                    TEXT_CONFIG.get('header_badge', 'PROCURADORIA GERAL DO MUNICÍPIO'),
                                    size=11,
                                    weight=ft.FontWeight.BOLD,
                                    color="white",
                                ),
                                bgcolor=COR_AZUL_PRINCIPAL,
                                padding=ft.padding.symmetric(horizontal=14, vertical=6),
                                border_radius=20,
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

    # ── Helpers de estado ─────────────────────────────────────────────────────
    def mostrar_erro(msg):
        sb = ft.SnackBar(ft.Text(msg, color="white", size=12), bgcolor="#e63946")
        page.overlay.append(sb)
        sb.open = True
        page.update()

    def mostrar_sucesso(msg):
        sb = ft.SnackBar(ft.Text(msg, color="white", size=12), bgcolor="#2a9d5c")
        page.overlay.append(sb)
        sb.open = True
        page.update()

    # ── Campo de login ────────────────────────────────────────────────────────
    input_login = _input_field(
        TEXT_CONFIG.get('search_label', 'Login de Rede'),
        TEXT_CONFIG.get('search_hint', 'Digite o sAMAccountName'),
        340,
        ft.icons.PERSON_SEARCH_OUTLINED,
    )

    progress_ring = ft.ProgressRing(
        width=20, height=20, stroke_width=2,
        color=COR_AZUL_PRINCIPAL, visible=False,
    )

    resultado_container = ft.Container(visible=False, width=LARGURA_MAXIMA)

    def exibir_resultado(usuario, img_base64, img, caminho):
        def salvar(e):
            try:
                mostrar_sucesso(MESSAGES.get('success_save', 'QR Code salvo em: {path}').format(path=caminho))
            except Exception as ex:
                mostrar_erro(str(ex))

        def imprimir(e):
            try:
                if sys.platform == 'win32':
                    os.startfile(caminho, "print")
                    mostrar_sucesso('Enviado para impressão!')
                else:
                    mostrar_erro('Impressão disponível apenas no Windows')
            except Exception as ex:
                mostrar_erro(str(ex))

        qr_img = ft.Image(
            src_base64=img_base64,
            width=QRCODE_DISPLAY_WIDTH,
            height=QRCODE_DISPLAY_HEIGHT,
            fit=ft.ImageFit.CONTAIN,
        )

        resultado_container.content = ft.Container(
            content=ft.Column(
                controls=[
                    # Cabeçalho do card resultado
                    ft.Container(
                        content=ft.Row(
                            controls=[
                                ft.Container(
                                    content=ft.Icon(ft.icons.VERIFIED_USER_OUTLINED,
                                                    color=COR_AZUL_PRINCIPAL, size=18),
                                    bgcolor=COR_AZUL_CLARO,
                                    padding=8,
                                    border_radius=8,
                                ),
                                ft.Container(width=12),
                                ft.Column(
                                    controls=[
                                        ft.Text(
                                            TEXT_CONFIG.get('result_title', 'Usuário Encontrado'),
                                            size=14, weight=ft.FontWeight.BOLD,
                                            color=COR_TEXTO_PRINCIPAL,
                                        ),
                                        ft.Text('Identificação gerada com sucesso',
                                                size=11, color=COR_TEXTO_LEVE),
                                    ],
                                    spacing=2,
                                ),
                            ],
                            spacing=0,
                            vertical_alignment=ft.CrossAxisAlignment.CENTER,
                        ),
                        padding=ft.padding.only(left=24, right=24, top=20, bottom=16),
                    ),
                    ft.Container(height=0, bgcolor=COR_BORDAS,
                                 margin=ft.margin.symmetric(horizontal=24)),
                    ft.Divider(height=1, color=COR_BORDAS,
                               leading_indent=24, trailing_indent=24),
                    # Conteúdo
                    ft.Container(
                        content=ft.Row(
                            controls=[
                                # Dados
                                ft.Column(
                                    controls=[
                                        _info_linha(
                                            TEXT_CONFIG.get('result_name_label', 'NOME COMPLETO'),
                                            usuario['nome'],
                                        ),
                                        ft.Container(height=16),
                                        _info_linha(
                                            TEXT_CONFIG.get('result_id_label', 'MATRÍCULA'),
                                            usuario['matricula'],
                                        ),
                                        ft.Container(height=16),
                                        _info_linha('LOGIN', usuario['login']),
                                        ft.Container(height=24),
                                        ft.Row(
                                            controls=[
                                                _btn_primary(
                                                    TEXT_CONFIG.get('result_save_button', 'Salvar'),
                                                    ft.icons.SAVE_ALT_OUTLINED,
                                                    salvar, height=38,
                                                ),
                                                _btn_primary(
                                                    TEXT_CONFIG.get('result_print_button', 'Imprimir'),
                                                    ft.icons.PRINT_OUTLINED,
                                                    imprimir, height=38,
                                                ),
                                            ],
                                            spacing=10,
                                        ),
                                    ],
                                    spacing=0,
                                    expand=True,
                                ),
                                # QR Code
                                ft.Container(
                                    content=ft.Column(
                                        controls=[
                                            qr_img,
                                            ft.Text('Escaneie para verificar',
                                                    size=10, color=COR_TEXTO_LEVE,
                                                    text_align=ft.TextAlign.CENTER),
                                        ],
                                        spacing=6,
                                        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                                    ),
                                    bgcolor=COR_FUNDO,
                                    border_radius=10,
                                    padding=12,
                                ),
                            ],
                            spacing=24,
                            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                            vertical_alignment=ft.CrossAxisAlignment.START,
                        ),
                        padding=ft.padding.symmetric(horizontal=24, vertical=20),
                    ),
                ],
                spacing=0,
            ),
            bgcolor="white",
            border_radius=12,
            border=ft.Border(
                left=ft.BorderSide(1, COR_BORDAS),
                right=ft.BorderSide(1, COR_BORDAS),
                top=ft.BorderSide(1, COR_BORDAS),
                bottom=ft.BorderSide(1, COR_BORDAS),
            ),
            shadow=ft.BoxShadow(blur_radius=16, spread_radius=0, color="rgba(0,0,0,0.07)"),
        )
        resultado_container.visible = True

    def buscar_usuario(e):
        if not input_login.value.strip():
            mostrar_erro(MESSAGES.get('error_empty_login', 'Por favor, digite um login'))
            return
        progress_ring.visible = True
        btn_buscar.disabled = True
        page.update()
        try:
            usuario, erro = ldap_manager.buscar_usuario(input_login.value.strip())
            if erro:
                mostrar_erro(erro)
                return
            dados = f"{usuario['nome']}|{usuario['matricula']}"
            payload, erro_c = CriptografiaAES.criptografar(dados)
            if erro_c:
                mostrar_erro(erro_c)
                return
            img, img_b64, erro_q = GeradorQRCode.gerar_qrcode(payload)
            if erro_q:
                mostrar_erro(erro_q)
                return
            caminho, erro_s = GeradorQRCode.salvar_qrcode(img, usuario['login'])
            if erro_s:
                mostrar_erro(f"QR Code gerado, mas {erro_s}")
            exibir_resultado(usuario, img_b64, img, caminho)
        except Exception as ex:
            mostrar_erro(MESSAGES.get('error_unexpected', 'Erro inesperado').format(error=str(ex)))
        finally:
            progress_ring.visible = False
            btn_buscar.disabled = False
            page.update()

    btn_buscar = _btn_primary(
        TEXT_CONFIG.get('search_button', 'Buscar'),
        ft.icons.SEARCH,
        buscar_usuario,
        width=120,
        height=48,
    )

    # ── Card de busca ─────────────────────────────────────────────────────────
    card_busca = ft.Container(
        content=ft.Column(
            controls=[
                # Topo do card
                ft.Container(
                    content=ft.Row(
                        controls=[
                            ft.Container(
                                content=ft.Icon(ft.icons.MANAGE_SEARCH,
                                                color=COR_AZUL_PRINCIPAL, size=18),
                                bgcolor=COR_AZUL_CLARO,
                                padding=8,
                                border_radius=8,
                            ),
                            ft.Container(width=12),
                            ft.Column(
                                controls=[
                                    ft.Text(
                                        TEXT_CONFIG.get('search_title', 'Buscar Usuário'),
                                        size=14, weight=ft.FontWeight.BOLD,
                                        color=COR_TEXTO_PRINCIPAL,
                                    ),
                                    ft.Text(
                                        'Consulta via Active Directory',
                                        size=11, color=COR_TEXTO_LEVE,
                                    ),
                                ],
                                spacing=2,
                            ),
                        ],
                        spacing=0,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    ),
                    padding=ft.padding.only(left=24, right=24, top=20, bottom=16),
                ),
                ft.Divider(height=1, color=COR_BORDAS,
                           leading_indent=24, trailing_indent=24),
                # Corpo
                ft.Container(
                    content=ft.Row(
                        controls=[input_login, progress_ring, btn_buscar],
                        alignment=ft.MainAxisAlignment.CENTER,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                        spacing=12,
                    ),
                    padding=ft.padding.symmetric(horizontal=24, vertical=24),
                ),
            ],
            spacing=0,
        ),
        bgcolor="white",
        border_radius=12,
        width=LARGURA_MAXIMA,
        border=ft.Border(
            left=ft.BorderSide(1, COR_BORDAS),
            right=ft.BorderSide(1, COR_BORDAS),
            top=ft.BorderSide(1, COR_BORDAS),
            bottom=ft.BorderSide(1, COR_BORDAS),
        ),
        shadow=ft.BoxShadow(blur_radius=16, spread_radius=0, color="rgba(0,0,0,0.07)"),
    )

    # ── Área central (card + resultado centralizados verticalmente) ───────────
    area_central = ft.Column(
        controls=[
            card_busca,
            ft.Container(height=16),
            resultado_container,
        ],
        spacing=0,
        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
    )

    # ── Rodapé ────────────────────────────────────────────────────────────────
    rodape = ft.Container(
        content=ft.Column(
            controls=[
                ft.Text(
                    TEXT_CONFIG.get('footer_line1',
                        'Prefeitura Municipal de Santa Lúzia - MG  |  www.santaluzia.mg.gov.br'),
                    size=11,
                    color="white",
                    weight=ft.FontWeight.BOLD,
                    text_align=ft.TextAlign.CENTER,
                ),
                ft.Text(
                    TEXT_CONFIG.get('footer_line2',
                        'DESENVOLVIDO PELA SECRETARIA DE PLANEJAMENTO, CIÊNCIA, TECNOLOGIA E INOVAÇÃO'),
                    size=10,
                    color="rgba(255,255,255,0.65)",
                    text_align=ft.TextAlign.CENTER,
                ),
            ],
            spacing=4,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        ),
        bgcolor=COR_AZUL_RODAPE,
        padding=ft.padding.symmetric(horizontal=20, vertical=12),
        border=ft.Border(top=ft.BorderSide(3, COR_LARANJA_BORDA)),
        alignment=ft.alignment.center,
    )

    # ── Rodapé (logo + texto em linha, igual ao modelo) ─────────────────────
    logo_rodape = ft.Image(
        src="assets/logo.ico",
        width=FOOTER_LOGO_WIDTH,
        height=FOOTER_LOGO_HEIGHT,
        fit=ft.ImageFit.CONTAIN,
    )

    rodape = ft.Container(
        content=ft.Row(
            controls=[
                logo_rodape,
                ft.Container(width=10),
                ft.Text(
                    TEXT_CONFIG.get('footer_text',
                        'Desenvolvido pela Secretaria de Planejamento, Ciência, Tecnologia e Inovação'),
                    size=12,
                    weight=ft.FontWeight.BOLD,
                    color="white",
                ),
            ],
            alignment=ft.MainAxisAlignment.CENTER,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            spacing=0,
        ),
        bgcolor=COR_AZUL_RODAPE,
        border=ft.Border(top=ft.BorderSide(2, COR_LARANJA_BORDA)),
        padding=ft.padding.symmetric(horizontal=20, vertical=8),
    )

    # ── Layout principal ──────────────────────────────────────────────────────
    # Sem page.scroll. Column com expand=True na page.
    # Container(expand=True) entre conteúdo e rodapé empurra rodapé para base.
    page.scroll = None
    page.padding = 0

    page.add(
        ft.Column(
            controls=[
                header,
                ft.Container(
                    content=area_central,
                    padding=ft.padding.symmetric(horizontal=20, vertical=40),
                    alignment=ft.alignment.top_center,
                ),
                ft.Container(expand=True),  # spacer — empurra rodapé para baixo
                rodape,
            ],
            spacing=0,
            expand=True,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        )
    )


if __name__ == "__main__":
    ft.app(target=main)