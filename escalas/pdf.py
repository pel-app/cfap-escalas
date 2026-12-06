"""
Gera o PDF da "Escala de Expediente e Serviço Interno CFP" igual aos documentos oficiais
assinados (28, 29 e 30/11/2026): moldura em volta de tudo, brasão do Estado do Pará à esquerda
e da PMPA à direita, cores medidas nos originais, sempre numa página só.

Não depende de internet nem de serviço externo: usa só a biblioteca reportlab e a fonte
Helvetica, que já vem nela.
"""

import io
from pathlib import Path
from xml.sax.saxutils import escape

from django.conf import settings
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas
from reportlab.platypus import Paragraph, Table, TableStyle


# cores medidas no PDF oficial assinado
VERMELHO = colors.Color(250 / 255, 95 / 255, 95 / 255)
CINZA = colors.Color(231 / 255, 230 / 255, 230 / 255)
CINZA_ESCURO = colors.Color(217 / 255, 217 / 255, 217 / 255)
AZUL = colors.Color(214 / 255, 220 / 255, 228 / 255)
AMARELO = colors.Color(1, 1, 0)

PAGINA_L, PAGINA_A = A4
# medidas tiradas do PDF assinado de 02/12/2026 (em pontos: 1 ponto = 1/72 de polegada)
X0 = 22.8                # margem esquerda da moldura
LARGURA = 549.0          # largura da moldura
Y0 = 54.5                # a moldura começa na mesma altura do original (medido do topo)
LIMITE = 287 * mm        # a moldura não pode passar daqui
COLUNAS = [LARGURA * f for f in (0.1904, 0.1559, 0.2328, 0.2318, 0.1891)]
ENTRELINHA = 1.25        # letra 5,6 → linha de 7,2 pontos, como no original

PASTA_BRASOES = Path(settings.BASE_DIR) / "static" / "brasoes"
BRASAO_ESQ_PADRAO = PASTA_BRASOES / "brasao_estado_para.png"
BRASAO_DIR_PADRAO = PASTA_BRASOES / "brasao_pmpa.png"


def _brasao(campo, padrao):
    """Brasão enviado na Configuração; se não houver, o padrão que já vem com o sistema."""
    if campo:
        try:
            campo.open("rb")
            dados = campo.read()
            campo.close()
            return ImageReader(io.BytesIO(dados))
        except Exception:
            pass
    return ImageReader(str(padrao)) if padrao.exists() else None


