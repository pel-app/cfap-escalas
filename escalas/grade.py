"""
A escala como uma grade de 5 colunas — o mesmo “desenho” usado pelo PDF, pelo Excel e pelo
editor visual (que funciona como editar a planilha à mão).

Cada linha:  {"chave", "secao", "celulas": [...], "pode_ocultar"}
Cada célula: {"chave", "texto", "c0", "c1", "rs" (linhas que ocupa), "fundo" (hex ou None),
              "cor" (hex), "tam", "esquerda", "uma_linha", "tipo", ...}
  tipo: "fixo"  -> texto do documento (pode ser mudado à mão)
        "aluno" -> aluno escalado (muda pelo botão Trocar; aqui só a cor)
        "extra" -> parte de uma seção acrescentada (ex.: instrução de tiro)

Mudanças feitas à mão (em EscalaDia.ajustes, valem daqui para frente como o resto do formato):
  "estilos":        {chave_da_celula: {"fundo": "5B9BD5" ou "" (sem cor), "cor": "FF0000"}}
  "textos_celula":  {chave_da_celula: "novo texto"}
  "ocultas":        [chave_da_linha, ...]   (linhas tiradas do documento)
  "divisoes":       {chave_da_linha: [1, 3, 1]}   (linha de texto dividida em colunas; soma 5)
Nas seções acrescentadas: "larguras" escolhe a largura das colunas e a célula “<<” fica juntada com a da esquerda.
"""

from .documento import (
    largura_valida, CORES, CORES_TEXTO, LINHA_EM_BRANCO, blocos_de_texto, cabecalho_dia, info_documento, linhas_manutencao, nome_aluno,
)

VERMELHO, CINZA, CINZA_ESCURO = CORES["vermelho"][1], CORES["cinza"][1], CORES["cinza_escuro"][1]
AZUL_CLARO, AMARELO = CORES["azul_claro"][1], CORES["amarelo"][1]

SECAO_POSICAO = {
    "cabecalho": "depois_cabecalho", "turma": "depois_turma", "balizamento": "depois_balizamento",
    "aluno_de_dia": "depois_aluno_de_dia", "missao": "depois_missao", "manutencao": "depois_manutencao",
    "textos": "depois_textos", "fim": "depois_textos",
}


def C(texto, c0, c1=None, tam=5.6, fundo=None, cor="000000", esquerda=False, rs=1, tipo="fixo", **extra):
    return dict(texto=str(texto or ""), c0=c0, c1=c0 if c1 is None else c1, tam=tam, fundo=fundo, cor=cor,
                esquerda=esquerda, rs=rs, tipo=tipo, **extra)


