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


def _desenhar(c, data, escala, secoes, cfg, k, link=None):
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

    # assinatura dentro da moldura
    y_ass = fim_tab + 27.1 * k
    c.setFont("Helvetica", 5.6 * k)
    c.drawCentredString(centro, topo(y_ass), cfg.assinante_nome or "________________________________")
    c.drawCentredString(centro, topo(y_ass + 7 * k), cfg.assinante_cargo or "")
    y1 = fim_tab + 35 * k

    c.setLineWidth(0.5)
    c.rect(X0, topo(y1), LARGURA, y1 - Y0)  # moldura em volta de tudo

    # conferir o dispositivo: a faixa amarela e um aviso pequeno abaixo da moldura abrem a página do desenho
    if link and escala.dispositivo in (1, 2, 3):
        url = f"{link.split('#')[0]}#page={escala.dispositivo}"   # abre o PDF dos dispositivos na página do dia
        r = tabela.linha_destaque
        if r is not None:
            y_lin = Y0 + alt_cab + sum(tabela.alturas[:r])
            c.linkURL(url, (X0, topo(y_lin + tabela.alturas[r]), X0 + sum(COLUNAS[:4]), topo(y_lin)), relative=0, thickness=0)
        aviso = f"Conferir o desenho do DISPOSITIVO {escala.dispositivo}: toque aqui"
        azul = colors.Color(43 / 255, 108 / 255, 176 / 255)
        c.setFont("Helvetica-Bold", 6.5)
        c.setFillColor(azul)
        aw = stringWidth(aviso, "Helvetica-Bold", 6.5)
        ax, ay = X0 + LARGURA - aw, y1 + 9
        c.drawString(ax, topo(ay), aviso)
        c.setStrokeColor(azul)
        c.setLineWidth(0.4)
        c.line(ax, topo(ay + 1.4), ax + aw, topo(ay + 1.4))
        c.linkURL(url, (ax, topo(ay + 3), ax + aw, topo(ay - 7)), relative=0, thickness=0)
        c.setFillColor(colors.black)
        c.setStrokeColor(colors.black)
    return y1


def escala_pdf(data, escala, secoes, cfg, dia_nome, link_dispositivo=None):
    """PDF de uma página. Se o conteúdo não couber, reduz tudo um pouco e tenta de novo."""
    from .nomes import nome_base
    titulo = nome_base(data)
    k = 1  # tamanhos iguais aos do original
    while True:
        saida = io.BytesIO()
        c = canvas.Canvas(saida, pagesize=A4)
        c.setTitle(titulo)
        c.setAuthor(cfg.escalante or "CFAP")
        fim = _desenhar(c, data, escala, secoes, cfg, k, link_dispositivo)
        if fim <= LIMITE or k <= 0.5:
            c.showPage()
            c.save()
            return saida.getvalue()
        k -= 0.05