def _montar(data, escala, secoes, cfg, k):
    """Tabela do reportlab a partir da grade da escala (a mesma do Excel e do editor)."""
    from .grade import linhas_visiveis, montar_grade

    grade = linhas_visiveis(montar_grade(data, escala, secoes, cfg))
    n = len(grade)
    linha_destaque = next((r for r, l in enumerate(grade) if l.get("chave") == "turma_hdr"
                           and any(c["c0"] == 0 and (c["texto"] or "").strip() for c in l["celulas"])), None)
    linhas = [[""] * 5 for _ in range(n)]
    estilos = []
    largura_cel = {}     # (linha, coluna) -> largura real da célula (com as colunas mescladas)
    verticais = []       # (linha inicial, linha final, coluna) das células mescladas na vertical
    pad_v, pad_h = 2 * 0.1 * k, 2 * 1.2

    def paragrafo(c, largura):
        tam = c["tam"]
        fonte = {(True, False): "Helvetica-Bold", (False, False): "Helvetica",
                 (True, True): "Helvetica-BoldOblique", (False, True): "Helvetica-Oblique"}[(c["negrito"], c["italico"])]
        if c.get("uma_linha"):  # reduz só o necessário para caber numa linha (ex.: “ALUNO DE DIA DA 2ª CIA CFP”)
            while tam > 5 and stringWidth(c["texto"], fonte, tam * k) > largura - pad_h:
                tam -= 0.2
        estilo = ParagraphStyle(
            "c", fontName=fonte, fontSize=tam * k, leading=tam * k * ENTRELINHA,
            alignment={"left": TA_LEFT, "center": TA_CENTER, "right": TA_RIGHT, "justify": TA_JUSTIFY}[c["alinhar"]],
            textColor=colors.HexColor("#" + c["cor"]),
        )
        return Paragraph(escape(c["texto"]).replace("\n", "<br/>"), estilo)

    for r, l in enumerate(grade):
        for c in l["celulas"]:
            c0, c1, r1 = c["c0"], c["c1"], min(r + c["rs"] - 1, n - 1)
            largura = sum(COLUNAS[c0:c1 + 1])
            linhas[r][c0] = paragrafo(c, largura)
            largura_cel[(r, c0)] = largura
            if c1 > c0 or r1 > r:
                estilos.append(("SPAN", (c0, r), (c1, r1)))
            if r1 > r:
                verticais.append((r, r1, c0))
            if c["valign"] != "middle":
                estilos.append(("VALIGN", (c0, r), (c1, r1), {"top": "TOP", "bottom": "BOTTOM"}[c["valign"]]))
            if c["fundo"] and c["fundo"].upper() != "FFFFFF":
                estilos.append(("BACKGROUND", (c0, r), (c1, r1), colors.HexColor("#" + c["fundo"])))

    estilos = [("VALIGN", (0, 0), (-1, -1), "MIDDLE")] + estilos + [
        ("GRID", (0, 0), (-1, -1), 0.4, colors.black),
        ("TOPPADDING", (0, 0), (-1, -1), 0.1 * k),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 0.1 * k),
        ("LEFTPADDING", (0, 0), (-1, -1), 1.2),
        ("RIGHTPADDING", (0, 0), (-1, -1), 1.2),
    ]
    # Altura de cada linha calculada aqui, pela largura real de cada célula
    # (o reportlab sozinho mede a célula mesclada como se tivesse uma coluna só e deixa a linha alta demais).

    def altura(r, c):
        x = linhas[r][c]
        if not isinstance(x, Paragraph):
            return 0
        return x.wrap(largura_cel.get((r, c), COLUNAS[c]) - pad_h, PAGINA_A)[1] + pad_v

    em_vertical = {(r, c0) for ini, fim, c0 in verticais for r in range(ini, fim + 1)}
    alturas = [max([altura(r, c) for c in range(5) if (r, c) not in em_vertical] + [0]) for r in range(n)]
    for r, alt in enumerate(alturas):
        if alt == 0:
            alturas[r] = 7.2 * k
    for ini, fim, c0 in verticais:  # a célula mesclada precisa caber nas linhas que ocupa
        falta = altura(ini, c0) - sum(alturas[ini:fim + 1])
        if falta > 0:
            for r in range(ini, fim + 1):
                alturas[r] += falta / (fim - ini + 1)

    tabela = Table(linhas, colWidths=COLUNAS, rowHeights=alturas)
    tabela.setStyle(TableStyle(estilos))
    tabela.linha_destaque = linha_destaque
    tabela.alturas = alturas
    return tabela


