"""
Exporta a escala do dia para Excel (.xlsx) no mesmo layout do documento oficial
("Escala de Expediente e Serviço Interno CFP"), pronta para ajustar, imprimir
ou salvar em PDF e assinar.
"""

import base64
import io

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

VERMELHO = PatternFill("solid", fgColor="F26B6B")
CINZA = PatternFill("solid", fgColor="E6E6E6")
AMARELO = PatternFill("solid", fgColor="FFFF00")
FINO = Side(style="thin", color="000000")
BORDA = Border(left=FINO, right=FINO, top=FINO, bottom=FINO)
CENTRO = Alignment(horizontal="center", vertical="center", wrap_text=True)
ESQUERDA = Alignment(horizontal="left", vertical="center", wrap_text=True)
LARGURAS = [26, 16, 30, 30, 20]  # colunas A a E


def brasao_data_uri(campo):
    """Imagem do brasão embutida (para o documento HTML), ou ''."""
    if not campo:
        return ""
    try:
        campo.open("rb")
        dados = campo.read()
        campo.close()
    except (FileNotFoundError, ValueError, OSError):
        return ""
    tipo = "png" if dados[:8].startswith(b"\x89PNG") else "jpeg"
    return f"data:image/{tipo};base64,{base64.b64encode(dados).decode()}"


class Folha:
    def __init__(self):
        self.wb = Workbook()
        self.ws = self.wb.active
        self.ws.title = "Escala"
        self.linha = 1
        for i, w in enumerate(LARGURAS, start=1):
            self.ws.column_dimensions[get_column_letter(i)].width = w

    def celula(self, col_ini, col_fim, valor, fill=None, negrito=True, tamanho=8, alinhar=CENTRO, borda=True, linha=None):
        r = linha or self.linha
        ws = self.ws
        if col_fim > col_ini:
            ws.merge_cells(start_row=r, start_column=col_ini, end_row=r, end_column=col_fim)
        c = ws.cell(row=r, column=col_ini, value=valor)
        c.font = Font(name="Arial", size=tamanho, bold=negrito, color="000000")
        c.alignment = alinhar
        for col in range(col_ini, col_fim + 1):
            cc = ws.cell(row=r, column=col)
            if borda:
                cc.border = BORDA
            if fill:
                cc.fill = fill
        return c

    def mesclar_vertical(self, col, linha_ini, linha_fim, valor, tamanho=8):
        ws = self.ws
        if linha_fim > linha_ini:
            ws.merge_cells(start_row=linha_ini, start_column=col, end_row=linha_fim, end_column=col)
        c = ws.cell(row=linha_ini, column=col, value=valor)
        c.font = Font(name="Arial", size=tamanho, bold=True, color="000000")
        c.alignment = CENTRO
        for r in range(linha_ini, linha_fim + 1):
            ws.cell(row=r, column=col).border = BORDA

    def nova_linha(self, altura=None):
        if altura:
            self.ws.row_dimensions[self.linha].height = altura
        self.linha += 1


def _aluno(s):
    return str(s.aluno).upper() if s and s.aluno else "—"


