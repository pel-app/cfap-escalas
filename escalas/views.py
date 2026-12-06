import re
from datetime import timedelta

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from alunos.models import Aluno, Pelotao
from core.models import Configuracao, registrar
from core.permissoes import exige, exige_tela
from core.utils import DIAS_SEMANA, contexto_data, data_da_tela

from . import regras
from .documento import CORES, CORES_TEXTO, POSICOES
from .nomes import nome_base
from .models import EscalaDia, Funcao, Manutencao, ModeloEscala, SecaoGuardada, Servico

NOMES_DIA = ["SEGUNDA-FEIRA", "TERÇA-FEIRA", "QUARTA-FEIRA", "QUINTA-FEIRA", "SEXTA-FEIRA", "SÁBADO", "DOMINGO"]


def voltar(data):
    return redirect(f"{reverse('escala')}?data={data.isoformat()}")


def montar_secoes(data, planejador=None):
    """Organiza os serviços do dia por seção, como no documento oficial."""
    escala = EscalaDia.objects.filter(data=data).select_related("modelo").first()
    if not escala:
        return None, {}
    itens = {i.funcao_id: i for i in escala.modelo.itens.select_related("funcao")}
    servicos = Servico.objects.filter(data=data).select_related("aluno__pelotao", "funcao", "companhia")
    linhas = {}
    for s in servicos:
        s.impedimento = s.folga = None
        if planejador and s.aluno_id:
            s.impedimento = planejador.impedimento(s.aluno_id, data)
            if not s.impedimento and s.tipo == "titular":
                s.folga = planejador.conflito_folga(s.aluno_id, data)
        chave = (s.funcao_id, s.companhia_id, s.vaga)
        linha = linhas.setdefault(chave, {"funcao": s.funcao, "companhia": s.companhia, "vaga": s.vaga,
                                          "item": itens.get(s.funcao_id), "titular": None, "sobreaviso": None})
        linha[s.tipo] = s

    def ordem(c):
        l = linhas[c]
        return (l["funcao"].ordem, l["companhia"].ordem if l["companhia"] else 0, c[2])

    secoes = {k: [] for k, _ in Funcao.SECOES}
    for chave in sorted(linhas, key=ordem):
        secoes[linhas[chave]["funcao"].secao].append(linhas[chave])
    # balizadores e missões: dois alunos por linha (como no documento)
    for sec in ("balizamento", "missao"):
        por_funcao = {}
        for l in secoes[sec]:
            por_funcao.setdefault(l["funcao"].pk, []).append(l)
        agrupado = []
        for fl in por_funcao.values():
            for i in range(0, len(fl), 2):
                agrupado.append({"funcao": fl[0]["funcao"], "item": fl[0]["item"], "pares": fl[i:i + 2]})
        secoes[sec] = agrupado
    secoes["manutencao"] = list(Manutencao.objects.filter(data=data).select_related("local", "pelotao"))
    return escala, secoes


@login_required
@exige_tela("escala")
def tela(request):
    regras.garantir_escalas()
    data = data_da_tela(request)
    ctx = contexto_data(data)
    p = regras.Planejador(data, data + timedelta(days=6))
    escala, secoes = montar_secoes(data, p)

    dias = [data + timedelta(days=k) for k in range(7)]
    escalas = {e.data: e for e in EscalaDia.objects.filter(data__range=(dias[0], dias[-1])).select_related("modelo")}
    adias = {}
    for s in Servico.objects.filter(data__range=(dias[0], dias[-1]), funcao__secao="aluno_de_dia", tipo="titular").select_related("aluno", "companhia"):
        adias.setdefault(s.data, []).append(s)
    semana = [{
        "data": d, "iso": d.isoformat(), "dia_semana": DIAS_SEMANA[d.weekday()],
        "escala": escalas.get(d),
        "adias": sorted(adias.get(d, []), key=lambda s: s.companhia.ordem if s.companhia else 0),
        "bloqueios": len([c for c in regras.conflitos(d, p) if c["nivel"] == "bloqueio"]) if d in escalas else 0,
    } for d in dias]

    ctx.update({
        "escala": escala,
        "secoes": secoes,
        "conflitos": regras.conflitos(data, p) if escala else [],
        "modelos": ModeloEscala.objects.all(),
        "modelo_sugerido": regras.modelo_para(data),
        "alunos_lista": Aluno.objects.filter(ativo=True).only("numero", "nome_guerra"),
        "pelotoes": Pelotao.objects.filter(ativo=True),
        "semana": semana,
        "config": Configuracao.atual(),
        "ciclos": regras.andamento_ciclos(data),
        "pronto": request.GET.get("pronto") == "1",
        "nome_pdf": nome_arquivo(data, "pdf"),
        "aba": "escala",
    })
    return render(request, "escalas/tela.html", ctx)


