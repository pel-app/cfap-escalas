"""
Gera o PDF da "Escala de Expediente e Serviço Interno CFP" no layout oficial,
pronto para enviar no grupo ou assinar no gov.br.
"""

import io
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import Image, KeepInFrame, Paragraph, SimpleDocTemplate, Table, TableStyle

VERMELHO = colors.HexColor("#F26B6B")
CINZA = colors.HexColor("#E6E6E6")
AMARELO = colors.HexColor("#FFFF00")
LARGURA = 190 * mm
COLUNAS = [LARGURA * p for p in (0.22, 0.13, 0.245, 0.245, 0.16)]


def _p(texto, tam=6.8, negrito=True, alinhar=TA_CENTER):
    estilo = ParagraphStyle(
        "c", fontName="Helvetica-Bold" if negrito else "Helvetica", fontSize=tam,
        leading=tam + 1.6, alignment=alinhar, textColor=colors.black,
    )
    return Paragraph(escape(str(texto or "")).replace("\n", "<br/>"), estilo)


def _aluno(s):
    return str(s.aluno).upper() if s and s.aluno else "—"


def _imagem(campo, altura):
    if not campo:
        return ""
    try:
        campo.open("rb")
        dados = io.BytesIO(campo.read())
        campo.close()
        img = Image(dados)
        prop = altura / img.drawHeight
        img.drawHeight, img.drawWidth = altura, img.drawWidth * prop
        return img
    except Exception:
        return ""


