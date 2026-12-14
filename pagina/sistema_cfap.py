"""Ligação com o sistema do CFAP: as alterações dos alunos chegam de lá.

Os xerifes registram as alterações (DM, férias, licença, fora do CFAP, missão...) no sistema do CFAP.
Esse sistema avisa este aqui num endereço próprio, com uma chave secreta:

    POST /api/sistema-cfap/alteracoes/
    Authorization: Bearer <CFAP_CHAVE_SISTEMA>
    {"alteracoes": [{"id": "123", "numero": 1018, "tipo": "DM", "inicio": "2026-12-06", "fim": "2026-12-08",
                     "detalhe": "...", "registrado_por": "AL 1001", "cancelada": false}],
     "completo": false}

- Cada alteração tem o "id" que ela tem lá: mandar de novo o mesmo id atualiza (não duplica).
- "cancelada": true (ou "excluida") apaga a alteração aqui.
- "completo": true quer dizer que a lista é TUDO o que está valendo lá: as que vieram de lá e não estão
  na lista são apagadas aqui (bom para mandar a lista inteira de tempos em tempos).
- Sem "fim", vale "dias" (quantos dias) ou só o dia do início.
- GET no mesmo endereço (com a chave) só confere se a ligação está certa.

As alterações vindas de lá ficam marcadas com origem "sistema": na tela não dá para apagá-las aqui.
Ver o guia LIGAR-SISTEMA-CFAP.md."""

import hmac
import json
import re
from datetime import date, timedelta

from django.conf import settings
from django.db import transaction
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt

from .models import DocPagina
from .views import LIMITE_JSON, _gravar

# Alterações do SICFAP aceitas (TIPOS_IMP/tipoDoTexto em pagina-online/escala.html; regra combinada com o usuário em 14/12/2026).
# O que não estiver aqui (ex.: SV, Serviço) é IGNORADO.
TIPOS = [
    ("F", r"FALT"),
    ("LTSP", r"TRATAMENTO|LICEN|BAIXA|HOSPITAL|INTERNA"),
    ("F.CFAP", r"FORA DO CFAP|MISS[ÃA]O|REPRESENT|CURSO|EVENTO|CONCURSO|VIAGEM|F[ÉE]RIAS|LUTO|N[ÚU]PCIAS|NOJO|GALA"),
    ("AT", r"ATRAS"),
    ("DM", r"DISPENSA|ATESTADO|M[ÉE]DIC"),
    ("FF", r"FORA DE FORMA"),
    ("FX", r"FAXINA"),
    ("DI", r"DESTINO IGN"),
    ("DE", r"DESLIG"),
]
CODIGOS = [c for c, _ in TIPOS]

# só as que tiram o aluno da escala viram impedimento no sistema completo (as outras são só registro na página)
TIPO_COMPLETO = {"DM": "dispensa_medica", "LTSP": "licenca", "F.CFAP": "fora_cfap", "DE": "outro"}

_SEP = r"(?:^|[\s,;:(\-–])"
_FIM = r"(?=$|[\s,;:)\-–])"


def _cod(s):
    s = re.sub(r"\s", "", s.upper())
    return "F.CFAP" if s == "FCFAP" else s


def _tipo(texto):
    """Código da alteração ("DM", "F.CFAP"…) ou None quando não é alteração da regra (ignorar)."""
    t = str(texto or "").strip()
    cod = _cod(t)
    if cod in CODIGOS:
        return cod
    m = re.search(_SEP + r"(LTSP|DM|FF|F\.?\s?CFAP|FX)" + _FIM, t, re.I)
    if m:
        return _cod(m[1])
    if re.search(r"FORA DE FORMA", t, re.I):
        return "FF"
    for nome, rx in TIPOS:
        if re.search(rx, t, re.I):
            return nome
    m = re.search(_SEP + r"(AT|DI|DE|F)" + _FIM, t)
    if m:
        return _cod(m[1])
    return "F.CFAP" if re.search(r"\bFORA\b", t, re.I) else None


IGNORAR = "ignorar"