@login_required
@exige_tela("escala")
def documento(request):
    """“Ver documento”: abre o PDF oficial no navegador (é o mesmo arquivo que vai para o grupo)."""
    return redirect(f"{reverse('escala_pdf')}?data={data_da_tela(request).isoformat()}")


def nome_arquivo(data, extensao):
    return f"{nome_base(data)}.{extensao}"


@login_required
@exige_tela("escala")
def documento_pdf(request):
    """O documento da escala em PDF, para enviar no grupo ou assinar no gov.br."""
    from django.http import HttpResponse

    from .pdf import escala_pdf

    data = data_da_tela(request)
    escala, secoes = montar_secoes(data)
    if not escala:
        messages.warning(request, f"Não há escala gerada para {data:%d/%m/%Y}.")
        return voltar(data)
    cfg = Configuracao.atual()
    link = request.build_absolute_uri(reverse("dispositivos")) if cfg.disp_link_pdf else None
    conteudo = escala_pdf(data, escala, secoes, cfg, NOMES_DIA[data.weekday()], link_dispositivo=link)
    resp = HttpResponse(conteudo, content_type="application/pdf")
    modo = "attachment" if request.GET.get("baixar") else "inline"
    resp["Content-Disposition"] = f'{modo}; filename="{nome_arquivo(data, "pdf")}"'
    return resp


@login_required
@require_POST
@exige("escala_gerar")
def gerar_documento(request):
    """Botão "Gerar escala": monta a escala (se ainda não existir) e leva ao documento em PDF."""
    data = data_da_tela(request)
    modelo = ModeloEscala.objects.filter(pk=request.POST.get("modelo") or 0).first()
    if not EscalaDia.objects.filter(data=data).exists() or request.POST.get("refazer"):
        try:
            regras.gerar_dia(data, request.user, modelo=modelo)
        except ValueError as e:
            messages.error(request, str(e))
            return voltar(data)
    bloqueios = [c for c in regras.conflitos(data) if c["nivel"] == "bloqueio"]
    if request.POST.get("voltar") == "documento":
        return redirect(f"{reverse('escala_editor')}?data={data.isoformat()}")
    if request.POST.get("baixar"):
        # “Gerar e baixar PDF”: sem conferência, já entrega o arquivo
        registrar(request.user, f"Escala de {data:%d/%m/%Y} gerada e baixada em PDF", "escala")
        if bloqueios:
            messages.warning(request, f"Atenção: {len(bloqueios)} aluno(s) indisponível(is) na escala de {data:%d/%m}.")
        return redirect(f"{reverse('escala_pdf')}?data={data.isoformat()}&baixar=1")
    if bloqueios:
        messages.warning(request, f"Escala de {data:%d/%m} gerada, mas há {len(bloqueios)} aluno(s) indisponível(is). Resolva antes de enviar.")
    else:
        messages.success(request, f"Escala de {data:%d/%m} pronta. Baixe o PDF ou compartilhe no grupo.")
    return redirect(f"{reverse('escala')}?data={data.isoformat()}&pronto=1")