def escala_xlsx(data, escala, secoes, cfg, dia_nome):
    f = Folha()
    ws = f.ws

    # cabeçalho institucional
    cab = [l.strip() for l in cfg.cabecalho.splitlines() if l.strip()]
    for i, texto in enumerate(cab):
        f.celula(2, 4, texto, negrito=(i == len(cab) - 1), tamanho=10, borda=False)
        f.nova_linha(14)
    _brasoes(ws, cfg, linhas=len(cab))

    f.celula(1, 5, cfg.titulo_documento, fill=VERMELHO, tamanho=11)
    f.nova_linha(16)
    aux = secoes["cabecalho"][0] if secoes.get("cabecalho") else None
    info = [
        f"DATA: {data:%d/%m/%Y} ({dia_nome})",
        f"OFICIAL DE DIA: {escala.oficial_dia or '________________'}",
        f"ADJUNTO AO OF. DE DIA: {escala.adjunto or '________________'}",
    ]
    if aux:
        txt = f"{aux['funcao'].nome.upper()}: {_aluno(aux['titular'])}"
        if aux["sobreaviso"]:
            txt += f" / SOBREAVISO: {_aluno(aux['sobreaviso'])}"
        info.append(txt)
    for texto in info:
        f.celula(1, 5, texto, fill=CINZA, tamanho=9)
        f.nova_linha(13)

    linhas_turma = escala.modelo.linhas()
    if linhas_turma:
        f.celula(1, 4, "", borda=True)
        f.celula(5, 5, "HORÁRIO", fill=CINZA)
        f.nova_linha()
        for turma, pelotoes, horario in linhas_turma:
            f.celula(1, 2, turma)
            f.celula(3, 4, pelotoes)
            f.celula(5, 5, horario, tamanho=7)
            f.nova_linha(22)

    if secoes.get("balizamento"):
        f.celula(1, 2, "FUNÇÃO", fill=CINZA)
        f.celula(3, 4, "ALUNOS", fill=CINZA)
        f.celula(5, 5, "HORÁRIO", fill=CINZA)
        f.nova_linha()
        ini = f.linha
        for g in secoes["balizamento"]:
            f.celula(1, 2, g["funcao"].nome.upper())
            for k, l in enumerate(g["pares"]):
                f.celula(3 + k, 3 + k, _aluno(l["titular"]))
            if len(g["pares"]) == 1:
                f.celula(4, 4, "")
            f.nova_linha()
        item = secoes["balizamento"][0]["item"]
        texto = (item.horario_final if item else "") + (f"\n({item.local})" if item and item.local else "")
        f.mesclar_vertical(5, ini, f.linha - 1, texto, tamanho=7)

    if secoes.get("aluno_de_dia"):
        for col, txt in enumerate(["COMPANHIAS", "PELOTÕES", "ALUNO DE DIA", "SOBREAVISO", "HORÁRIO"], start=1):
            f.celula(col, col, txt, fill=VERMELHO)
        f.nova_linha()
        ini = f.linha
        for l in secoes["aluno_de_dia"]:
            f.celula(1, 1, f"{l['funcao'].nome.upper()} DA {str(l['companhia']).upper()}", alinhar=ESQUERDA, tamanho=9)
            f.celula(2, 2, l["companhia"].faixa_pelotoes, tamanho=9)
            f.celula(3, 3, _aluno(l["titular"]))
            f.celula(4, 4, _aluno(l["sobreaviso"]))
            f.nova_linha()
        item = secoes["aluno_de_dia"][0]["item"]
        f.mesclar_vertical(5, ini, f.linha - 1, item.horario_final if item else "", tamanho=7)

    if secoes.get("missao"):
        f.celula(1, 2, "MISSÃO", fill=CINZA)
        f.celula(3, 3, "ALUNO ESCALADO", fill=CINZA)
        f.celula(4, 4, "ALUNO ESCALADO", fill=CINZA)
        f.celula(5, 5, "HORÁRIO", fill=CINZA)
        f.nova_linha()
        ini = f.linha
        for g in secoes["missao"]:
            f.celula(1, 2, g["funcao"].nome.upper(), tamanho=7)
            for k, l in enumerate(g["pares"]):
                f.celula(3 + k, 3 + k, _aluno(l["titular"]))
            if len(g["pares"]) == 1:
                f.celula(4, 4, "")
            f.nova_linha()
        item = secoes["missao"][0]["item"]
        f.mesclar_vertical(5, ini, f.linha - 1, item.horario_final if item else "", tamanho=7)

    if secoes.get("manutencao"):
        f.celula(1, 5, "MANUTENÇÃO DO CFAP", fill=VERMELHO)
        f.nova_linha()
        f.celula(1, 3, "LOCAL")
        f.celula(4, 5, "PELOTÕES")
        f.nova_linha()
        por_local = {}
        for m in secoes["manutencao"]:
            por_local.setdefault(m.local, []).append(m)
        for local, ms in por_local.items():
            f.celula(1, 3, local.nome.upper())
            f.celula(4, 5, "/ ".join(f"{m.pelotao.numero}° PELOTÃO" if m.pelotao else "—" for m in ms))
            f.nova_linha()

    for t in escala.modelo.textos.all():
        if t.destaque:
            f.celula(1, 5, f"{t.titulo}: " + " ".join(t.itens()), fill=AMARELO, tamanho=7)
            f.nova_linha(22)
        else:
            f.celula(1, 5, f"{t.titulo}:", tamanho=7)
            f.nova_linha()
            for item in t.itens():
                f.celula(1, 5, item, tamanho=7, alinhar=ESQUERDA)
                f.nova_linha(11 if len(item) < 150 else 20)
    if escala.observacao:
        f.celula(1, 5, f"OBS.: {escala.observacao}", tamanho=7, alinhar=ESQUERDA)
        f.nova_linha()
    f.celula(1, 5, f"ESCALANTE: {cfg.escalante or '________________'}", tamanho=7, alinhar=ESQUERDA)
    f.nova_linha()
    f.nova_linha(30)
    f.celula(1, 5, cfg.assinante_nome or "________________________________", negrito=False, borda=False)
    f.nova_linha()
    f.celula(1, 5, cfg.assinante_cargo, negrito=False, borda=False)

    # impressão: A4 retrato, cabe numa página de largura
    ws.page_setup.paperSize = ws.PAPERSIZE_A4
    ws.page_setup.orientation = "portrait"
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.print_options.horizontalCentered = True
    ws.page_margins.left = ws.page_margins.right = 0.3
    ws.page_margins.top = ws.page_margins.bottom = 0.4

    saida = io.BytesIO()
    f.wb.save(saida)
    return saida.getvalue()


def _brasoes(ws, cfg, linhas):
    from openpyxl.drawing.image import Image as XLImage

    for campo, celula in ((cfg.brasao_esquerdo, "A1"), (cfg.brasao_direito, "E1")):
        if not campo:
            continue
        try:
            campo.open("rb")
            img = XLImage(io.BytesIO(campo.read()))
            campo.close()
        except (FileNotFoundError, ValueError, OSError):
            continue
        altura = 14 * linhas * 1.33
        proporcao = altura / img.height
        img.height, img.width = int(altura), int(img.width * proporcao)
        ws.add_image(img, celula)