def _desenhar(c, data, escala, secoes, cfg, k):
    """Desenha a página. Devolve onde a moldura terminou (medido do topo)."""
    def topo(y):  # o reportlab mede de baixo para cima
        return PAGINA_A - y

    centro = X0 + LARGURA / 2

    # cabeçalho institucional (última linha em negrito)
    cab = [l.strip() for l in (cfg.cabecalho or "").splitlines() if l.strip()]
    passo = 9.27 * k
    for i, texto in enumerate(cab):
        c.setFont("Helvetica-Bold" if i == len(cab) - 1 else "Helvetica", 7.6 * k)
        c.drawCentredString(centro, topo(Y0 + 8.3 * k + i * passo), texto)
    alt_cab = max(len(cab) * passo, 37 * k)

    for img, lado in ((_brasao(cfg.brasao_esquerdo, BRASAO_ESQ_PADRAO), "esq"),
                      (_brasao(cfg.brasao_direito, BRASAO_DIR_PADRAO), "dir")):
        if not img:
            continue
        iw, ih = img.getSize()
        h = alt_cab + 1.2 if lado == "esq" else alt_cab - 1.2
        w = h * iw / ih
        x = X0 - 0.5 if lado == "esq" else X0 + LARGURA - 9.8 - w
        y = Y0 - 0.5 if lado == "esq" else Y0 + 0.5
        c.drawImage(img, x, topo(y + h), w, h, mask="auto")

    tabela = _montar(data, escala, secoes, cfg, k)
    _, alt_tab = tabela.wrapOn(c, LARGURA, PAGINA_A)
    fim_tab = Y0 + alt_cab + alt_tab
    tabela.drawOn(c, X0, topo(fim_tab))
    c.bookmarkPage("escala")
    r = tabela.linha_destaque
    if r is not None and getattr(cfg, "disp_anexo", True) and escala.dispositivo in DISPOSITIVOS:
        y_lin = Y0 + alt_cab + sum(tabela.alturas[:r])   # tocar no destaque leva ao desenho (2ª página)
        c.linkRect("", "dispositivo", (X0, topo(y_lin + tabela.alturas[r]), X0 + sum(COLUNAS[:4]), topo(y_lin)), relative=0, thickness=0)

    # assinatura dentro da moldura
    y_ass = fim_tab + 27.1 * k
    c.setFont("Helvetica", 5.6 * k)
    c.drawCentredString(centro, topo(y_ass), cfg.assinante_nome or "________________________________")
    c.drawCentredString(centro, topo(y_ass + 7 * k), cfg.assinante_cargo or "")
    y1 = fim_tab + 35 * k

    c.setLineWidth(0.5)
    c.rect(X0, topo(y1), LARGURA, y1 - Y0)  # moldura em volta de tudo
    return y1


def escala_pdf(data, escala, secoes, cfg, dia_nome):
    """PDF de uma página. Se o conteúdo não couber, reduz tudo um pouco e tenta de novo."""
    from .nomes import nome_base
    titulo = nome_base(data)
    k = 1  # tamanhos iguais aos do original
    while True:
        saida = io.BytesIO()
        c = canvas.Canvas(saida, pagesize=A4)
        c.setTitle(titulo)
        c.setAuthor(cfg.escalante or "CFAP")
        fim = _desenhar(c, data, escala, secoes, cfg, k)
        if fim <= LIMITE or k <= 0.5:
            c.showPage()
            if getattr(cfg, "disp_anexo", True) and escala.dispositivo in DISPOSITIVOS:
                pagina_dispositivo(c, data, escala.dispositivo, cfg)
                c.showPage()
            c.save()
            return saida.getvalue()
        k -= 0.05


# ---------------------------------------------------------------------------------------------
# 2ª página: desenho do dispositivo de organização da tropa do dia (documento "DISPOSITIVOS DE
# ORGANIZAÇÃO DA TROPA" do Chefe do Corpo de Alunos). Cada linha: CIA da esquerda, 5 pelotões,
# [eixo central], 5 pelotões, CIA da direita. "ordem" = saída do Parque da Cidade para o CFAP.
def _seq(a, b):
    return list(range(a, b + 1)) if a <= b else list(range(a, b - 1, -1))


DISPOSITIVOS = {
    1: {"linhas": [["3ª CIA", 15, 14, 13, 12, 11, 10, 9, 8, 7, 6, "2ª CIA"],
                   ["5ª CIA", 25, 24, 23, 22, 21, 20, 19, 18, 17, 16, "4ª CIA"],
                   ["", "", "", "", "", "", 30, 29, 28, 27, 26, "6ª CIA"]], "ordem": _seq(6, 30)},
    2: {"linhas": [["5ª CIA", 21, 22, 23, 24, 25, 26, 27, 28, 29, 30, "6ª CIA"],
                   ["3ª CIA", 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, "4ª CIA"],
                   ["", "", "", "", "", "", 10, 9, 8, 7, 6, "2ª CIA"]], "ordem": _seq(30, 6)},
    3: {"linhas": [["5ª CIA", 25, 24, 23, 22, 21, 20, 19, 18, 17, 16, "4ª CIA"],
                   ["2ª CIA", 10, 9, 8, 7, 6, 30, 29, 28, 27, 26, "6ª CIA"],
                   ["", "", "", "", "", "", 15, 14, 13, 12, 11, "3ª CIA"]], "ordem": _seq(16, 30) + _seq(6, 15)},
}
DIAS_ANEXO = ["SEGUNDA-FEIRA", "TERCA-FEIRA", "QUARTA-FEIRA", "QUINTA-FEIRA", "SEXTA-FEIRA", "SABADO", "DOMINGO"]


