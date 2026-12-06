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

# cores medidas no PDF oficial assinado
VERMELHO = PatternFill("solid", fgColor="FA5F5F")
CINZA = PatternFill("solid", fgColor="E7E6E6")
CINZA_ESCURO = PatternFill("solid", fgColor="D9D9D9")
AZUL = PatternFill("solid", fgColor="D6DCE4")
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
    """Excel no layout oficial, a partir da mesma grade do PDF e do editor (cores, mesclas, textos)."""
    import math

    from .grade import linhas_visiveis, montar_grade

    f = Folha()
    ws = f.ws

    # cabeçalho institucional
    cab = [l.strip() for l in cfg.cabecalho.splitlines() if l.strip()]
    for i, texto in enumerate(cab):
        f.celula(2, 4, texto, negrito=(i == len(cab) - 1), tamanho=10, borda=False)
        f.nova_linha(14)
    _brasoes(ws, cfg, linhas=len(cab))

    grade = linhas_visiveis(montar_grade(data, escala, secoes, cfg))
    ini = f.linha
    alturas = [0.0] * len(grade)
    for r, l in enumerate(grade):
        for c in l["celulas"]:
            c0, c1 = c["c0"] + 1, c["c1"] + 1
            r0, r1 = ini + r, ini + min(r + c["rs"] - 1, len(grade) - 1)
            if c1 > c0 or r1 > r0:
                ws.merge_cells(start_row=r0, start_column=c0, end_row=r1, end_column=c1)
            tam = round(c["tam"] * 1.35 * 2) / 2   # a planilha sai reduzida na impressão, como a original
            cel = ws.cell(row=r0, column=c0, value=c["texto"])
            cel.font = Font(name="Arial", size=tam, bold=c["negrito"], italic=c["italico"], color=c["cor"])
            cel.alignment = Alignment(horizontal=c["alinhar"], vertical={"top": "top", "middle": "center", "bottom": "bottom"}[c["valign"]],
                                      wrap_text=True)
            fundo = PatternFill("solid", fgColor=c["fundo"]) if c["fundo"] and c["fundo"].upper() != "FFFFFF" else None
            for rr in range(r0, r1 + 1):
                for cc in range(c0, c1 + 1):
                    x = ws.cell(row=rr, column=cc)
                    x.border = BORDA
                    if fundo:
                        x.fill = fundo
            # altura estimada: quantas linhas o texto ocupa na largura da célula
            if r1 == r0:
                capacidade = max(8, sum(LARGURAS[c0 - 1:c1]) * 8.5 / tam)
                n = sum(max(1, math.ceil(len(p) / capacidade)) for p in (c["texto"].split("\n") or [""]))
                alturas[r] = max(alturas[r], n * tam * 1.35 + 2)
    for r, alt in enumerate(alturas):
        ws.row_dimensions[ini + r].height = max(alt, 11)
    f.linha = ini + len(grade)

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

    from .pdf import BRASAO_DIR_PADRAO, BRASAO_ESQ_PADRAO

    for campo, padrao, celula in ((cfg.brasao_esquerdo, BRASAO_ESQ_PADRAO, "A1"), (cfg.brasao_direito, BRASAO_DIR_PADRAO, "E1")):
        try:
            if campo:
                campo.open("rb")
                dados = campo.read()
                campo.close()
            else:
                dados = padrao.read_bytes()  # brasão que já vem com o sistema
            img = XLImage(io.BytesIO(dados))
        except (FileNotFoundError, ValueError, OSError):
            continue
        altura = 14 * linhas * 1.33
        proporcao = altura / img.height
        img.height, img.width = int(altura), int(img.width * proporcao)
        ws.add_image(img, celula)