def _data(v):
    """Aceita 2026-12-06, 06/12/2026 ou 06/12/26."""
    s = str(v or "").strip()[:10]
    m = re.match(r"^(\d{4})-(\d{2})-(\d{2})$", s)
    if m:
        return date(int(m[1]), int(m[2]), int(m[3]))
    m = re.match(r"^(\d{1,2})/(\d{1,2})/(\d{2,4})$", s)
    if m:
        a = int(m[3])
        return date(a + 2000 if a < 100 else a, int(m[2]), int(m[1]))
    raise ValueError(f"data inválida: {v!r}")


def _pega(d, *nomes):
    for n in nomes:
        if d.get(n) not in (None, ""):
            return d[n]
    return None


def _converter(x):
    """Uma alteração de lá → (id, alteração no formato da página ou None para apagar)."""
    ext = _pega(x, "id", "codigo", "id_alteracao")
    if ext is None:
        raise ValueError("alteração sem id")
    ident = "sis-" + re.sub(r"[^A-Za-z0-9_.-]", "", str(ext))[:60]
    if _pega(x, "cancelada", "excluida", "apagada"):
        return ident, None
    num = re.sub(r"\D", "", str(_pega(x, "numero", "aluno", "n", "numero_aluno") or ""))
    if not num:
        raise ValueError(f"alteração {ext}: falta o número do aluno")
    ini = _data(_pega(x, "inicio", "ini", "data_inicio", "data"))
    fim_v = _pega(x, "fim", "termino", "data_fim")
    if fim_v is not None:
        fim = _data(fim_v)
    else:
        fim = ini + timedelta(days=max(1, int(_pega(x, "dias", "quantidade_dias") or 1)) - 1)
    if fim < ini:
        raise ValueError(f"alteração {ext}: término antes do início")
    tipo = _tipo(_pega(x, "tipo", "motivo"))
    if not tipo:
        return ident, IGNORAR   # fora da regra (ex.: SV): não entra
    imp = {"id": ident, "n": int(num), "tipo": tipo,
           "det": str(_pega(x, "detalhe", "obs", "observacao", "descricao") or "")[:200],
           "ini": ini.isoformat(), "fim": fim.isoformat(), "origem": "sistema"}
    por = _pega(x, "registrado_por", "xerife", "por")
    if por:
        imp["por"] = str(por)[:80]
    return ident, imp


def aplicar(itens, completo=False):
    """Grava as alterações [(id, alteração ou None para apagar)] em cfap/impedimentos (a página vê sozinha)."""
    with transaction.atomic():
        doc = DocPagina.objects.select_for_update().filter(col="cfap", ident="impedimentos").first()
        lista = list(((doc.dados or {}).get("lista") or []) if doc and doc.dados else [])
        pos = {i.get("id"): k for k, i in enumerate(lista)}
        novas = atualizadas = apagadas = 0
        for ident, imp in itens:
            if imp is None:
                if ident in pos:
                    lista[pos[ident]] = None
                    apagadas += 1
            elif ident in pos and lista[pos[ident]] is not None:
                lista[pos[ident]] = imp
                atualizadas += 1
            else:
                pos[ident] = len(lista)
                lista.append(imp)
                novas += 1
        if completo:
            vieram = {ident for ident, imp in itens if imp is not None}
            for k, i in enumerate(lista):
                if i and i.get("origem") == "sistema" and i.get("id") not in vieram:
                    lista[k] = None
                    apagadas += 1
        lista = [i for i in lista if i]
        _gravar("cfap", "impedimentos", {"lista": lista}, None)
        sem_aluno = _no_sistema_completo(itens, completo)
    out = {"novas": novas, "atualizadas": atualizadas, "apagadas": apagadas}
    if sem_aluno:
        out["sem_aluno"] = sem_aluno
    return out


MARCA = "sistema:"  # Impedimento.documento das alterações que vieram do sistema do CFAP


