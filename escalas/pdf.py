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
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas
from reportlab.platypus import Paragraph, Table, TableStyle

from .documento import (
    CORES, CORES_TEXTO, LINHA_EM_BRANCO, blocos_de_texto, cabecalho_dia, info_documento, linhas_manutencao, nome_aluno,
)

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
    info = info_documento(escala, secoes, cfg)
    linhas, estilos = [], []
    largura_cel = {}     # (linha, coluna) -> largura real da célula (com as colunas mescladas)
    verticais = []       # (linha inicial, linha final, coluna inicial, coluna final) das células mescladas na vertical

    def cel(texto, tam=7.2, esquerda=False, cor_texto="000000"):
        estilo = ParagraphStyle(
            "c", fontName="Helvetica-Bold", fontSize=tam * k, leading=tam * k * 1.15,
            alignment=TA_LEFT if esquerda else TA_CENTER, textColor=colors.HexColor("#" + cor_texto),
        )
        return Paragraph(escape(str(texto or "")).replace("\n", "<br/>"), estilo)

    def linha(celulas, spans=(), fundos=()):
        r = len(linhas)
        celulas = list(celulas) + [""] * (5 - len(celulas))
        linhas.append(celulas)
        for c0, c1 in spans:
            estilos.append(("SPAN", (c0, r), (c1, r)))
            largura_cel[(r, c0)] = sum(COLUNAS[c0:c1 + 1])
        for c0, c1, cor in fundos:
            estilos.append(("BACKGROUND", (c0, r), (c1, r), cor))
        return r

    def vertical(ini, fim, texto, tam):
        """Coluna HORÁRIO mesclada ao lado de um grupo de linhas."""
        linhas[ini][4] = cel(texto, tam)
        if fim > ini:
            estilos.append(("SPAN", (4, ini), (4, fim)))
            verticais.append((ini, fim, 4, 4))

    def cabe(texto, tam, largura):
        """Reduz a fonte só o necessário para o texto caber numa linha (ex.: “ALUNO DE DIA DA 2ª CIA CFP”)."""
        disponivel = largura - 2 * 0.6 * mm
        while tam > 5 and stringWidth(texto, "Helvetica-Bold", tam * k) > disponivel:
            tam -= 0.2
        return tam

    def cor(chave):
        return colors.HexColor("#" + CORES[chave][1])

    def extras(posicao):
        """Seções acrescentadas à mão nesta escala (ex.: instrução de tiro), na posição escolhida."""
        for b in info["blocos"].get(posicao, []):
            if b["titulo"]:
                linha([cel(b["titulo"], 10, cor_texto=CORES_TEXTO[b["cor_texto_titulo"]][1])], [(0, 4)],
                      [(0, 4, cor(b["cor_titulo"]))] if b["cor_titulo"] != "branco" else [])
            if len(b["colunas"]) > 1 or (b["colunas"] and b["linhas"]):
                r = linha([""] * 5, fundos=[(0, 4, cor(b["cor_colunas"]))] if b["cor_colunas"] != "branco" else [])
                for (c0, c1), titulo in zip(b["faixas"], b["colunas"]):
                    linhas[r][c0] = cel(titulo, 8.4)
                    if c1 > c0:
                        estilos.append(("SPAN", (c0, r), (c1, r)))
                        largura_cel[(r, c0)] = sum(COLUNAS[c0:c1 + 1])
            ini = len(linhas)
            for cels in b["linhas"]:
                linhas.append([""] * 5)
            for j, ((c0, c1), grupos) in enumerate(zip(b["faixas"], b["mesclas"])):
                for top, bottom in grupos:
                    texto = b["linhas"][top][j]
                    linhas[ini + top][c0] = cel(texto, 6.6)
                    if c1 > c0 or bottom > top:
                        estilos.append(("SPAN", (c0, ini + top), (c1, ini + bottom)))
                        largura_cel[(ini + top, c0)] = sum(COLUNAS[c0:c1 + 1])
                    if bottom > top:
                        verticais.append((ini + top, ini + bottom, c0, c1))
            for nota in b["notas"]:
                linha([cel(nota, 6.8, esquerda=True)], [(0, 4)])

    def par(pares, i):
        return cel(nome_aluno(pares[i]["titular"])) if len(pares) > i else ""

    # título e identificação do dia
    linha([cel(info["titulo"], 10.5)], [(0, 4)], [(0, 4, VERMELHO)])
    linha([cel("\n".join([
        cabecalho_dia(data),
        f"OFICIAL DE DIA: {escala.oficial_dia or LINHA_EM_BRANCO}",
        f"ADJUNTO AO OF. DE DIA: {escala.adjunto or LINHA_EM_BRANCO}",
    ]), 8.6)], [(0, 4)], [(0, 4, CINZA)])
    for aux in secoes.get("cabecalho") or []:
        txt = f"{info['nome_funcao'](aux['funcao'])}: {nome_aluno(aux['titular'])}"
        if aux["funcao"].tem_sobreaviso:
            txt += f"  / SOBREAVISO: {nome_aluno(aux['sobreaviso'])}"
        linha([cel(txt, 8.6)], [(0, 4)])
    extras("depois_cabecalho")

    # turma (com destaque opcional, ex.: “DISPOSITIVO 1 DE ORGANIZAÇÃO DA TROPA” em vermelho sobre amarelo)
    if info["destaque_turma"]:
        linha([cel(info["destaque_turma"], 8.6, cor_texto="FF0000"), "", "", "", cel("HORÁRIO", 6.4)], [(0, 3)],
              [(0, 3, AMARELO), (4, 4, CINZA_ESCURO)])
    else:
        linha(["", "", "", "", cel("HORÁRIO", 6.4)], [(0, 3)], [(0, 4, CINZA_ESCURO)])
    for t, p, h in [(list(x) + ["", "", ""])[:3] for x in info["turma"]]:
        linha([cel(t, 7), "", cel(p, 6.6), "", cel(h, 6)], [(0, 1), (2, 3)])
    extras("depois_turma")

    # balizamento
    if secoes.get("balizamento"):
        linha([cel("FUNÇÃO"), "", cel("ALUNOS"), "", cel("HORÁRIO")], [(0, 1), (2, 3)], [(0, 4, CINZA_ESCURO)])
        ini = len(linhas)
        for g in secoes["balizamento"]:
            linha([cel(info["nome_funcao"](g["funcao"])), "", par(g["pares"], 0), par(g["pares"], 1)], [(0, 1)])
        vertical(ini, len(linhas) - 1, info["horario_balizamento"], 6)
    extras("depois_balizamento")

    # Aluno de Dia das companhias
    if secoes.get("aluno_de_dia"):
        linha([cel(t, 7) for t in ("COMPANHIAS", "PELOTÕES", "ALUNO DE DIA", "SOBREAVISO", "HORÁRIO")],
              fundos=[(0, 4, VERMELHO)])
        ini = len(linhas)
        # como no original: companhias intercaladas (2ª, 4ª e 6ª CIA com cinza; 3ª e 5ª em branco)
        for i, l in enumerate(secoes["aluno_de_dia"]):
            cia, nome = l["companhia"], info["nome_funcao"](l["funcao"])
            rotulo = f"{nome} DA {str(cia).upper()}{info['sufixo_companhia']}" if cia else nome
            linha([cel(rotulo, cabe(rotulo, 8.6, COLUNAS[0])), cel(cia.faixa_pelotoes if cia else "", 8.6),
                   cel(nome_aluno(l["titular"])), cel(nome_aluno(l["sobreaviso"]))], fundos=[(0, 1, CINZA)] if i % 2 == 0 else [])
        vertical(ini, len(linhas) - 1, info["horario_aluno_de_dia"], 6.4)
    extras("depois_aluno_de_dia")

    # missões
    if secoes.get("missao"):
        linha([cel("MISSÃO", 8.4), "", cel("ALUNO ESCALADO"), cel("ALUNO ESCALADO"), cel("HORÁRIO")],
              [(0, 1)], [(0, 4, AZUL)])  # a linha de títulos das missões é toda azul
        ini = len(linhas)
        for g in secoes["missao"]:
            linha([cel(info["nome_funcao"](g["funcao"]), 6.8), "", par(g["pares"], 0), par(g["pares"], 1)],
                  [(0, 1)], [(0, 1, AZUL)])
        vertical(ini, len(linhas) - 1, info["horario_missao"], 6.4)
    extras("depois_missao")

    # manutenção
    manut = linhas_manutencao(secoes.get("manutencao") or [])
    if manut:
        linha([cel("MANUTENÇÃO DO CFAP", 10)], [(0, 4)], [(0, 4, VERMELHO)])
        linha([cel("LOCAL", 8.4), "", "", cel("PELOTÕES", 8.4)], [(0, 2), (3, 4)], [(0, 4, CINZA)])
        for local, pels in manut:
            linha([cel(local, 8.2), "", "", cel(pels, 8.2)], [(0, 2), (3, 4)])
    extras("depois_manutencao")

    # atribuições e observações
    for tipo, ls in blocos_de_texto(info["textos"]):
        if tipo == "obs":
            linha([cel(ls[0], 6.4)], [(0, 4)], [(0, 4, AMARELO)])
        else:
            linha([cel(ls[0], 6.8)], [(0, 4)], [(0, 4, CINZA)])
            for item in ls[1:]:
                linha([cel(item, 6.8, esquerda=True)], [(0, 4)])
    extras("depois_textos")
    if escala.observacao:
        linha([cel(f"OBS.: {escala.observacao}", 6, esquerda=True)], [(0, 4)])
    linha([cel(f"ESCALANTE: {cfg.escalante or LINHA_EM_BRANCO}", 6.8, esquerda=True)], [(0, 4)])

    estilos += [
        ("GRID", (0, 0), (-1, -1), 0.18 * mm, colors.black),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 0.22 * k * mm),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 0.22 * k * mm),
        ("LEFTPADDING", (0, 0), (-1, -1), 0.6 * mm),
        ("RIGHTPADDING", (0, 0), (-1, -1), 0.6 * mm),
    ]
    # Altura de cada linha calculada aqui, pela largura real de cada célula
    # (o reportlab sozinho mede a célula mesclada como se tivesse uma coluna só e deixa a linha alta demais).
    pad_v, pad_h = 2 * 0.22 * k * mm, 2 * 0.6 * mm

    def altura(r, c):
        x = linhas[r][c]
        if not isinstance(x, Paragraph):
            return 0
        return x.wrap(largura_cel.get((r, c), COLUNAS[c]) - pad_h, PAGINA_A)[1] + pad_v

    em_vertical = {(r, c0) for ini, fim, c0, _ in verticais for r in range(ini, fim + 1)}
    alturas = [max([altura(r, c) for c in range(5) if (r, c) not in em_vertical] + [0]) for r in range(len(linhas))]
    for r, alt in enumerate(alturas):
        if alt == 0:   # linha só com a coluna HORÁRIO (ex.: título da turma)
            alturas[r] = altura(r, 4) or 3 * k * mm
    for ini, fim, c0, _ in verticais:  # a célula mesclada precisa caber nas linhas que ocupa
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
