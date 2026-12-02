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
X0 = 7.5 * mm            # margem esquerda da moldura
LARGURA = 195 * mm       # largura da moldura
Y0 = 19 * mm             # a moldura começa na mesma altura do original (medido do topo)
LIMITE = 287 * mm        # a moldura não pode passar daqui
COLUNAS = [LARGURA * f for f in (0.193, 0.153, 0.233, 0.231, 0.19)]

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
    linhas = [[""] * 5 for _ in range(n)]
    estilos = []
    largura_cel = {}     # (linha, coluna) -> largura real da célula (com as colunas mescladas)
    verticais = []       # (linha inicial, linha final, coluna) das células mescladas na vertical
    pad_v, pad_h = 2 * 0.22 * k * mm, 2 * 0.6 * mm

    def paragrafo(c, largura):
        tam = c["tam"]
        fonte = {(True, False): "Helvetica-Bold", (False, False): "Helvetica",
                 (True, True): "Helvetica-BoldOblique", (False, True): "Helvetica-Oblique"}[(c["negrito"], c["italico"])]
        if c.get("uma_linha"):  # reduz só o necessário para caber numa linha (ex.: “ALUNO DE DIA DA 2ª CIA CFP”)
            while tam > 5 and stringWidth(c["texto"], fonte, tam * k) > largura - pad_h:
                tam -= 0.2
        estilo = ParagraphStyle(
            "c", fontName=fonte, fontSize=tam * k, leading=tam * k * 1.15,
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
        ("GRID", (0, 0), (-1, -1), 0.18 * mm, colors.black),
        ("TOPPADDING", (0, 0), (-1, -1), 0.22 * k * mm),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 0.22 * k * mm),
        ("LEFTPADDING", (0, 0), (-1, -1), 0.6 * mm),
        ("RIGHTPADDING", (0, 0), (-1, -1), 0.6 * mm),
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
            alturas[r] = 3 * k * mm
    for ini, fim, c0 in verticais:  # a célula mesclada precisa caber nas linhas que ocupa
        falta = altura(ini, c0) - sum(alturas[ini:fim + 1])
        if falta > 0:
            for r in range(ini, fim + 1):
                alturas[r] += falta / (fim - ini + 1)

    tabela = Table(linhas, colWidths=COLUNAS, rowHeights=alturas)
    tabela.setStyle(TableStyle(estilos))
    return tabela


def _desenhar(c, data, escala, secoes, cfg, k):
    """Desenha a página. Devolve onde a moldura terminou (medido do topo)."""
    def topo(y):  # o reportlab mede de baixo para cima
        return PAGINA_A - y

    centro = X0 + LARGURA / 2

    # cabeçalho institucional (última linha em negrito)
    cab = [l.strip() for l in (cfg.cabecalho or "").splitlines() if l.strip()]
    passo = 3.85 * k * mm
    for i, texto in enumerate(cab):
        c.setFont("Helvetica-Bold" if i == len(cab) - 1 else "Helvetica", 9.6 * k)
        c.drawCentredString(centro, topo(Y0 + 1.2 * mm + 2.9 * k * mm + i * passo), texto)
    alt_cab = max(len(cab) * passo + 1.2 * mm, 13.5 * k * mm)

    for img, lado in ((_brasao(cfg.brasao_esquerdo, BRASAO_ESQ_PADRAO), "esq"),
                      (_brasao(cfg.brasao_direito, BRASAO_DIR_PADRAO), "dir")):
        if not img:
            continue
        iw, ih = img.getSize()
        h = alt_cab - 0.8 * mm
        w = h * iw / ih
        x = X0 + 0.8 * mm if lado == "esq" else X0 + LARGURA - 0.8 * mm - w
        c.drawImage(img, x, topo(Y0 + 0.4 * mm + h), w, h, mask="auto")

    tabela = _montar(data, escala, secoes, cfg, k)
    _, alt_tab = tabela.wrapOn(c, LARGURA, PAGINA_A)
    fim_tab = Y0 + alt_cab + alt_tab
    tabela.drawOn(c, X0, topo(fim_tab))

    # assinatura dentro da moldura
    y_ass = fim_tab + 13 * k * mm
    c.setFont("Helvetica", 6.8 * k)
    c.drawCentredString(centro, topo(y_ass), cfg.assinante_nome or "________________________________")
    c.setFont("Helvetica", 6 * k)
    c.drawCentredString(centro, topo(y_ass + 2.8 * k * mm), cfg.assinante_cargo or "")
    y1 = y_ass + 4.2 * k * mm

    c.setLineWidth(0.25 * mm)
    c.rect(X0, topo(y1), LARGURA, y1 - Y0)  # moldura em volta de tudo
    return y1


def escala_pdf(data, escala, secoes, cfg, dia_nome):
    """PDF de uma página. Se o conteúdo não couber, reduz tudo um pouco e tenta de novo."""
    titulo = f"ESCALA DE SERVICO INTERNO CFP - {data:%d.%m.%y} ({dia_nome})"
    k = 0.84  # escala que reproduz o tamanho do original
    while True:
        saida = io.BytesIO()
        c = canvas.Canvas(saida, pagesize=A4)
        c.setTitle(titulo)
        c.setAuthor(cfg.escalante or "CFAP")
        fim = _desenhar(c, data, escala, secoes, cfg, k)
        if fim <= LIMITE or k <= 0.5:
            c.showPage()
            c.save()
            return saida.getvalue()
        k -= 0.05