def pagina_dispositivo(c, data, n, cfg):
    D = DISPOSITIVOS[n]
    rgb = lambda r, g, b: colors.Color(r / 255, g / 255, b / 255)
    AZ, VERM, CIA, PEL, EIXO, BORDA = rgb(31, 56, 100), rgb(166, 25, 46), rgb(252, 239, 199), rgb(238, 243, 250), rgb(228, 231, 236), rgb(150, 160, 175)
    X, W = 8 * mm, 194 * mm
    T = lambda y_mm: PAGINA_A - y_mm * mm     # posição medida do topo, em mm
    meio = X + W / 2
    c.bookmarkPage("dispositivo")

    def centro(t, y, tam, cor, fonte="Helvetica-Bold"):
        c.setFont(fonte, tam)
        c.setFillColor(cor)
        c.drawCentredString(meio, T(y), t)

    centro("DISPOSITIVOS DE ORGANIZAÇÃO DA TROPA", 22, 13, AZ)
    centro(f"Anexo da escala de {data:%d/%m/%Y} ({DIAS_ANEXO[data.weekday()]})", 28, 8.5, rgb(90, 90, 90), "Helvetica")
    c.setFillColor(VERM)
    c.rect(X, T(41), W, 7 * mm, stroke=0, fill=1)
    c.setFillColor(colors.white)
    c.setFont("Helvetica-Bold", 9)
    c.drawString(X + 3 * mm, T(38.9), f"DISPOSITIVO {n}")
    local = (cfg.local_do_dispositivo(n) if hasattr(cfg, "local_do_dispositivo") else "") or "PARQUE DA CIDADE"
    local = "•  " + (local.replace("(", "").replace(")", "").strip() or "PARQUE DA CIDADE")
    centro(local, 47, 10, AZ)
    lw = stringWidth(local, "Helvetica-Bold", 10)
    c.setStrokeColor(AZ)
    c.setLineWidth(0.3 * mm)
    c.line(meio - lw / 2, T(48), meio + lw / 2, T(48))
    centro("VANGUARDA", 55, 7.5, rgb(130, 130, 130), "Helvetica")
    cw, rh, y0 = W / 13, 16, 57
    c.setLineWidth(0.25 * mm)
    for r, ln in enumerate(D["linhas"]):
        cel = ln[:6] + ["EIXO\nCENTRAL"] + ln[6:]
        for col, v in enumerate(cel):
            x, y = X + col * cw, y0 + r * rh
            e_cia, e_eixo = col in (0, 12), col == 6
            c.setFillColor(CIA if e_cia else EIXO if e_eixo else PEL)
            c.setStrokeColor(BORDA)
            c.rect(x, T(y + rh), cw, rh * mm, stroke=1, fill=1)
            t = v if e_eixo else ("" if v == "" else (f"{v}º PEL" if isinstance(v, int) else v))
            if not t:
                continue
            c.setFillColor(rgb(110, 110, 110) if e_eixo else AZ)
            if e_eixo:
                c.setFont("Helvetica-Bold", 5.5)
                c.drawCentredString(x + cw / 2, T(y + rh / 2 - 0.4), "EIXO")
                c.drawCentredString(x + cw / 2, T(y + rh / 2 + 2.0), "CENTRAL")
            else:
                c.setFont("Helvetica-Bold", 7)
                c.drawCentredString(x + cw / 2, T(y + rh / 2 + 1.2), t)
    yR = y0 + 3 * rh
    centro("RETAGUARDA", yR + 4.5, 7.5, rgb(130, 130, 130), "Helvetica")
    c.setFont("Helvetica-Bold", 8.5)
    c.setFillColor(AZ)
    c.drawString(X, T(yR + 13), "LEGENDA")
    for i, (t, cor) in enumerate([("Identificação da Companhia (CIA)", CIA), ("Identificação dos Pelotões (PEL)", PEL),
                                  ("Eixo central de separação dos grupamentos", EIXO)]):
        x = X + i * W / 3
        c.setFillColor(cor)
        c.setStrokeColor(BORDA)
        c.rect(x, T(yR + 23), W / 3, 8 * mm, stroke=1, fill=1)
        c.setFont("Helvetica", 7.5)
        c.setFillColor(rgb(40, 40, 40))
        c.drawCentredString(x + W / 6, T(yR + 20), t)
    # ordem de deslocamento até o CFAP, com setas desenhadas
    yC = yR + 34
    centro("•  CFAP", yC, 10, AZ)
    cwid = stringWidth("•  CFAP", "Helvetica-Bold", 10)
    c.setStrokeColor(AZ)
    c.line(meio - cwid / 2, T(yC + 1), meio + cwid / 2, T(yC + 1))
    fonte, tam = "Helvetica-Bold", 9
    seta, pad, linha_h = 6 * mm, 4 * mm, 5.2
    itens = [f"{p}º PEL" for p in D["ordem"]]
    pos, cx, cy, linhas = [], X + pad, yC + 10, 1
    for i, t in enumerate(itens):
        w = stringWidth(t, fonte, tam) + (seta if i < len(itens) - 1 else 0)
        if cx + w > X + W - pad:
            cx, cy, linhas = X + pad, cy + linha_h, linhas + 1
        pos.append((t, cx, cy))
        cx += w
    c.setFillColor(rgb(222, 233, 245))
    c.setLineWidth(0.4 * mm)
    c.rect(X, T(yC + 4 + linhas * linha_h + 5), W, (linhas * linha_h + 5) * mm, stroke=1, fill=1)
    c.setFont(fonte, tam)
    c.setLineWidth(0.3 * mm)
    for i, (t, x, y) in enumerate(pos):
        c.setFillColor(AZ)
        c.drawString(x, T(y), t)
        if i < len(pos) - 1:
            ax, ay = x + stringWidth(t, fonte, tam) + 1 * mm, T(y - 1.1)
            fim = ax + seta - 2.6 * mm
            c.line(ax, ay, fim, ay)
            p = c.beginPath()
            p.moveTo(fim, ay - 0.9 * mm)
            p.lineTo(fim, ay + 0.9 * mm)
            p.lineTo(fim + 1.2 * mm, ay)
            p.close()
            c.drawPath(p, stroke=0, fill=1)
    yO = yC + 4 + linhas * linha_h + 13
    c.setFillColor(rgb(30, 30, 30))
    c.setFont("Helvetica-Bold", 8)
    c.drawString(X, T(yO), "Observação:")
    ow = stringWidth("Observação: ", "Helvetica-Bold", 8)
    c.setFont("Helvetica", 8)
    c.drawString(X + ow, T(yO), "a disposição gráfica representa a distribuição dos Pelotões por Companhia, conforme o dispositivo indicado.")
    # voltar para a escala
    tv = "< Voltar para a escala (página 1)"
    centro(tv, yO + 14, 9, rgb(43, 108, 176))
    vw = stringWidth(tv, "Helvetica-Bold", 9)
    c.setStrokeColor(rgb(43, 108, 176))
    c.setLineWidth(0.2 * mm)
    c.line(meio - vw / 2, T(yO + 15), meio + vw / 2, T(yO + 15))
    c.linkRect("", "escala", (meio - vw / 2 - 2 * mm, T(yO + 16), meio + vw / 2 + 2 * mm, T(yO + 9)), relative=0, thickness=0)
    centro("CFAP – CENTRO DE FORMAÇÃO E APERFEIÇOAMENTO DE PRAÇAS", 285, 7.5, rgb(90, 90, 90), "Helvetica")