def montar_grade(data, escala, secoes, cfg):
    info = info_documento(escala, secoes, cfg)
    aj = escala.ajustes or {}
    linhas = []

    def L(chave, secao, celulas, pode_ocultar=False):
        for c in celulas:
            c.setdefault("chave", f"{chave}:{c['c0']}")
        linhas.append({"chave": chave, "secao": secao, "celulas": celulas, "pode_ocultar": pode_ocultar})

    def aluno(servico, chave, tam=5.6, rotulo=""):
        return C(nome_aluno(servico), 0, tam=tam, tipo="aluno", chave=chave,
                 vagas=[{"id": servico.pk, "rotulo": rotulo}] if servico else [])

    def extras(posicao):
        for b in info["blocos"].get(posicao, []):
            bid = b["id"]
            sec = f"extra:{bid}"
            if b["titulo"]:
                fundo = None if b["cor_titulo"] == "branco" else CORES[b["cor_titulo"]][1]
                L(f"x{bid}_titulo", sec, [C(b["titulo"], 0, 4, tam=7.6, fundo=fundo, cor=CORES_TEXTO[b["cor_texto_titulo"]][1],
                                            tipo="extra", bloco=bid, parte="titulo")])
            if len(b["colunas"]) > 1 or (b["colunas"] and b["linhas"]):
                fundo = None if b["cor_colunas"] == "branco" else CORES[b["cor_colunas"]][1]
                L(f"x{bid}_cols", sec, [C(t, c0, c1, tam=6.6, fundo=fundo, tipo="extra", bloco=bid, parte="coluna", j=j)
                                        for j, ((c0, c1), t) in enumerate(zip(b["faixas"], b["colunas"]))])
            # células de cada linha, respeitando as mescladas (vazia = junta com a de cima)
            topo = {}
            for j, grupos in enumerate(b["mesclas"]):
                for t, f in grupos:
                    topo[(t, j)] = f - t + 1
            for r, cels in enumerate(b["linhas"]):
                celulas, ult = [], None
                for j, (c0, c1) in enumerate(b["faixas"]):
                    # “<<” = juntada com a célula da esquerda (como mesclar no Excel); “<>” = célula em branco (linha vazia pintada)
                    if cels[j] == "<<" and ult and ult["rs"] == 1 and topo.get((r, j)) == 1:
                        ult["c1"] = c1
                        ult["hs"] += 1
                        continue
                    if (r, j) not in topo:
                        ult = None
                        continue
                    ult = C("" if cels[j] in ("<<", "<>") else "—" if cels[j] == "-" else cels[j], c0, c1, tam=5.6, rs=topo[(r, j)], tipo="extra",
                            bloco=bid, parte="celula", r=r, j=j, hs=1)
                    celulas.append(ult)
                L(f"x{bid}_l{r}", sec, celulas)
            for n, nota in enumerate(b["notas"]):
                L(f"x{bid}_n{n}", sec, [C(nota, 0, 4, tam=5.6, esquerda=True, tipo="extra", bloco=bid, parte="nota", r=n)])

    # título e identificação do dia
    L("titulo", "cabecalho", [C(info["titulo"], 0, 4, tam=9.4, fundo=VERMELHO)])
    L("data", "cabecalho", [C("\n".join([
        cabecalho_dia(data),
        f"OFICIAL DE DIA: {escala.oficial_dia or LINHA_EM_BRANCO}",
        f"ADJUNTO AO OF. DE DIA: {escala.adjunto or LINHA_EM_BRANCO}",
    ]), 0, 4, tam=7.6, fundo=CINZA, tipo="oficial")])
    for aux in secoes.get("cabecalho") or []:
        nome_f = info["nome_funcao"](aux["funcao"])
        txt = f"{nome_f}: {nome_aluno(aux['titular'])}"
        vagas = [{"id": aux["titular"].pk, "rotulo": nome_f}] if aux["titular"] else []
        if aux["funcao"].tem_sobreaviso:
            txt += f"  / SOBREAVISO: {nome_aluno(aux['sobreaviso'])}"
            if aux["sobreaviso"]:
                vagas.append({"id": aux["sobreaviso"].pk, "rotulo": f"{nome_f} (sobreaviso)"})
        L("aux", "cabecalho", [C(txt, 0, 4, tam=7.6, tipo="aluno", vagas=vagas)], pode_ocultar=True)
    extras("depois_cabecalho")

    # turma: a linha “HORÁRIO” pode ter o destaque (vermelho sobre amarelo)
    if info["destaque_turma"]:
        L("turma_hdr", "turma", [C(info["destaque_turma"], 0, 3, tam=7.6, fundo=AMARELO, cor="FF0000"),
                                 C("HORÁRIO", 4, tam=5.6, fundo=CINZA_ESCURO)])
    else:
        L("turma_hdr", "turma", [C("", 0, 3, fundo=CINZA_ESCURO), C("HORÁRIO", 4, tam=5.6, fundo=CINZA_ESCURO)])
    for i, (t, p, h) in enumerate([(list(x) + ["", "", ""])[:3] for x in info["turma"]]):
        L(f"turma_{i}", "turma", [C(t, 0, 1, tam=6.6), C(p, 2, 3, tam=5.6), C(h, 4, tam=5.6)], pode_ocultar=True)
    extras("depois_turma")

    # balizamento
    if secoes.get("balizamento"):
        L("baliz_hdr", "balizamento", [C("FUNÇÃO", 0, 1, fundo=CINZA_ESCURO), C("ALUNOS", 2, 3, fundo=CINZA_ESCURO),
                                       C("HORÁRIO", 4, fundo=CINZA_ESCURO)])
        n = len(secoes["balizamento"])
        for i, g in enumerate(secoes["balizamento"]):
            cels = [C(info["nome_funcao"](g["funcao"]), 0, 1)]
            for k in range(2):
                if len(g["pares"]) > k:
                    a = aluno(g["pares"][k]["titular"], f"baliz_{i}:{2 + k}")
                    a["c0"] = a["c1"] = 2 + k
                    cels.append(a)
                else:
                    cels.append(C("", 2 + k))
            if i == 0:
                cels.append(C(info["horario_balizamento"], 4, tam=5.6, rs=n, chave="baliz_hor:4"))
            L(f"baliz_{i}", "balizamento", cels)
    extras("depois_balizamento")

    # Aluno de Dia das companhias (intercaladas: 2ª, 4ª e 6ª CIA com cinza, como no original)
    if secoes.get("aluno_de_dia"):
        L("adia_hdr", "aluno_de_dia", [C(t, j, tam=5.6, fundo=VERMELHO) for j, t in
                                       enumerate(("COMPANHIAS", "PELOTÕES", "ALUNO DE DIA", "SOBREAVISO", "HORÁRIO"))])
        n = len(secoes["aluno_de_dia"])
        for i, l in enumerate(secoes["aluno_de_dia"]):
            cia, nome = l["companhia"], info["nome_funcao"](l["funcao"])
            rotulo = f"{nome} DA {str(cia).upper()}{info['sufixo_companhia']}" if cia else nome
            fundo = CINZA if i % 2 == 0 else None
            chave = f"adia_{cia.pk if cia else i}"
            tit, sob = aluno(l["titular"], f"{chave}:2"), aluno(l["sobreaviso"], f"{chave}:3")
            tit["c0"] = tit["c1"] = 2
            sob["c0"] = sob["c1"] = 3
            cels = [C(rotulo, 0, tam=6.6, fundo=fundo, uma_linha=True), C(cia.faixa_pelotoes if cia else "", 1, tam=6.6, fundo=fundo),
                    tit, sob]
            if i == 0:
                cels.append(C(info["horario_aluno_de_dia"], 4, tam=5.6, rs=n, chave="adia_hor:4"))
            L(chave, "aluno_de_dia", cels)
    extras("depois_aluno_de_dia")

    # missões
    if secoes.get("missao"):
        L("missao_hdr", "missao", [C("MISSÃO", 0, 1, tam=6.6, fundo=AZUL_CLARO), C("ALUNO ESCALADO", 2, fundo=AZUL_CLARO),
                                   C("ALUNO ESCALADO", 3, fundo=AZUL_CLARO), C("HORÁRIO", 4, fundo=AZUL_CLARO)])
        n = len(secoes["missao"])
        for i, g in enumerate(secoes["missao"]):
            chave = f"missao_{g['funcao'].pk}_{i}"
            cels = [C(info["nome_funcao"](g["funcao"]), 0, 1, tam=5.6, fundo=AZUL_CLARO)]
            for k in range(2):
                if len(g["pares"]) > k:
                    a = aluno(g["pares"][k]["titular"], f"{chave}:{2 + k}")
                    a["c0"] = a["c1"] = 2 + k
                    cels.append(a)
                else:
                    cels.append(C("", 2 + k))
            if i == 0:
                cels.append(C(info["horario_missao"], 4, tam=5.6, rs=n, chave="missao_hor:4"))
            L(chave, "missao", cels)
    extras("depois_missao")

    # manutenção
    manut = linhas_manutencao(secoes.get("manutencao") or [])
    if manut:
        L("manut_titulo", "manutencao", [C("MANUTENÇÃO DO CFAP", 0, 4, tam=7.6, fundo=VERMELHO)])
        L("manut_hdr", "manutencao", [C("LOCAL", 0, 2, tam=6.6, fundo=CINZA), C("PELOTÕES", 3, 4, tam=6.6, fundo=CINZA)])
        for i, (local, pels) in enumerate(manut):
            L(f"manut_{i}", "manutencao", [C(local, 0, 2, tam=6.6), C(pels, 3, 4, tam=6.6, tipo="dados")], pode_ocultar=True)
    extras("depois_manutencao")

    # atribuições e observações
    for b, (tipo, ls) in enumerate(blocos_de_texto(info["textos"])):
        if tipo == "obs":
            L(f"txt_{b}_0", "textos", [C(ls[0], 0, 4, tam=5.2, fundo=AMARELO)], pode_ocultar=True)
        else:
            L(f"txt_{b}_0", "textos", [C(ls[0], 0, 4, tam=5.6, fundo=CINZA)], pode_ocultar=True)
            for i, item in enumerate(ls[1:], start=1):
                L(f"txt_{b}_{i}", "textos", [C(item, 0, 4, tam=5.6, esquerda=True)], pode_ocultar=True)
    extras("depois_textos")
    if escala.observacao:
        L("obs", "fim", [C(f"OBS.: {escala.observacao}", 0, 4, tam=5.6, esquerda=True, tipo="observacao")])
    L("escalante", "fim", [C(f"ESCALANTE: {cfg.escalante or LINHA_EM_BRANCO}", 0, 4, tam=5.6, esquerda=True)])

    return aplicar_edicoes(linhas, aj)


