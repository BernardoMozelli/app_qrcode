"""
Gerador de Carteirinha — Prefeitura de Santa Lúzia
Design minimalista seguindo identidade visual SISA/IPTU.
"""

import io
import os
import base64
import numpy as np
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageSequence

W, H = 1012, 638

AZUL        = (  0,  75, 135)
AZUL_CLARO  = (  0,  75, 135)   # azul médio para a barra tricolor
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
    """Carrega logo e remove fundo branco."""
    path = logo_path or LOGO_PNG
    if not Path(str(path)).exists():
        return None
    try:
        src = Image.open(str(path)).convert("RGBA")
        # Se o PNG vier com duas versões (como o arquivo enviado), pegar metade de cima
        if src.height > src.width * 0.7:
            src = src.crop((0, 0, src.width, src.height // 2))
        arr = np.array(src)
        white = (arr[:, :, 0] > 235) & (arr[:, :, 1] > 235) & (arr[:, :, 2] > 235)
        arr[white, 3] = 0
        logo = Image.fromarray(arr)
        # Crop bbox
        mask = arr[:, :, 3] > 10
        if mask.any():
            ys, xs = np.where(mask)
            logo = logo.crop((xs.min(), ys.min(), xs.max(), ys.max()))
        return logo
    except Exception:
        return None


def _redimensionar_foto(foto_path, fw, fh):
    """Abre foto, faz crop centralizado e redimensiona."""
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


def gerar_carteirinha(
    nome: str,
    matricula: str,
    cargo: str,
    secretaria: str,
    foto_path: str | None,
    qrcode_img=None,          # opcional — se None, sem QR na carteirinha
    logo_path: str | None = None,
) -> Image.Image:
    """
    Gera carteirinha e retorna PIL Image.

    Parâmetros:
        nome        — nome completo
        matricula   — matrícula
        cargo       — cargo/função (vem do campo 'title' do AD)
        secretaria  — secretaria (vem do campo 'department' do AD) — usado no badge
        foto_path   — caminho da foto (opcional)
        qrcode_img  — PIL Image do QR Code
        logo_path   — caminho da logo (opcional, usa assets/logo.png por padrão)
    """
    img  = Image.new("RGB", (W, H), BRANCO)
    draw = ImageDraw.Draw(img)

    # ── Barra tricolor no topo (azul | verde | laranja) ─────────
    BARRA_TOP = 4
    terco = W // 3
    draw.rectangle([0,         0, terco,     BARRA_TOP], fill=AZUL)
    draw.rectangle([terco,     0, terco * 2, BARRA_TOP], fill=(76, 175, 80))
    draw.rectangle([terco * 2, 0, W,         BARRA_TOP], fill=LARANJA)

    # ── Header ───────────────────────────────────────────────────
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

    draw = ImageDraw.Draw(img)
    draw.line([(sep_x, BARRA_TOP + 16), (sep_x, BARRA_TOP + HEADER_H - 10)],
              fill=CINZA_LINHA, width=1)
    draw.text((sep_x + 14, BARRA_TOP + 18), "CARTEIRA DE IDENTIFICAÇÃO FUNCIONAL",
              font=_fnt(14, True), fill=AZUL)
    draw.text((sep_x + 14, BARRA_TOP + 42), "Prefeitura Municipal de Santa Lúzia  ·  MG",
              font=_fnt(11), fill=CINZA_LABEL)
    draw.text((sep_x + 14, BARRA_TOP + 60), "Gestão 2025 – 2028",
              font=_fnt(10), fill=CINZA_LABEL)

    # Badge secretaria (direita)
    badge_txt = secretaria if len(secretaria) <= 30 else secretaria[:28] + "…"
    bb = draw.textbbox((0, 0), badge_txt, font=_fnt(10, True))
    bw = bb[2] - bb[0] + 24
    bh = 26
    bx = W - bw - 20
    by = BARRA_TOP + (HEADER_H - bh) // 2
    draw.rounded_rectangle([bx, by, bx + bw, by + bh], radius=13, fill=AZUL)
    draw.text((bx + 12, by + 5), badge_txt, font=_fnt(10, True), fill=BRANCO)

    # Divisor fino sob header (sem barra laranja)
    draw.rectangle([0, BARRA_TOP + HEADER_H, W, BARRA_TOP + HEADER_H + 1], fill=CINZA_LINHA)

    BODY_Y   = BARRA_TOP + HEADER_H + 1
    FOOTER_H = 58
    FOOTER_Y = H - FOOTER_H

    # Corpo cinza claro
    draw.rectangle([0, BODY_Y, W, FOOTER_Y], fill=CINZA_BG)

    # ── Foto ─────────────────────────────────────────────────────
    FX, FY, FW, FH = 36, BODY_Y + 28, 180, 224
    if foto_path and Path(foto_path).exists():
        foto = _redimensionar_foto(foto_path, FW, FH)
        draw.rounded_rectangle([FX, FY, FX + FW, FY + FH], radius=6, fill=CINZA_LINHA)
        img.paste(foto, (FX, FY))
        draw = ImageDraw.Draw(img)
        draw.rounded_rectangle([FX, FY, FX + FW, FY + FH], radius=6,
                                outline=CINZA_LINHA, width=1)
    else:
        draw.rounded_rectangle([FX, FY, FX + FW, FY + FH], radius=6, fill=(210, 218, 230))
        draw.ellipse([FX + 50, FY + 22, FX + 130, FY + 102], fill=(175, 190, 210))
        draw.ellipse([FX + 0,  FY + 145, FX + 180, FY + 248], fill=(175, 190, 210))

    # ── Dados ────────────────────────────────────────────────────
    DX    = FX + FW + 36
    MAX_W = W - DX - 210
    dy    = BODY_Y + 36

    def campo(label, valor, tam):
        nonlocal dy
        draw.text((DX, dy), label.upper(), font=_fnt(9), fill=CINZA_LABEL)
        dy += 14
        for linha in _quebrar(draw, valor, _fnt(tam, True), MAX_W):
            draw.text((DX, dy), linha, font=_fnt(tam, True), fill=PRETO_NOME)
            dy += tam + 6

    from datetime import datetime

    campo("Nome completo", nome, 20)
    draw.line([(DX, dy + 4), (DX + 340, dy + 4)], fill=CINZA_LINHA, width=1)
    dy += 20

    campo("Matrícula", matricula, 18)
    draw.line([(DX, dy + 4), (DX + 340, dy + 4)], fill=CINZA_LINHA, width=1)
    dy += 20

    campo("Cargo", cargo, 15)
    draw.line([(DX, dy + 4), (DX + 340, dy + 4)], fill=CINZA_LINHA, width=1)
    dy += 20

    campo("Secretaria", secretaria, 13)
    draw.line([(DX, dy + 4), (DX + 340, dy + 4)], fill=CINZA_LINHA, width=1)
    dy += 20

    data_emissao = datetime.now().strftime("%d/%m/%Y")
    campo("Data de emissão", data_emissao, 13)

    # ── QR Code (opcional) ───────────────────────────────────────
    if qrcode_img is not None:
        QS = 160
        QX = W - QS - 28
        QY = BODY_Y + 28
        draw.rounded_rectangle([QX - 8, QY - 8, QX + QS + 8, QY + QS + 8],
                                radius=8, fill=BRANCO, outline=CINZA_LINHA, width=1)
        img.paste(qrcode_img.convert("RGB").resize((QS, QS)), (QX, QY))
        _centralizar(draw, "Escaneie para verificar",
                     QY + QS + 12, _fnt(9), CINZA_LABEL, QX - 20, QX + QS + 20)

    # ── Rodapé ───────────────────────────────────────────────────
    # Fundo azul
    draw.rectangle([0, FOOTER_Y, W, H], fill=AZUL)

    # Barra tricolor no topo do rodapé (verde | azul | laranja) — igual ao header
    BARRA_H = 4
    terco   = W // 3
    draw.rectangle([0,         FOOTER_Y, terco,     FOOTER_Y + BARRA_H], fill=AZUL)          # azul
    draw.rectangle([terco,     FOOTER_Y, terco * 2, FOOTER_Y + BARRA_H], fill=(76, 175, 80)) # verde
    draw.rectangle([terco * 2, FOOTER_Y, W,         FOOTER_Y + BARRA_H], fill=LARANJA)       # laranja

    # Linha 1: centralizada, fonte normal
    linha1 = "Prefeitura Municipal de Santa Luzia - MG  |  www.santaluzia.mg.gov.br  |  Gerador de Identificação"
    _centralizar(draw, linha1, FOOTER_Y + BARRA_H + 4, _fnt(10, False), BRANCO)

    # Linha 2: logo + secretaria centralizados na mesma linha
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

    return img


def carteirinha_para_base64(card: Image.Image) -> str:
    buf = io.BytesIO()
    card.save(buf, format="PNG", dpi=(300, 300))
    return base64.b64encode(buf.getvalue()).decode()


def salvar_carteirinha(card: Image.Image, login: str,
                       diretorio: str = "carteirinhas") -> str:
    Path(diretorio).mkdir(exist_ok=True)
    caminho = str(Path(diretorio) / f"carteirinha_{login}.png")
    card.save(caminho, format="PNG", dpi=(300, 300))
    return caminho