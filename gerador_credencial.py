"""
Gerador de Credencial — Prefeitura de Santa Lúzia
Suporte a Layout Dinâmico (Upload de PNG) ou Design Padrão via código.

CORREÇÕES PARA EXE:
- Suporte a caminhos no PyInstaller (sys._MEIPASS)
- Suporte a fontes do Windows
- Caminhos absolutos para credenciais
"""

import io
import os
import sys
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


# ── FUNÇÕES AUXILIARES PARA COMPATIBILIDADE COM EXE ──

def _get_base_dir():
    """Retorna o diretório base (onde está o .exe ou o script)"""
    if getattr(sys, 'frozen', False):
        # Executando como .exe (PyInstaller)
        return Path(sys.executable).parent
    else:
        # Executando como script Python
        return Path(__file__).parent


def _get_assets_dir():
    """Retorna o diretório de assets (funciona em .py e .exe)"""
    if getattr(sys, 'frozen', False):
        # Executando como .exe (PyInstaller)
        # sys._MEIPASS é o diretório temporário onde PyInstaller extrai os arquivos
        base_dir = Path(sys._MEIPASS)
    else:
        # Executando como script Python
        base_dir = Path(__file__).parent
    return base_dir / "assets"


ASSETS_DIR = _get_assets_dir()
LOGO_PNG = ASSETS_DIR / "logo.png"


def _fnt(tam, bold=False):
    """
    Carrega fonte TrueType com fallback para Windows, Linux e macOS.
    Garante que o texto seja renderizado com qualidade em qualquer SO.
    """
    
    # Caminhos por sistema operacional
    font_paths = []
    
    if sys.platform == "win32":
        # Windows — procura por fontes comuns
        font_names = ['arial', 'calibri', 'segoeui', 'arial']
        for name in font_names:
            if bold:
                font_paths.append(f"C:\\Windows\\Fonts\\{name}bd.ttf")
            else:
                font_paths.append(f"C:\\Windows\\Fonts\\{name}.ttf")
    elif sys.platform == "darwin":
        # macOS
        font_paths = [
            f"/Library/Fonts/Arial{' Bold' if bold else ''}.ttf",
            f"/System/Library/Fonts/Helvetica.ttc",
            "/Library/Fonts/Arial.ttf",
        ]
    else:
        # Linux
        font_paths = [
            f"/usr/share/fonts/truetype/dejavu/DejaVuSans{'-Bold' if bold else ''}.ttf",
            f"/usr/share/fonts/truetype/liberation/LiberationSans-{'Bold' if bold else 'Regular'}.ttf",
            f"/usr/share/fonts/truetype/ubuntu/Ubuntu{'-B' if bold else ''}.ttf",
        ]
    
    # Tentar carregar a primeira fonte disponível
    for p in font_paths:
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, tam)
            except Exception:
                continue
    
    # Fallback: fonte padrão (não ideal, mas funciona)
    # Nota: em produção, isso não deve acontecer se as fontes estiverem instaladas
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