ALINHAMENTOS = ("left", "center", "right", "justify")
ALINHAMENTOS_V = ("top", "middle", "bottom")


def aplicar_edicoes(linhas, aj):
    """Aplica as cores e textos mudados à mão e tira as linhas ocultadas."""
    # linha de texto (de ponta a ponta) dividida em colunas: o 1º pedaço guarda o texto e o formato de antes
    divisoes = aj.get("divisoes") or {}
    for l in linhas:
        w = divisoes.get(l["chave"])
        if len(l["celulas"]) != 1 or not largura_valida(w) or len(w) < 2:
            continue
        c = l["celulas"][0]
        if c["c0"] != 0 or c["c1"] != 4 or c["tipo"] != "fixo":
            continue
        novas, ini = [], 0
        for j, v in enumerate(w):
            if j == 0:
                c["c1"] = v - 1
                novas.append(c)
            else:
                novas.append(C("", ini, ini + v - 1, tam=c["tam"], fundo=c["fundo"], cor=c["cor"], esquerda=c["esquerda"],
                               chave=f"{l['chave']}:{ini}"))
            ini += v
        l["celulas"] = novas
    estilos = aj.get("estilos") or {}
    textos = aj.get("textos_celula") or {}
    textos_dia = aj.get("textos_dia") or {}
    ocultas = set(aj.get("ocultas") or [])
    out = []
    for l in linhas:
        l["oculta"] = l["chave"] in ocultas and l["pode_ocultar"]
        for c in l["celulas"]:
            e = estilos.get(c["chave"]) or {}
            # formatação do texto (como no Excel): alinhamento, negrito, itálico, tamanho
            c["alinhar"] = e.get("alinhar") if e.get("alinhar") in ALINHAMENTOS else ("left" if c["esquerda"] else "center")
            c["valign"] = e.get("valign") if e.get("valign") in ALINHAMENTOS_V else "middle"
            c["negrito"] = e.get("negrito") is not False
            c["italico"] = bool(e.get("italico"))
            try:
                # "pt": tamanho em pontos (como no PDF); "tam" é o formato antigo, que saía ×0,84
                if 3 <= float(e.get("pt", 0)) <= 14:
                    c["tam"] = float(e["pt"])
                elif 4 <= float(e.get("tam", 0)) <= 16:
                    c["tam"] = round(float(e["tam"]) * 0.84, 1)
            except (TypeError, ValueError):
                pass
            if "fundo" in e:
                c["fundo"] = e["fundo"] or None
            if e.get("cor"):
                c["cor"] = e["cor"]
            if c["tipo"] == "fixo" and c["chave"] in textos:
                c["texto"] = textos[c["chave"]]
            if c["tipo"] == "dados" and c["chave"] in textos_dia:   # só deste dia (ex.: pelotões da manutenção)
                c["texto"] = textos_dia[c["chave"]]
        out.append(l)
    return out


def linhas_visiveis(grade):
    return [l for l in grade if not l.get("oculta")]
