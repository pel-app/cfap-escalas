from datetime import timedelta

from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.shortcuts import redirect, render

from alunos.models import Aluno, Impedimento
from escalas import regras
from escalas.models import Servico
from materiais.models import Cautela
from monitores.models import Monitor, Presenca

from .models import Configuracao, RegistroAlteracao
from .permissoes import exige_tela
from .utils import contexto_data, data_da_tela, hoje


@login_required
@exige_tela("painel")
def painel(request):
    from escalas.models import EscalaDia
    from escalas.views import montar_secoes
    from monitores.models import monitores_de_servico

    regras.garantir_escalas()
    data = data_da_tela(request)
    ctx = contexto_data(data)
    cfg = Configuracao.atual()

    # monitores de serviço (grade do dia + expediente + permutas)
    monitores = monitores_de_servico(data)
    presencas = {p.monitor_id: p.situacao for p in Presenca.objects.filter(data=data)}
    for m in monitores:
        m.situacao = presencas.get(m.pk, "")
    contagem = {"presente": 0, "atraso": 0, "falta": 0, "dispensado": 0, "": 0}
    for m in monitores:
        contagem[m.situacao] += 1

    # escala de alunos
    planejador = regras.Planejador(data, data + timedelta(days=3))
    escala, secoes = montar_secoes(data, planejador)
    tem_escala = escala is not None
    total_vagas = Servico.objects.filter(data=data, tipo="titular").count()

    # alertas dos próximos dias
    alertas = []
    for k in range(4):
        dia = data + timedelta(days=k)
        esc = EscalaDia.objects.filter(data=dia).first()
        if not esc:
            alertas.append({"tipo": "sem_escala", "data": dia})
            continue
        if esc.situacao == "rascunho":
            alertas.append({"tipo": "rascunho", "data": dia})
        for c in regras.conflitos(dia, planejador):
            alertas.append({"tipo": "conflito", "data": dia, **c})
        abertas = regras.vagas_abertas(dia)
        if abertas:
            alertas.append({"tipo": "vagas", "data": dia, "quantidade": abertas})
    if data == hoje():
        sem_registro = [m for m in monitores if not m.situacao]
        if sem_registro:
            alertas.append({"tipo": "presenca", "monitores": sem_registro})
    limite = hoje() - timedelta(days=cfg.dias_alerta_cautela)
    for c in Cautela.objects.filter(devolucao__isnull=True, retirada__date__lte=limite).select_related("item__tipo", "aluno"):
        alertas.append({"tipo": "material", "cautela": c})

    from acessos.models import Delegacao

    for d in Delegacao.objects.ativas().select_related("usuario__acesso__aluno", "delegante__acesso__monitor"):
        alertas.append({"tipo": "delegacao", "delegacao": d})

    indisponiveis = Aluno.objects.filter(ativo=True, impedimentos__in=Impedimento.objects.em(data)).distinct()
    cautelas_abertas = Cautela.objects.filter(devolucao__isnull=True)

    ctx.update({
        "monitores": monitores,
        "situacoes": Presenca.SITUACOES,
        "contagem": contagem,
        "presentes": contagem["presente"] + contagem["atraso"],
        "sem_registro": contagem[""],
        "escala": escala,
        "secoes": secoes,
        "tem_escala": tem_escala,
        "total_vagas": total_vagas,
        "vagas_preenchidas": total_vagas - regras.vagas_abertas(data) if tem_escala else 0,
        "bloqueios_hoje": sum(1 for a in alertas if a.get("tipo") == "conflito" and a["data"] == data and a["nivel"] == "bloqueio"),
        "alertas": alertas,
        "indisponiveis": indisponiveis,
        "itens_em_cautela": cautelas_abertas.count(),
        "alunos_com_material": cautelas_abertas.values("aluno").distinct().count(),
        "registros": RegistroAlteracao.objects.select_related("usuario")[:10],
        "aba": "painel",
    })
    return render(request, "core/painel.html", ctx)