def escala_pdf(data, escala, secoes, cfg, dia_nome):
    linhas, estilos = [], []

    def linha(celulas, spans=(), fundo=None, fundo_cols=None):
        r = len(linhas)
        celulas = list(celulas) + [""] * (5 - len(celulas))
        linhas.append(celulas)
        for c0, c1 in spans:
            estilos.append(("SPAN", (c0, r), (c1, r)))
        if fundo:
            c0, c1 = fundo_cols or (0, 4)
            estilos.append(("BACKGROUND", (c0, r), (c1, r), fundo))
        return r

    # cabeçalho institucional com brasões
    cab = [l.strip() for l in cfg.cabecalho.splitlines() if l.strip()]
    estilo_cab = ParagraphStyle("cab", fontName="Helvetica", fontSize=8.6, leading=10.4, alignment=TA_CENTER)
    corpo = "<br/>".join(escape(l) for l in cab[:-1])
    if cab:
        corpo += ("<br/>" if corpo else "") + f"<b>{escape(cab[-1])}</b>"
    r_cab = linha([_imagem(cfg.brasao_esquerdo, 17 * mm), Paragraph(corpo, estilo_cab), "", "",
                   _imagem(cfg.brasao_direito, 17 * mm)], spans=[(1, 3)])

    r_ini = linha([_p(cfg.titulo_documento, 9.5)], spans=[(0, 4)], fundo=VERMELHO)
    aux = secoes["cabecalho"][0] if secoes.get("cabecalho") else None
    info = [f"DATA: {data:%d/%m/%Y} ({dia_nome})",
            f"OFICIAL DE DIA: {escala.oficial_dia or '________________'}",
            f"ADJUNTO AO OF. DE DIA: {escala.adjunto or '________________'}"]
    if aux:
        txt = f"{aux['funcao'].nome.upper()}: {_aluno(aux['titular'])}"
        if aux["sobreaviso"]:
            txt += f" / SOBREAVISO: {_aluno(aux['sobreaviso'])}"
        info.append(txt)
    linha([_p("\n".join(info), 8)], spans=[(0, 4)], fundo=CINZA)

    turma = escala.modelo.linhas()
    if turma:
        linha(["", "", "", "", _p("HORÁRIO")], spans=[(0, 3)], fundo=CINZA, fundo_cols=(4, 4))
        for t, pel, hor in turma:
            linha([_p(t), "", _p(pel), "", _p(hor, 6)], spans=[(0, 1), (2, 3)])

    def bloco_vertical(ini, fim, texto):
        if fim > ini:
            estilos.append(("SPAN", (4, ini), (4, fim)))
        linhas[ini][4] = _p(texto, 6.2)

    if secoes.get("balizamento"):
        linha([_p("FUNÇÃO"), "", _p("ALUNOS"), "", _p("HORÁRIO")], spans=[(0, 1), (2, 3)], fundo=CINZA)
        ini = len(linhas)
        for g in secoes["balizamento"]:
            alunos = [_p(_aluno(l["titular"])) for l in g["pares"]] + [""]
            linha([_p(g["funcao"].nome.upper()), "", alunos[0], alunos[1] if len(g["pares"]) > 1 else ""], spans=[(0, 1)])
        item = secoes["balizamento"][0]["item"]
        bloco_vertical(ini, len(linhas) - 1, (item.horario_final if item else "") + (f"\n({item.local})" if item and item.local else ""))

    if secoes.get("aluno_de_dia"):
        linha([_p(t) for t in ("COMPANHIAS", "PELOTÕES", "ALUNO DE DIA", "SOBREAVISO", "HORÁRIO")], fundo=VERMELHO)
        ini = len(linhas)
        for l in secoes["aluno_de_dia"]:
            linha([_p(f"{l['funcao'].nome.upper()} DA {str(l['companhia']).upper()}", 7.4, alinhar=TA_LEFT),
                   _p(l["companhia"].faixa_pelotoes, 7.4), _p(_aluno(l["titular"])), _p(_aluno(l["sobreaviso"]))])
        item = secoes["aluno_de_dia"][0]["item"]
        bloco_vertical(ini, len(linhas) - 1, item.horario_final if item else "")

    if secoes.get("missao"):
        linha([_p("MISSÃO"), "", _p("ALUNO ESCALADO"), _p("ALUNO ESCALADO"), _p("HORÁRIO")], spans=[(0, 1)], fundo=CINZA)
        ini = len(linhas)
        for g in secoes["missao"]:
            alunos = [_p(_aluno(l["titular"])) for l in g["pares"]]
            linha([_p(g["funcao"].nome.upper(), 6.2), "", alunos[0], alunos[1] if len(alunos) > 1 else ""], spans=[(0, 1)])
        item = secoes["missao"][0]["item"]
        bloco_vertical(ini, len(linhas) - 1, item.horario_final if item else "")

    if secoes.get("manutencao"):
        linha([_p("MANUTENÇÃO DO CFAP", 7.6)], spans=[(0, 4)], fundo=VERMELHO)
        linha([_p("LOCAL"), "", "", _p("PELOTÕES")], spans=[(0, 2), (3, 4)])
        por_local = {}
        for m in secoes["manutencao"]:
            por_local.setdefault(m.local, []).append(m)
        for local, ms in por_local.items():
            pels = "/ ".join(f"{m.pelotao.numero}° PELOTÃO" if m.pelotao else "—" for m in ms)
            linha([_p(local.nome.upper()), "", "", _p(pels)], spans=[(0, 2), (3, 4)])

    for t in escala.modelo.textos.all():
        if t.destaque:
            linha([_p(f"{t.titulo}: " + " ".join(t.itens()), 6)], spans=[(0, 4)], fundo=AMARELO)
        else:
            linha([_p(f"{t.titulo}:", 6.2)], spans=[(0, 4)])
            for item in t.itens():
                linha([_p(item, 6, alinhar=TA_LEFT)], spans=[(0, 4)])
    if escala.observacao:
        linha([_p(f"OBS.: {escala.observacao}", 6.2, alinhar=TA_LEFT)], spans=[(0, 4)])
    r_fim = linha([_p(f"ESCALANTE: {cfg.escalante or '________________'}", 6.2, alinhar=TA_LEFT)], spans=[(0, 4)])
    linha([""], spans=[(0, 4)])
    linha([_p((cfg.assinante_nome or "________________________________") + "\n" + cfg.assinante_cargo, 7, negrito=False)],
          spans=[(0, 4)])

    estilos += [
        ("GRID", (0, r_ini), (4, r_fim), 0.6, colors.black),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 0.6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 0.8),
        ("LEFTPADDING", (0, 0), (-1, -1), 2),
        ("RIGHTPADDING", (0, 0), (-1, -1), 2),
        ("ALIGN", (4, r_cab), (4, r_cab), "RIGHT"),
        ("BOTTOMPADDING", (0, r_cab), (-1, r_cab), 3),
    ]
    tabela = Table(linhas, colWidths=COLUNAS, repeatRows=0)
    tabela.setStyle(TableStyle(estilos))

    saida = io.BytesIO()
    doc = SimpleDocTemplate(
        saida, pagesize=A4, leftMargin=10 * mm, rightMargin=10 * mm, topMargin=10 * mm, bottomMargin=10 * mm,
        title=f"Escala de Serviço Interno CFP - {data:%d.%m.%y} ({dia_nome})", author=cfg.escalante or "CFAP",
    )
    # sempre numa página só, como o documento oficial (reduz se for preciso)
    doc.build([KeepInFrame(LARGURA, 277 * mm, [tabela], mode="shrink")])
    return saida.getvalue()
