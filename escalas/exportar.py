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
    f = Folha()
    ws = f.ws

    # cabeçalho institucional
    cab = [l.strip() for l in cfg.cabecalho.splitlines() if l.strip()]
    for i, texto in enumerate(cab):
        f.celula(2, 4, texto, negrito=(i == len(cab) - 1), tamanho=10, borda=False)
        f.nova_linha(14)
    _brasoes(ws, cfg, linhas=len(cab))

    from .documento import CORES, CORES_TEXTO, blocos_de_texto, info_documento, linhas_manutencao

    doc = info_documento(escala, secoes, cfg)

    def preenchimento(chave):
        return None if chave == "branco" else PatternFill("solid", fgColor=CORES[chave][1])

    def extras(posicao):
        """Seções acrescentadas à mão nesta escala, iguais às do PDF."""
        for b in doc["blocos"].get(posicao, []):
            if b["titulo"]:
                c = f.celula(1, 5, b["titulo"], fill=preenchimento(b["cor_titulo"]), tamanho=10)
                c.font = Font(name="Arial", size=10, bold=True, color=CORES_TEXTO[b["cor_texto_titulo"]][1])
                f.nova_linha(15)
            if len(b["colunas"]) > 1 or (b["colunas"] and b["linhas"]):
                for (c0, c1), titulo in zip(b["faixas"], b["colunas"]):
                    f.celula(c0 + 1, c1 + 1, titulo, fill=preenchimento(b["cor_colunas"]), tamanho=9)
                f.nova_linha()
            ini = f.linha
            for _ in b["linhas"]:
                f.nova_linha(13)
            for j, ((c0, c1), grupos) in enumerate(zip(b["faixas"], b["mesclas"])):
                for top, bottom in grupos:
                    r0, r1 = ini + top, ini + bottom
                    if c1 > c0 or r1 > r0:
                        ws.merge_cells(start_row=r0, start_column=c0 + 1, end_row=r1, end_column=c1 + 1)
                    c = ws.cell(row=r0, column=c0 + 1, value=b["linhas"][top][j])
                    c.font = Font(name="Arial", size=7, bold=True, color="000000")
                    c.alignment = CENTRO
                    for r in range(r0, r1 + 1):
                        for col in range(c0 + 1, c1 + 2):
                            ws.cell(row=r, column=col).border = BORDA
            for nota in b["notas"]:
                f.celula(1, 5, nota, tamanho=7, alinhar=ESQUERDA)
                f.nova_linha()
    f.celula(1, 5, doc["titulo"], fill=VERMELHO, tamanho=11)
    f.nova_linha(16)
    info = [
        f"DATA: {data:%d/%m/%Y} ({dia_nome})",
        f"OFICIAL DE DIA: {escala.oficial_dia or '________________'}",
        f"ADJUNTO AO OF. DE DIA: {escala.adjunto or '________________'}",
    ]
    for texto in info:
        f.celula(1, 5, texto, fill=CINZA, tamanho=9)
        f.nova_linha(13)
    for aux in secoes.get("cabecalho") or []:
        txt = f"{doc['nome_funcao'](aux['funcao'])}: {_aluno(aux['titular'])}"
        if aux["funcao"].tem_sobreaviso:
            txt += f"  / SOBREAVISO: {_aluno(aux['sobreaviso'])}"
        f.celula(1, 5, txt, tamanho=9)
        f.nova_linha(13)
    extras("depois_cabecalho")

    linhas_turma = [(list(x) + ["", "", ""])[:3] for x in doc["turma"]]
    if linhas_turma or doc["destaque_turma"]:
        if doc["destaque_turma"]:
            c = f.celula(1, 4, doc["destaque_turma"], fill=AMARELO, tamanho=9)
            c.font = Font(name="Arial", size=9, bold=True, color="FF0000")
        else:
            f.celula(1, 4, "", fill=CINZA_ESCURO)
        f.celula(5, 5, "HORÁRIO", fill=CINZA_ESCURO)
        f.nova_linha()
        for turma, pelotoes, horario in linhas_turma:
            f.celula(1, 2, turma)
            f.celula(3, 4, pelotoes)
            f.celula(5, 5, horario, tamanho=7)
            f.nova_linha(22)
    extras("depois_turma")

    if secoes.get("balizamento"):
        f.celula(1, 2, "FUNÇÃO", fill=CINZA_ESCURO)
        f.celula(3, 4, "ALUNOS", fill=CINZA_ESCURO)
        f.celula(5, 5, "HORÁRIO", fill=CINZA_ESCURO)
        f.nova_linha()
        ini = f.linha
        for g in secoes["balizamento"]:
            f.celula(1, 2, doc["nome_funcao"](g["funcao"]))
            for k, l in enumerate(g["pares"]):
                f.celula(3 + k, 3 + k, _aluno(l["titular"]))
            if len(g["pares"]) == 1:
                f.celula(4, 4, "")
            f.nova_linha()
        f.mesclar_vertical(5, ini, f.linha - 1, doc["horario_balizamento"], tamanho=7)
    extras("depois_balizamento")

    if secoes.get("aluno_de_dia"):
        for col, txt in enumerate(["COMPANHIAS", "PELOTÕES", "ALUNO DE DIA", "SOBREAVISO", "HORÁRIO"], start=1):
            f.celula(col, col, txt, fill=VERMELHO)
        f.nova_linha()
        ini = f.linha
        for i, l in enumerate(secoes["aluno_de_dia"]):
            fundo = CINZA if i % 2 == 0 else None  # intercalado, como no original
            f.celula(1, 1, f"{doc['nome_funcao'](l['funcao'])} DA {str(l['companhia']).upper()}{doc['sufixo_companhia']}", fill=fundo, tamanho=9)
            f.celula(2, 2, l["companhia"].faixa_pelotoes, fill=fundo, tamanho=9)
            f.celula(3, 3, _aluno(l["titular"]))
            f.celula(4, 4, _aluno(l["sobreaviso"]))
            f.nova_linha()
        f.mesclar_vertical(5, ini, f.linha - 1, doc["horario_aluno_de_dia"], tamanho=7)
    extras("depois_aluno_de_dia")

    if secoes.get("missao"):
        f.celula(1, 2, "MISSÃO", fill=AZUL)
        f.celula(3, 3, "ALUNO ESCALADO", fill=AZUL)
        f.celula(4, 4, "ALUNO ESCALADO", fill=AZUL)
        f.celula(5, 5, "HORÁRIO", fill=AZUL)
        f.nova_linha()
        ini = f.linha
        for g in secoes["missao"]:
            f.celula(1, 2, doc["nome_funcao"](g["funcao"]), fill=AZUL, tamanho=7)
            for k, l in enumerate(g["pares"]):
                f.celula(3 + k, 3 + k, _aluno(l["titular"]))
            if len(g["pares"]) == 1:
                f.celula(4, 4, "")
            f.nova_linha()
        f.mesclar_vertical(5, ini, f.linha - 1, doc["horario_missao"], tamanho=7)
    extras("depois_missao")

    if secoes.get("manutencao"):
        f.celula(1, 5, "MANUTENÇÃO DO CFAP", fill=VERMELHO)
        f.nova_linha()
        f.celula(1, 3, "LOCAL", fill=CINZA)
        f.celula(4, 5, "PELOTÕES", fill=CINZA)
        f.nova_linha()
        for local, pels in linhas_manutencao(secoes["manutencao"]):
            f.celula(1, 3, local)
            f.celula(4, 5, pels)
            f.nova_linha()
    extras("depois_manutencao")

    for tipo, ls in blocos_de_texto(doc["textos"]):
        if tipo == "obs":
            f.celula(1, 5, ls[0], fill=AMARELO, tamanho=7)
            f.nova_linha(22)
        else:
            f.celula(1, 5, ls[0], fill=CINZA, tamanho=7)
            f.nova_linha()
            for item in ls[1:]:
                f.celula(1, 5, item, tamanho=7, alinhar=ESQUERDA)
                f.nova_linha(11 if len(item) < 150 else 20)
    extras("depois_textos")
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