@login_required
@exige_tela("registro")
def registro(request):
    """Registro de alterações com filtros por período, tipo, usuário e texto."""
    from django.contrib.auth.models import User

    from .utils import ler_data

    qs = RegistroAlteracao.objects.select_related("usuario")
    de = ler_data(request.GET.get("de"), padrao=None) if request.GET.get("de") else None
    ate = ler_data(request.GET.get("ate"), padrao=None) if request.GET.get("ate") else None
    if de:
        qs = qs.filter(momento__date__gte=de)
    if ate:
        qs = qs.filter(momento__date__lte=ate)
    categoria = request.GET.get("categoria", "")
    if categoria:
        qs = qs.filter(categoria=categoria)
    usuario = request.GET.get("usuario", "")
    if usuario.isdigit():
        qs = qs.filter(usuario_id=int(usuario))
    busca = request.GET.get("q", "").strip()
    if busca:
        qs = qs.filter(texto__icontains=busca)

    filtros = request.GET.copy()
    filtros.pop("pagina", None)
    pagina = Paginator(qs, 50).get_page(request.GET.get("pagina"))
    return render(request, "core/registro.html", {
        "pagina": pagina,
        "total": qs.count(),
        "categorias": RegistroAlteracao.CATEGORIAS,
        "usuarios": User.objects.filter(registroalteracao__isnull=False).distinct().order_by("username"),
        "f": {"de": request.GET.get("de", ""), "ate": request.GET.get("ate", ""),
              "categoria": categoria, "usuario": usuario, "q": busca},
        "query_filtros": filtros.urlencode(),
        "aba": "registro",
    })


@login_required
@exige_tela("relatorio")
def relatorio(request):
    """Resumo de um período para o comando: monitores, alunos, impedimentos e material."""
    from monitores.models import frequencia

    from .utils import ler_data

    fim_padrao = hoje()
    inicio_padrao = fim_padrao.replace(day=1)
    inicio = ler_data(request.GET.get("de"), padrao=inicio_padrao) if request.GET.get("de") else inicio_padrao
    fim = ler_data(request.GET.get("ate"), padrao=fim_padrao) if request.GET.get("ate") else fim_padrao
    if fim < inicio:
        inicio, fim = fim, inicio
    if (fim - inicio).days > 366:
        inicio = fim - timedelta(days=366)

    # monitores (só até hoje: dias futuros ainda não têm presença)
    freq = frequencia(inicio, min(fim, hoje())) if inicio <= hoje() else []
    tot = {k: sum(l[k] for l in freq) for k in ["servicos", "presente", "atraso", "falta", "dispensado", "sem_registro"]}

    # alunos
    servicos = Servico.objects.filter(data__range=(inicio, fim), aluno__isnull=False)
    por_aluno = {}
    for s in servicos:
        d = por_aluno.setdefault(s.aluno_id, {"servicos": 0, "sobreavisos": 0})
        d["sobreavisos" if s.tipo == "sobreaviso" else "servicos"] += 1
    impedimentos = Impedimento.objects.filter(inicio__lte=fim, fim__gte=inicio).select_related("aluno")
    dias_imp = {}
    for i in impedimentos:
        dias = (min(i.fim, fim) - max(i.inicio, inicio)).days + 1
        dias_imp[i.aluno_id] = dias_imp.get(i.aluno_id, 0) + dias
    alunos = []
    for a in Aluno.objects.filter(ativo=True).select_related("pelotao"):
        d = por_aluno.get(a.pk, {"servicos": 0, "sobreavisos": 0})
        alunos.append({"aluno": a, **d, "dias_impedido": dias_imp.get(a.pk, 0)})
    qtd = [x["servicos"] for x in alunos] or [0]

    # escala e material
    registros = RegistroAlteracao.objects.filter(momento__date__range=(inicio, fim))
    substituicoes = registros.filter(categoria="escala", texto__contains="substituído por").select_related("usuario")
    cautelas_periodo = Cautela.objects.filter(retirada__date__range=(inicio, fim))
    cfg = Configuracao.atual()
    pendentes = Cautela.objects.filter(
        devolucao__isnull=True, retirada__date__lte=hoje() - timedelta(days=cfg.dias_alerta_cautela)
    ).select_related("item__tipo", "aluno")

    return render(request, "core/relatorio.html", {
        "inicio": inicio, "fim": fim,
        "monitores": freq, "tot": tot,
        "alunos": alunos, "max_servicos": max(qtd), "min_servicos": min(qtd),
        "impedimentos": impedimentos.order_by("inicio"),
        "substituicoes": substituicoes,
        "retiradas": cautelas_periodo.count(),
        "devolvidas": cautelas_periodo.filter(devolucao__isnull=False).count(),
        "pendentes": pendentes,
        "alteracoes": registros.count(),
        "aba": "relatorio",
    })