def _detectar_cores_texto(img: "Image.Image", fx, fy, fw, fh, dx, dy, max_w, altura=100):
    """
    Analisa a luminosidade média da região onde o texto será colocado.
    Retorna (cor_texto, cor_label):
      - Fundo escuro  → texto claro (branco)
      - Fundo claro   → texto escuro (preto)
    """
    try:
        # Recortar a região dos dados (onde vai o texto)
        x1 = max(0, dx)
        y1 = max(0, dy)
        x2 = min(img.width,  dx + max_w)
        y2 = min(img.height, dy + altura)
        if x2 <= x1 or y2 <= y1:
            raise ValueError("Região inválida")
        regiao = img.crop((x1, y1, x2, y2)).convert("RGB")
        arr    = np.array(regiao, dtype=float)
        # Luminosidade percebida (fórmula ITU-R BT.601)
        lum = 0.299*arr[:,:,0] + 0.587*arr[:,:,1] + 0.114*arr[:,:,2]
        lum_media = lum.mean()
        escuro = lum_media < 128
        if escuro:
            return (255, 255, 255), (200, 200, 200)   # texto branco, label cinza claro
        else:
            return (25, 30, 45),    (120, 130, 145)    # texto escuro, label cinza médio
    except Exception:
        return (25, 30, 45), (120, 130, 145)           # fallback: texto escuro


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

        logo_ico_path = ASSETS_DIR / "favicon.ico"
        if not logo_ico_path.exists():
            logo_ico_path = _get_base_dir() / "favicon.ico"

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
    
    if usar_template:
        # Coordenadas ajustadas para o template enviado pelo usuário
        FX, FY, FW, FH = 31, 222, 214, 272  
        QS = 260                           
        QX = 705                           
        QY = 222                           
        DX = FX + FW + 40                  
        MAX_W = QX - DX - 40               
        dy = FY                            
        MOSTRAR_BOX_FOTO = False           
        MOSTRAR_BOX_QR = False

        # Detectar automaticamente se o fundo é escuro ou claro
        COR_TEXTO, COR_LABEL = _detectar_cores_texto(img, FX, FY, FW, FH, DX, int(FY), MAX_W, altura=120)
    else:
        # Layout Padrão (Fundo Branco)
        BODY_Y = 95
        FX, FY, FW, FH = 24, BODY_Y + 36, 220, 280
        QS = 280
        QX = W - QS - 24
        QY = BODY_Y + 36
        DX = FX + FW + 40
        MAX_W = W - DX - 330
        dy = BODY_Y + 36
        MOSTRAR_BOX_FOTO = True
        MOSTRAR_BOX_QR = True
        
        COR_TEXTO = PRETO_NOME
        COR_LABEL = CINZA_LABEL

    # ── Foto ──
    if foto_path and Path(foto_path).exists():
        foto = _redimensionar_foto(foto_path, FW, FH)
        if MOSTRAR_BOX_FOTO:
            draw.rounded_rectangle([FX, FY, FX + FW, FY + FH], radius=6, fill=CINZA_LINHA)
        img.paste(foto, (FX, FY))
        draw = ImageDraw.Draw(img)
        if MOSTRAR_BOX_FOTO:
            draw.rounded_rectangle([FX, FY, FX + FW, FY + FH], radius=6, outline=CINZA_LINHA, width=1)
    else:
        if MOSTRAR_BOX_FOTO:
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
    def campo(label, valor, tam_valor, tam_label=12, negrito=True):
        nonlocal dy
        # Agora usa COR_LABEL em vez de CINZA_LABEL fixo
        draw.text((DX, dy), label.upper(), font=_fnt(tam_label), fill=COR_LABEL)
        dy += tam_label + 8
        for linha in _quebrar(draw, valor, _fnt(tam_valor, negrito), MAX_W):
            # Agora usa COR_TEXTO em vez de PRETO_NOME fixo
            draw.text((DX, dy), linha, font=_fnt(tam_valor, negrito), fill=COR_TEXTO)
            dy += tam_valor + 8

    from datetime import datetime
    LARGURA_LINHA = MAX_W 

    campo("Nome completo", nome, 28, 10, True)
    draw.line([(DX, dy + 5), (DX + LARGURA_LINHA, dy + 5)], fill=CINZA_LINHA, width=1)
    dy += 24

    campo("Matrícula", matricula, 24, 10, True)
    draw.line([(DX, dy + 5), (DX + LARGURA_LINHA, dy + 5)], fill=CINZA_LINHA, width=1)
    dy += 24

    campo("Secretaria", secretaria, 18, 10, True)
    draw.line([(DX, dy + 5), (DX + LARGURA_LINHA, dy + 5)], fill=CINZA_LINHA, width=1)
    dy += 24

    data_emissao = datetime.now().strftime("%d/%m/%Y")
    campo("Data de emissão", data_emissao, 14, 10, True)

    # ── QR Code ──
    if qrcode_img is not None:
        if MOSTRAR_BOX_QR:
            draw.rounded_rectangle([QX - 8, QY - 8, QX + QS + 8, QY + QS + 8], radius=8, fill=BRANCO, outline=CINZA_LINHA, width=1)
        img.paste(qrcode_img.convert("RGB").resize((QS, QS)), (QX, QY))
        if not usar_template:
            _centralizar(draw, "Escaneie para verificar", QY + QS + 20, _fnt(12), CINZA_LABEL, QX - 20, QX + QS + 20)
        else:
            # No template, centralizar abaixo do QR Code
            _centralizar(draw, "Escaneie para verificar", QY + QS + 10, _fnt(11), CINZA_LABEL, QX, QX + QS)

    return img


def credencial_para_base64(card: Image.Image) -> str:
    buf = io.BytesIO()
    card.save(buf, format="PNG", dpi=(300, 300))
    return base64.b64encode(buf.getvalue()).decode()


def salvar_credencial(card: Image.Image, login: str, diretorio: str = "credencials") -> str:
    """
    Salva a credencial em PDF com resolução 300 DPI.
    
    CORREÇÃO PARA EXE:
    - Usa o diretório base (onde está o .exe ou o script)
    - Garante que o arquivo é salvo no local correto
    """
    base_dir = _get_base_dir()
    cred_dir = base_dir / diretorio
    cred_dir.mkdir(exist_ok=True)
    
    caminho = str(cred_dir / f"credencial_{login}.pdf")
    
    # Converte RGB para garantir compatibilidade com PDF
    card_rgb = card.convert("RGB")
    card_rgb.save(caminho, format="PDF", resolution=300)
    
    return caminho