@login_required
@exige_tela("escala")
def documento_xlsx(request):
    """Baixa a escala em Excel, no layout oficial."""
    from django.http import HttpResponse

    from .exportar import escala_xlsx

    data = data_da_tela(request)
    escala, secoes = montar_secoes(data)
    if not escala:
        messages.warning(request, f"Não há escala gerada para {data:%d/%m/%Y}.")
        return voltar(data)
    conteudo = escala_xlsx(data, escala, secoes, Configuracao.atual(), NOMES_DIA[data.weekday()])
    nome = nome_arquivo(data, "xlsx")
    resp = HttpResponse(conteudo, content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    resp["Content-Disposition"] = f'attachment; filename="{nome}"'
    registrar(request.user, f"Escala de {data:%d/%m/%Y} baixada em Excel", "escala")
    return resp


@login_required
@require_POST
@exige("escala_gerar")
def gerar(request):
    data = data_da_tela(request)
    modelo = ModeloEscala.objects.filter(pk=request.POST.get("modelo") or 0).first()
    try:
        regras.gerar_dia(data, request.user, modelo=modelo)
    except ValueError as e:
        messages.error(request, str(e))
        return voltar(data)
    messages.success(request, f"Escala de {data:%d/%m} gerada. Alunos com impedimento ficaram de fora. Confira e publique.")
    return voltar(data)


@login_required
@require_POST
@exige("escala_gerar")
def gerar_semana(request):
    data = data_da_tela(request)
    gerados = regras.gerar_periodo(data, 7, request.user)
    if gerados:
        messages.success(request, f"{len(gerados)} escala(s) gerada(s). Dias que já tinham escala não foram alterados.")
    else:
        messages.warning(request, "Os 7 dias já têm escala. Use “Refazer” para recriar um dia específico.")
    return voltar(data)


@login_required
@require_POST
@exige("escala_gerar")
def apagar(request):
    data = data_da_tela(request)
    regras.apagar_dia(data, request.user)
    messages.success(request, f"Escala de {data:%d/%m} apagada.")
    return voltar(data)


@login_required
@require_POST
@exige("escala_gerar")
def publicar(request):
    data = data_da_tela(request)
    if not EscalaDia.objects.filter(data=data).exists():
        return voltar(data)
    bloqueios = [c for c in regras.conflitos(data) if c["nivel"] == "bloqueio"]
    if bloqueios:
        messages.error(request, f"Resolva {len(bloqueios)} aluno(s) indisponível(is) antes de publicar.")
        return voltar(data)
    if regras.vagas_abertas(data):
        messages.error(request, "Há vagas em aberto. Preencha antes de publicar.")
        return voltar(data)
    regras.publicar(data, request.user)
    messages.success(request, f"Escala de {data:%d/%m} publicada. Abra o documento para imprimir ou salvar em PDF.")
    return voltar(data)


@login_required
@require_POST
@exige("escala_editar")
def cabecalho(request):
    data = data_da_tela(request)
    escala = get_object_or_404(EscalaDia, data=data)
    antes = (escala.oficial_dia, escala.adjunto, escala.observacao)
    escala.oficial_dia = request.POST.get("oficial_dia", "").strip().upper()[:80]
    escala.adjunto = request.POST.get("adjunto", "").strip().upper()[:80]
    escala.observacao = request.POST.get("observacao", "").strip()[:200]
    escala.save()
    if antes != (escala.oficial_dia, escala.adjunto, escala.observacao):
        registrar(request.user, f"Escala {data:%d/%m}: Oficial de Dia “{escala.oficial_dia}”, Adjunto “{escala.adjunto}”", "escala")
        messages.success(request, "Cabeçalho salvo.")
    return voltar(data)


@login_required
@require_POST
@exige("escala_editar")
def definir_vaga(request, servico_id):
    servico = get_object_or_404(Servico.objects.select_related("funcao", "companhia", "aluno"), pk=servico_id)
    texto = request.POST.get("aluno", "").strip()
    aluno = None
    if texto:
        aluno = regras.aluno_pelo_texto(texto)
        if aluno is None:
            messages.error(request, f"Nenhum aluno com o número informado (“{texto}”).")
            return voltar(servico.data)
    ok, msg = regras.definir_vaga(servico, aluno, request.user)
    if msg:
        (messages.warning if ok else messages.error)(request, msg)
    return voltar(servico.data)


@login_required
@require_POST
@exige("escala_editar")
def definir_manutencao(request, manutencao_id):
    m = get_object_or_404(Manutencao.objects.select_related("local", "pelotao"), pk=manutencao_id)
    novo = Pelotao.objects.filter(pk=request.POST.get("pelotao") or 0).first()
    anterior = m.pelotao
    m.pelotao = novo
    m.save()
    registrar(request.user, f"Manutenção {m.data:%d/%m} · {m.local}: {anterior or '—'} → {novo or '—'}", "escala")
    return voltar(m.data)


@login_required
@require_POST
@exige("escala_editar")
def substituir(request, servico_id):
    servico = get_object_or_404(Servico.objects.select_related("funcao", "aluno__pelotao", "companhia"), pk=servico_id)
    ok, msg = regras.substituir(servico, request.user)
    (messages.success if ok else messages.warning)(request, msg)
    if request.POST.get("voltar_para") == "painel":
        return redirect(f"{reverse('painel')}?data={request.POST.get('data', servico.data.isoformat())}")
    return voltar(servico.data)


@login_required
@require_POST
@exige("configurar")
def ajustar_automatico(request):
    data = data_da_tela(request)
    cfg = Configuracao.atual()
    cfg.gerar_automaticamente = request.POST.get("gerar_automaticamente") == "on"
    cfg.publicar_automaticamente = request.POST.get("publicar_automaticamente") == "on"
    try:
        cfg.dias_antecedencia = max(0, min(30, int(request.POST.get("dias_antecedencia", cfg.dias_antecedencia))))
    except ValueError:
        pass
    cfg.ultima_geracao_automatica = None
    cfg.save()
    registrar(request.user, f"Geração automática: {'ligada' if cfg.gerar_automaticamente else 'desligada'}, "
              f"{cfg.dias_antecedencia} dia(s) de antecedência, publicar automaticamente: {'sim' if cfg.publicar_automaticamente else 'não'}")
    gerados = regras.garantir_escalas()
    messages.success(request, "Geração automática atualizada." + (f" {len(gerados)} escala(s) gerada(s) agora." if gerados else ""))
    return voltar(data)


@login_required
@require_POST
@exige("configurar")
def ajustar_folga(request):
    data = data_da_tela(request)
    try:
        n = max(0, min(7, int(request.POST.get("folga_minima", ""))))
    except ValueError:
        messages.error(request, "Informe um número de dias entre 0 e 7.")
        return voltar(data)
    cfg = Configuracao.atual()
    cfg.folga_minima = n
    cfg.save()
    registrar(request.user, f"Folga mínima entre serviços ajustada para {n} dias")
    messages.success(request, f"Folga mínima ajustada para {n} dias.")
    return voltar(data)


@login_required
@exige_tela("escala")
def trocar(request, servico_id):
    """Painel “Trocar”: próximos da fila (ou busca), cada um com o motivo em verde/amarelo/vermelho."""
    servico = get_object_or_404(Servico.objects.select_related("funcao", "companhia", "aluno"), pk=servico_id)
    busca = request.GET.get("busca", "")
    return render(request, "escalas/trocar.html", {
        "servico": servico, "rotulo": regras.descrever(servico), "busca": busca,
        "candidatos": regras.candidatos(servico, busca),
        "data": servico.data, "data_iso": servico.data.isoformat(), "aba": "escala",
    })


def _texto_turma(linhas):
    return "\n".join(" | ".join(l) for l in linhas)


def _ler_turma(texto):
    out = []
    for linha in (texto or "").splitlines():
        partes = [x.strip() for x in linha.split("|")]
        if any(partes):
            out.append((partes + ["", "", ""])[:3])
    return out


def _ler_blocos(texto):
    """Blocos de texto separados por uma linha em branco."""
    blocos, atual = [], []
    for linha in (texto or "").replace("\r", "").split("\n"):
        if linha.strip():
            atual.append(linha.strip())
        elif atual:
            blocos.append("\n".join(atual))
            atual = []
    if atual:
        blocos.append("\n".join(atual))
    return blocos


@login_required
@exige_tela("escala")
def editar_documento(request):
    """Mudar à mão, só nesta escala, qualquer texto do documento antes de baixar."""
    from .documento import info_documento

    data = data_da_tela(request)
    escala, secoes = montar_secoes(data)
    if not escala:
        messages.warning(request, f"Não há escala gerada para {data:%d/%m/%Y}.")
        return voltar(data)
    cfg = Configuracao.atual()
    funcoes = list(Funcao.objects.filter(servicos__data=data).distinct().order_by("ordem"))

    if request.method == "POST":
        from core.permissoes import pode

        if not pode(request.user, "escala_editar"):
            messages.error(request, "Seu perfil não permite editar a escala.")
            return voltar(data)
        daqui_para_frente = request.POST.get("alcance", "frente") != "dia"
        controle = {"_definido_em": data.isoformat()} if daqui_para_frente else {"so_neste_dia": True}
        if request.POST.get("acao") == "padrao":
            escala.ajustes = controle
            escala.save(update_fields=["ajustes"])
            outras = regras.aplicar_daqui_para_frente(escala, request.user) if daqui_para_frente else []
            registrar(request.user, f"Escala {data:%d/%m}: documento voltou ao padrão do modelo"
                      + (" (daqui para frente)" if daqui_para_frente else " (só neste dia)"), "escala")
            messages.success(request, "O documento voltou ao padrão do modelo"
                             + (" daqui para frente." if daqui_para_frente else " só neste dia.")
                             + (f" Também nas escalas já geradas de {', '.join(f'{d:%d/%m}' for d in outras)}." if outras else ""))
            return redirect(f"{reverse('escala_editar_documento')}?data={data.isoformat()}")

        salvo = escala.ajustes
        escala.ajustes = {}
        padrao = info_documento(escala, secoes, cfg)
        novos = {}
        titulo = request.POST.get("titulo", "").strip()
        if titulo and titulo != padrao["titulo"]:
            novos["titulo"] = titulo
        turma = _ler_turma(request.POST.get("turma"))
        if turma != [list(x) for x in padrao["turma"]]:
            novos["turma"] = turma
        horarios = {}
        for chave in ("balizamento", "aluno_de_dia", "missao"):
            valor = request.POST.get(f"horario_{chave}", "").replace("\r", "").strip()
            if valor != padrao[f"horario_{chave}"]:
                horarios[chave] = valor
        if horarios:
            novos["horarios"] = horarios
        nomes = {}
        for f in funcoes:
            valor = request.POST.get(f"nome_{f.pk}", "").strip().upper()
            if valor and valor != f.nome_impresso:
                nomes[str(f.pk)] = valor
        if nomes:
            novos["nomes"] = nomes
        textos = _ler_blocos(request.POST.get("textos"))
        if textos != padrao["textos"]:
            novos["textos"] = textos
        for chave in ("estilos", "textos_celula", "ocultas", "textos_dia"):   # feitos no editor visual
            if (salvo or {}).get(chave):
                novos[chave] = salvo[chave]
        blocos, guardadas, destaque_copiado = _ler_secoes_extras(request, salvo)
        destaque = request.POST.get("destaque_turma", "").strip().upper() or destaque_copiado
        if destaque:
            novos["destaque_turma"] = destaque
        if blocos:
            novos["blocos"] = blocos
        novos.update(getattr(request, "copiados_extra", {}))
        mudou = regras.formato_sem_controle(salvo) != novos
        textos_dia = novos.pop("textos_dia", None)
        escala.ajustes = dict(novos, **controle)
        if textos_dia:
            escala.ajustes["textos_dia"] = textos_dia
        escala.save(update_fields=["ajustes"])
        outras = regras.aplicar_daqui_para_frente(escala, request.user) if daqui_para_frente else []

        # manutenção: mudar local/pelotão, apagar linha, incluir linha
        for m in secoes.get("manutencao") or []:
            if request.POST.get(f"man_apagar_{m.pk}"):
                m.delete()
                continue
            local = request.POST.get(f"man_local_{m.pk}", "").strip().upper()
            m.local_texto = "" if (m.local_id and local == m.local.nome.upper()) or not local else local
            m.pelotao = Pelotao.objects.filter(pk=request.POST.get(f"man_pel_{m.pk}") or 0).first()
            m.save()
        novo_local = request.POST.get("nova_local", "").strip().upper()
        if novo_local:
            ultima = Manutencao.objects.filter(data=data).order_by("-posicao").first()
            Manutencao.objects.create(
                data=data, local=None, local_texto=novo_local, posicao=(ultima.posicao + 1) if ultima else 1,
                pelotao=Pelotao.objects.filter(pk=request.POST.get("nova_pel") or 0).first(),
            )
        if mudou or novo_local:
            registrar(request.user, f"Escala {data:%d/%m}: documento ajustado à mão"
                      + (" (daqui para frente)" if daqui_para_frente else " (só neste dia)"), "escala")
        if outras:
            messages.info(request, "O mesmo formato foi aplicado nas escalas já geradas de "
                          + ", ".join(f"{d:%d/%m}" for d in outras) + " (os alunos continuam os do rodízio).")
        for nome in guardadas:
            registrar(request.user, f"Seção guardada para outros dias: {nome}", "escala")
        messages.success(request, "Documento salvo. Baixe o PDF para conferir."
                         + (f" Seção guardada: {', '.join(guardadas)}." if guardadas else ""))
        if request.POST.get("acao") == "baixar":
            return redirect(f"{reverse('escala_pdf')}?data={data.isoformat()}&baixar=1")
        return redirect(f"{reverse('escala_editar_documento')}?data={data.isoformat()}")

    info = info_documento(escala, secoes, cfg)
    ctx = contexto_data(data)
    ctx.update({
        "escala": escala, "info": info, "turma_texto": _texto_turma(info["turma"]),
        "textos_texto": "\n\n".join(info["textos"]),
        "funcoes": [(f, info["nome_funcao"](f)) for f in funcoes],
        "manutencao": [(m, m.nome_local.upper()) for m in secoes.get("manutencao") or []],
        "pelotoes": Pelotao.objects.filter(ativo=True),
        "tem_ajustes": bool(regras.formato_sem_controle(escala.ajustes)),
        "so_neste_dia": bool((escala.ajustes or {}).get("so_neste_dia")),
        "herdado_de": _data_iso((escala.ajustes or {}).get("_herdado_de")),
        "definido_em": _data_iso((escala.ajustes or {}).get("_definido_em")),
        "secoes": secoes, "nome_pdf": nome_arquivo(data, "pdf"), "aba": "escala",
        "blocos": (escala.ajustes or {}).get("blocos") or [],
        "posicoes": POSICOES, "cores": [(k, v[0], v[1]) for k, v in CORES.items()],
        "cores_texto": [(k, v[0]) for k, v in CORES_TEXTO.items()],
        "guardadas": SecaoGuardada.objects.all(),
    })
    return render(request, "escalas/editar_documento.html", ctx)


def _data_iso(texto):
    from datetime import date as _date
    try:
        return _date.fromisoformat(texto) if texto else None
    except ValueError:
        return None


CAMPOS_SECAO = ("posicao", "titulo", "cor_titulo", "cor_texto_titulo", "colunas", "cor_colunas", "linhas", "notas")


def _ler_secoes_extras(request, salvo):
    """Lê as seções extras do formulário: as que já existem (mudar/apagar/guardar),
    a nova, uma seção guardada escolhida e as copiadas de outro dia."""
    from datetime import date as _date

    from .documento import preparar_bloco

    post = request.POST
    blocos, guardadas, destaque_copiado = [], [], ""
    copiados_extra = {}
    request.copiados_extra = copiados_extra

    def ler(prefixo):
        import uuid

        b = {c: post.get(f"{prefixo}_{c}", "").replace("\r", "").strip() for c in CAMPOS_SECAO}
        b["id"] = post.get(f"{prefixo}_id", "").strip()[:20] or uuid.uuid4().hex[:8]
        return b

    def guardar(b):
        nome = (post.get(f"{b['_prefixo']}_nome_guardar") or b["titulo"] or "Seção sem título").strip()[:120]
        dados = {c: b[c] for c in CAMPOS_SECAO}
        SecaoGuardada.objects.update_or_create(nome=nome, defaults={"dados": dados})
        guardadas.append(nome)

    for i in range(int(post.get("bloco_total", 0) or 0)):
        if post.get(f"bloco_{i}_apagar"):
            continue
        b = ler(f"bloco_{i}")
        if preparar_bloco(b):
            blocos.append(b)
            if post.get(f"bloco_{i}_guardar"):
                guardar(dict(b, _prefixo=f"bloco_{i}"))
    novo = ler("novo")
    if preparar_bloco(novo):
        blocos.append(novo)
        if post.get("novo_guardar"):
            guardar(dict(novo, _prefixo="novo"))
    g = SecaoGuardada.objects.filter(pk=post.get("usar_guardada") or 0).first()
    if g:
        import uuid

        b = {c: str(g.dados.get(c, "")) for c in CAMPOS_SECAO}
        b["id"] = uuid.uuid4().hex[:8]
        if post.get("usar_guardada_posicao"):
            b["posicao"] = post["usar_guardada_posicao"]
        blocos.append(b)
    try:
        origem = _date.fromisoformat(post.get("copiar_de", ""))
    except ValueError:
        origem = None
    if origem:
        outra = EscalaDia.objects.filter(data=origem).first()
        if outra:
            blocos += [dict(b) for b in (outra.ajustes or {}).get("blocos") or []]
            for chave in ("estilos", "textos_celula", "ocultas"):
                if (outra.ajustes or {}).get(chave):
                    copiados_extra[chave] = outra.ajustes[chave]
            destaque_copiado = (outra.ajustes or {}).get("destaque_turma", "")
        else:
            messages.warning(request, f"Não há escala em {origem:%d/%m/%Y} para copiar.")
    return blocos, guardadas, destaque_copiado


# ============================================================================
# Editor visual: a escala na tela, editada como uma planilha
# ============================================================================

HEX = re.compile(r"^[0-9A-Fa-f]{6}$")


@login_required
@exige_tela("escala")
def editor_visual(request):
    """Mostra a escala como no papel. Clique numa célula para mudar texto e cor; insira seções,
    linhas e colunas; oculte linhas. Salvar vale daqui para frente (ou só neste dia)."""
    import json

    from core.permissoes import pode

    from .grade import SECAO_POSICAO, montar_grade

    regras.garantir_escalas()
    data = data_da_tela(request)
    escala, secoes = montar_secoes(data)
    if not escala:
        ctx = contexto_data(data)
        ctx.update({"escala": None, "aba": "documento", "modelos": ModeloEscala.objects.all(),
                    "modelo_sugerido": regras.modelo_para(data)})
        return render(request, "escalas/editor_visual.html", ctx)
    cfg = Configuracao.atual()

    if request.method == "POST":
        if not pode(request.user, "escala_editar"):
            return JsonResponse({"ok": False, "erro": "Seu perfil não permite editar a escala."}, status=403)
        try:
            d = json.loads(request.body.decode("utf-8"))
        except ValueError:
            return JsonResponse({"ok": False, "erro": "Dados inválidos."}, status=400)
        return JsonResponse(_salvar_editor(request, escala, d))

    grade = montar_grade(data, escala, secoes, cfg)
    larguras = [19.0, 15.6, 23.3, 23.2, 18.9]
    for l in grade:
        for c in l["celulas"]:
            c["colspan"] = c["c1"] - c["c0"] + 1
            c["estilo"] = (f"background:#{c['fundo'] or 'FFFFFF'};color:#{c['cor']};font-size:{c['tam'] * 1.44:.1f}px;"
                           f"text-align:{c['alinhar']};vertical-align:{c['valign']};font-weight:{700 if c['negrito'] else 400};"
                           f"font-style:{'italic' if c['italico'] else 'normal'}")
            c["formato"] = {k: c[k] for k in ("alinhar", "valign", "negrito", "italico", "tam")}
            c["dados"] = json.dumps({k: c.get(k) for k in ("chave", "tipo", "bloco", "parte", "r", "j", "vagas", "rs", "formato")})
    aj = escala.ajustes or {}
    estado = {
        "estilos": aj.get("estilos") or {}, "textos_celula": aj.get("textos_celula") or {},
        "textos_dia": aj.get("textos_dia") or {},
        "oficial_dia": escala.oficial_dia, "adjunto": escala.adjunto, "observacao": escala.observacao,
        "ocultas": aj.get("ocultas") or [], "blocos": aj.get("blocos") or [],
        "destaque_turma": aj.get("destaque_turma") or "",
    }
    ctx = contexto_data(data)
    ctx.update({
        "escala": escala, "grade": grade, "larguras": larguras, "cfg": cfg,
        "cabecalho": [l.strip() for l in cfg.cabecalho.splitlines() if l.strip()],
        "estado_json": _json_seguro(estado), "secao_posicao_json": _json_seguro(SECAO_POSICAO),
        "cores": [(k, v[0], v[1]) for k, v in CORES.items()],
        "cores_texto": [(k, v[0], v[1]) for k, v in CORES_TEXTO.items()],
        "posicoes": POSICOES,
        "guardadas_json": _json_seguro([{"nome": g.nome, "dados": g.dados} for g in SecaoGuardada.objects.all()]),
        "so_neste_dia": bool(aj.get("so_neste_dia")),
        "herdado_de": _data_iso(aj.get("_herdado_de")),
        "definido_em": _data_iso(aj.get("_definido_em")),
        "tem_ajustes": bool(regras.formato_sem_controle(aj)),
        "nome_pdf": nome_arquivo(data, "pdf"), "aba": "documento",
    })
    return render(request, "escalas/editor_visual.html", ctx)


def _json_seguro(obj):
    """JSON para ir dentro de <script> sem risco de fechar a tag."""
    import json
    return json.dumps(obj).replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")


def _texto(v, limite=400):
    return str(v or "").replace("\r", "")[:limite]


def _salvar_editor(request, escala, d):
    """Grava o que foi feito no editor visual, mantendo o resto do formato (título, turma, textos...)."""
    data = escala.data
    salvo = escala.ajustes or {}
    novos = regras.formato_sem_controle(salvo)

    estilos = {}
    for chave, e in (d.get("estilos") or {}).items():
        if not isinstance(e, dict):
            continue
        item = {}
        if "fundo" in e and (e["fundo"] == "" or HEX.match(str(e["fundo"]))):
            item["fundo"] = str(e["fundo"]).upper()
        if e.get("cor") and HEX.match(str(e["cor"])):
            item["cor"] = str(e["cor"]).upper()
        if e.get("alinhar") in ("left", "center", "right", "justify"):
            item["alinhar"] = e["alinhar"]
        if e.get("valign") in ("top", "middle", "bottom"):
            item["valign"] = e["valign"]
        if isinstance(e.get("negrito"), bool):
            item["negrito"] = e["negrito"]
        if isinstance(e.get("italico"), bool):
            item["italico"] = e["italico"]
        try:
            if 3 <= float(e.get("pt", 0)) <= 14:
                item["pt"] = round(float(e["pt"]), 1)
            elif 4 <= float(e.get("tam", 0)) <= 16:
                item["tam"] = round(float(e["tam"]), 1)
        except (TypeError, ValueError):
            pass
        if item:
            estilos[_texto(chave, 80)] = item
    textos = {_texto(k, 80): _texto(v) for k, v in (d.get("textos_celula") or {}).items()}
    ocultas = sorted({_texto(k, 80) for k in (d.get("ocultas") or [])})
    blocos = []
    for b in d.get("blocos") or []:
        if not isinstance(b, dict):
            continue
        bloco = {c: _texto(b.get(c), 3000) for c in CAMPOS_SECAO}
        bloco["id"] = _texto(b.get("id"), 20) or f"b{len(blocos)}"
        blocos.append(bloco)
    destaque = _texto(d.get("destaque_turma"), 120).strip().upper()
    # só deste dia: pelotões da manutenção escritos à mão, Oficial de Dia, Adjunto e observação
    textos_dia = {_texto(k, 80): _texto(v) for k, v in (d.get("textos_dia") or {}).items()}
    antes_dia = (escala.oficial_dia, escala.adjunto, escala.observacao)
    for campo, limite in (("oficial_dia", 80), ("adjunto", 80), ("observacao", 200)):
        if campo in d:
            valor = _texto(d.get(campo), limite).strip()
            setattr(escala, campo, valor if campo == "observacao" else valor.upper())
    if antes_dia != (escala.oficial_dia, escala.adjunto, escala.observacao):
        escala.save(update_fields=["oficial_dia", "adjunto", "observacao"])
        registrar(request.user, f"Escala {data:%d/%m}: Oficial de Dia “{escala.oficial_dia}”, Adjunto “{escala.adjunto}”", "escala")

    for chave, valor in (("estilos", estilos), ("textos_celula", textos), ("ocultas", ocultas),
                         ("blocos", blocos), ("destaque_turma", destaque)):
        if valor:
            novos[chave] = valor
        else:
            novos.pop(chave, None)

    daqui_para_frente = d.get("alcance", "frente") != "dia"
    controle = {"_definido_em": data.isoformat()} if daqui_para_frente else {"so_neste_dia": True}
    mudou = regras.formato_sem_controle(salvo) != novos
    escala.ajustes = dict(novos, **controle)
    if textos_dia:
        escala.ajustes["textos_dia"] = textos_dia
    escala.save(update_fields=["ajustes"])
    outras = regras.aplicar_daqui_para_frente(escala, request.user) if daqui_para_frente else []
    if mudou:
        registrar(request.user, f"Escala {data:%d/%m}: documento editado no editor visual"
                  + (" (daqui para frente)" if daqui_para_frente else " (só neste dia)"), "escala")
    if d.get("guardar_secao"):
        g = next((b for b in blocos if b["id"] == d["guardar_secao"]), None)
        if g:
            nome = (g["titulo"] or "Seção sem título")[:120]
            SecaoGuardada.objects.update_or_create(nome=nome, defaults={"dados": {c: g[c] for c in CAMPOS_SECAO}})
            registrar(request.user, f"Seção guardada para outros dias: {nome}", "escala")
    msg = "Salvo" + (" — vale daqui para frente" if daqui_para_frente else " — só neste dia") + "."
    if outras:
        msg += " Aplicado também nas escalas já geradas de " + ", ".join(f"{x:%d/%m}" for x in outras) + "."
    return {"ok": True, "mensagem": msg}


# ---- troca de aluno direto na célula do editor ----

@login_required
@exige_tela("escala")
def vaga_candidatos(request, servico_id):
    """Para o editor: próximos da fila (ou busca) com o motivo de cada um, em JSON."""
    servico = get_object_or_404(Servico.objects.select_related("funcao", "companhia", "aluno"), pk=servico_id)
    lista = regras.candidatos(servico, request.GET.get("busca", ""), limite=15)
    return JsonResponse({
        "vaga": regras.descrever(servico), "atual": str(servico.aluno) if servico.aluno else "",
        "candidatos": [{"numero": c["aluno"].numero, "nome": str(c["aluno"]), "nivel": c["nivel"], "texto": c["texto"]}
                       for c in lista],
    })


@login_required
@require_POST
@exige("escala_editar")
def vaga_definir_json(request, servico_id):
    """Para o editor: coloca o aluno escolhido na vaga (mesmas regras do “Trocar”)."""
    import json

    servico = get_object_or_404(Servico.objects.select_related("funcao", "companhia", "aluno"), pk=servico_id)
    try:
        numero = str(json.loads(request.body.decode("utf-8")).get("aluno", "")).strip()
    except ValueError:
        return JsonResponse({"ok": False, "mensagem": "Dados inválidos."}, status=400)
    aluno = None
    if numero:
        aluno = regras.aluno_pelo_texto(numero)
        if aluno is None:
            return JsonResponse({"ok": False, "mensagem": f"Nenhum aluno com o número {numero}."})
    ok, msg = regras.definir_vaga(servico, aluno, request.user)
    return JsonResponse({"ok": ok, "mensagem": msg or "Aluno trocado."})


def dispositivos(request):
    """O PDF dos 3 dispositivos de organização da tropa, aberto no próprio leitor de PDF do celular.
    Aberto a qualquer pessoa: o aluno chega pelo link da escala (…/dispositivos/#page=2 abre na página do dispositivo)."""
    from pathlib import Path

    from django.conf import settings
    from django.http import FileResponse, Http404

    cfg = Configuracao.atual()
    if cfg.disp_pdf:
        try:
            arquivo = cfg.disp_pdf.open("rb")
        except Exception:
            arquivo = None
    else:
        arquivo = None
    if arquivo is None:
        padrao = Path(settings.BASE_DIR) / "static" / "dispositivos" / "DISPOSITIVOS_CFP-2026.pdf"
        if not padrao.exists():
            raise Http404("PDF dos dispositivos não encontrado")
        arquivo = open(padrao, "rb")
    nome = Path(cfg.disp_pdf.name).name if cfg.disp_pdf and arquivo is not None and not str(getattr(arquivo, "name", "")).endswith("DISPOSITIVOS_CFP-2026.pdf") else "DISPOSITIVOS CFP-2026.pdf"
    resp = FileResponse(arquivo, content_type="application/pdf", filename=nome, as_attachment=False)
    resp["Cache-Control"] = "no-cache"  # trocou o documento? o aluno já vê o novo
    return resp