@login_required
def importar(request):
    """Importar alunos e monitores de planilhas Excel (.xlsx) ou .csv."""
    from django.http import HttpResponse

    from .importacao import importar_alunos, importar_monitores
    from .permissoes import pode

    if not pode(request.user, "cadastros"):
        from django.contrib import messages
        messages.error(request, "Só o administrador pode importar planilhas.")
        return redirect("painel")

    modelo = request.GET.get("modelo")
    if modelo in ("alunos", "monitores"):
        if modelo == "alunos":
            conteudo = "NUMERO;NOME;PELOTAO;NOME COMPLETO\n1018;YONE;10;\n602;MANON;;\n"
        else:
            conteudo = "POSTO;NOME;GRADE;MATRICULA\nSD PM;SILVA;A;\nCB PM;SOUZA;B;\n3º SGT PM;LIMA;E;\n"
        resp = HttpResponse("﻿" + conteudo, content_type="text/csv; charset=utf-8")
        resp["Content-Disposition"] = f'attachment; filename="modelo_{modelo}.csv"'
        return resp

    from django.contrib import messages

    from .importacao import extrair_alunos, extrair_texto, salvar_alunos

    resultado = None
    tipo = request.POST.get("tipo") if request.method == "POST" else None

    # --- cópia dos dados da página online: resumo e depois confirma ---
    if tipo == "pagina":
        import json
        import tempfile

        from . import dados_pagina
        arquivo = request.FILES.get("arquivo")
        try:
            dados = dados_pagina.validar(json.loads(arquivo.read().decode("utf-8-sig")) if arquivo else None)
        except (ValueError, UnicodeDecodeError) as e:
            messages.error(request, str(e) if isinstance(e, dados_pagina.ArquivoInvalido)
                           else "Não foi possível ler o arquivo. Envie o .json baixado em Ajustes da página.")
            return redirect("importar")
        # guarda o arquivo até a confirmação (pode ter brasões e muitas escalas: não cabe bem na sessão)
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as f:
            json.dump(dados, f)
        request.session["dados_pagina"] = f.name
        return render(request, "core/importar.html", {"aba": "importar", "resumo_pagina": dados_pagina.resumo(dados)})
    if tipo == "pagina_confirmar":
        import json
        import os

        from . import dados_pagina
        caminho = request.session.pop("dados_pagina", None)
        if not caminho or not os.path.exists(caminho):
            messages.error(request, "O envio expirou. Envie o arquivo de novo.")
            return redirect("importar")
        try:
            with open(caminho, encoding="utf-8") as f:
                r = dados_pagina.importar(json.load(f), request.user)
        finally:
            os.remove(caminho)
        messages.success(request, f"Dados da página trazidos: {r['alunos_novos']} alunos novos, {r['alunos_atualizados']} atualizados, "
                                  f"{r['impedimentos']} alterações, {r['escalas']} escalas"
                                  + (f" ({r['escalas_puladas']} dias já existiam e ficaram como estavam)" if r["escalas_puladas"] else "") + ".")
        if r["sem_aluno"]:
            messages.warning(request, f"{r['sem_aluno']} vaga(s) tinham aluno que não está na lista; ficaram em branco.")
        return redirect("escala")

    # --- documentos e texto colado: primeiro mostra a prévia ---
    if tipo in ("documento", "texto"):
        try:
            if tipo == "documento":
                arquivo = request.FILES.get("arquivo")
                if not arquivo:
                    raise ValueError("Escolha o documento.")
                texto, origem = extrair_texto(arquivo), f"documento “{arquivo.name}”"
            else:
                texto, origem = request.POST.get("texto", ""), "texto colado"
            previa = extrair_alunos(texto)
        except ValueError as e:
            messages.error(request, str(e))
            return redirect("importar")
        except Exception:
            messages.error(request, "Não foi possível ler o documento. Confira se o PDF tem texto (não é foto/escaneado) ou cole a lista.")
            return redirect("importar")
        if not previa:
            messages.warning(request, "Nenhum aluno encontrado. O documento precisa ter linhas como “AL SD PM 1018 YONE” ou “1018 YONE”.")
            return redirect("importar")
        request.session["previa_alunos"] = {"linhas": previa, "origem": origem, "turma": request.POST.get("turma", "").strip()}
        return render(request, "core/importar_previa.html", {
            "previa": previa, "origem": origem, "aba": "importar",
            "novos": sum(1 for p in previa if p["situacao"] == "novo"),
            "alterados": sum(1 for p in previa if p["situacao"] == "alterado"),
        })
    if tipo == "confirmar":
        dados = request.session.pop("previa_alunos", None)
        if not dados:
            messages.error(request, "A prévia expirou. Envie o documento de novo.")
            return redirect("importar")
        marcados = set(request.POST.getlist("sel"))
        linhas = []
        for l in dados["linhas"]:
            if str(l["numero"]) in marcados:
                nome = request.POST.get(f"nome_{l['numero']}", l["nome"]).strip() or l["nome"]
                linhas.append({"numero": l["numero"], "nome": nome})
        if not linhas:
            messages.warning(request, "Nenhum aluno marcado. Nada foi salvo.")
            return redirect("importar")
        c, a = salvar_alunos(linhas, request.user, dados.get("turma", ""), dados.get("origem", "documento"))
        messages.success(request, f"Alunos salvos: {c} incluído(s), {a} atualizado(s).")
        return redirect("alunos")

    if request.method == "POST":
        arquivo = request.FILES.get("arquivo")
        if not arquivo:
            messages.error(request, "Escolha o arquivo da planilha.")
        else:
            try:
                if tipo == "monitores":
                    c, a, erros = importar_monitores(arquivo, request.user)
                else:
                    c, a, erros = importar_alunos(arquivo, request.user, turma=request.POST.get("turma", "").strip())
                resultado = {"tipo": tipo, "criados": c, "atualizados": a, "erros": erros}
                messages.success(request, f"Planilha importada: {c} incluído(s), {a} atualizado(s).")
            except ValueError as e:
                messages.error(request, str(e))
            except Exception:
                messages.error(request, "Não foi possível ler a planilha. Confira se é um .xlsx ou .csv com cabeçalho na primeira linha.")
    return render(request, "core/importar.html", {"resultado": resultado, "aba": "importar"})


@login_required
def copias(request):
    """Cópias de segurança do banco: baixar a de agora ou uma dos últimos dias (só administrador)."""
    from django.contrib import messages
    from django.http import FileResponse, Http404, HttpResponse
    from django.utils import timezone

    from . import copias as cp
    from .permissoes import pode

    if not pode(request.user, "cadastros"):
        messages.error(request, "Só o administrador pode baixar a cópia de segurança.")
        return redirect("painel")
    baixar = request.GET.get("baixar")
    if baixar == "agora":
        nome = f"cfap-copia-{timezone.localtime():%Y-%m-%d-%Hh%M}.sqlite3"
        resp = HttpResponse(cp.copia_agora(), content_type="application/octet-stream")
        resp["Content-Disposition"] = f'attachment; filename="{nome}"'
        return resp
    if baixar:
        f = cp.caminho(baixar)
        if not f:
            raise Http404("cópia não encontrada")
        return FileResponse(open(f, "rb"), as_attachment=True, filename=f.name)
    try:
        cp.copia_do_dia()
    except Exception:
        pass
    return render(request, "core/copias.html", {"aba": "copias", "copias": cp.lista(), "dias": cp.DIAS_GUARDADOS})