def _no_sistema_completo(itens, completo):
    """Repete as alterações no sistema completo (/escala/, tabela de impedimentos), ligadas pelo id.
    O aluno que falta lá, mas está na lista de alunos da página, é cadastrado sozinho (mesmo nome e pelotão).
    Devolve os números que não estão em nenhum dos dois (essas ficam só na página)."""
    from alunos.models import Aluno, Impedimento, Pelotao, pelotao_do_numero

    numeros = {i["n"] for _, i in itens if i}
    alunos = {a.numero: a for a in Aluno.objects.filter(numero__in=numeros)}
    faltam = numeros - set(alunos)
    if faltam:
        doc = DocPagina.objects.filter(col="cfap", ident="alunos").first()
        for x in ((doc.dados or {}).get("lista") or []) if doc and doc.dados else []:
            try:
                n, nome = int(x[0]), str(x[1]).strip().upper()
            except (TypeError, ValueError, IndexError):
                continue
            if n in faltam and nome:
                pel, _ = Pelotao.objects.get_or_create(numero=pelotao_do_numero(n))
                alunos[n] = Aluno.objects.create(numero=n, nome_guerra=nome, pelotao=pel,
                                                 ativo=bool(x[2]) if len(x) > 2 else True)
    sem_aluno = []
    for ident, imp in itens:
        doc = MARCA + ident
        if imp is None:
            Impedimento.objects.filter(documento=doc).delete()
            continue
        aluno = alunos.get(imp["n"])
        if imp["tipo"] not in TIPO_COMPLETO:   # não tira da escala: só fica registrada na página
            Impedimento.objects.filter(documento=doc).delete()
            continue
        if not aluno:
            Impedimento.objects.filter(documento=doc).delete()
            sem_aluno.append(imp["n"])
            continue
        det = imp.get("det") or ""
        if imp.get("por"):
            det = f"{det} · {imp['por']}" if det else imp["por"]
        Impedimento.objects.update_or_create(documento=doc, defaults={
            "aluno": aluno, "tipo": TIPO_COMPLETO[imp["tipo"]], "detalhe": det[:80],
            "inicio": date.fromisoformat(imp["ini"]),
            # desligado (DE) deixa de compor o efetivo: não volta mais à escala
            "fim": date(2099, 12, 31) if imp["tipo"] == "DE" else date.fromisoformat(imp["fim"])})
    if completo:
        vieram = {MARCA + ident for ident, imp in itens if imp is not None}
        Impedimento.objects.filter(documento__startswith=MARCA).exclude(documento__in=vieram).delete()
    return sorted(set(sem_aluno))


def _chave_ok(request):
    chave = getattr(settings, "CFAP_CHAVE_SISTEMA", "")
    if not chave:
        return False
    rec = request.headers.get("Authorization", "")
    rec = rec[7:].strip() if rec.lower().startswith("bearer ") else request.headers.get("X-Chave-CFAP", "")
    return bool(rec) and hmac.compare_digest(rec.encode(), chave.encode())


@csrf_exempt
def receber_alteracoes(request):
    if not getattr(settings, "CFAP_CHAVE_SISTEMA", ""):
        return JsonResponse({"erro": "ligação desativada: falta CFAP_CHAVE_SISTEMA no .env"}, status=503)
    if not _chave_ok(request):
        return JsonResponse({"erro": "chave inválida"}, status=401)
    if request.method == "GET":
        doc = DocPagina.objects.filter(col="cfap", ident="impedimentos").first()
        lista = (doc.dados or {}).get("lista", []) if doc and doc.dados else []
        return JsonResponse({"ok": True, "alteracoes_do_sistema": sum(1 for i in lista if i.get("origem") == "sistema")})
    if request.method != "POST":
        return JsonResponse({"erro": "use POST"}, status=405)
    if len(request.body) > LIMITE_JSON:
        return JsonResponse({"erro": "dados grandes demais"}, status=413)
    try:
        corpo = json.loads(request.body.decode("utf-8") or "null")
        if isinstance(corpo, list):
            corpo = {"alteracoes": corpo}
        elif isinstance(corpo, dict) and "alteracoes" not in corpo:
            corpo = {"alteracoes": [corpo]}
        todos = [_converter(x) for x in corpo["alteracoes"]]
        itens = [(i, imp) for i, imp in todos if imp != IGNORAR]
    except (ValueError, KeyError, TypeError, AttributeError) as e:
        return JsonResponse({"erro": f"dados inválidos: {e}"}, status=400)

    r = aplicar(itens, bool(corpo.get("completo")))
    return JsonResponse({"ok": True, **r})
