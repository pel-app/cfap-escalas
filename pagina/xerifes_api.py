"""Sistema dos Xerifes (teste) separado do site: o app fica no GitHub Pages (docs/xerifes/, outro endereço,
por isso é outro app no celular) e grava no banco próprio dos Xerifes (Supabase). A cada alteração lançada,
corrigida ou apagada, o próprio banco avisa este site:

    POST /api/xerifes-teste/receber/   Authorization: Bearer <chave>
    {"alteracoes": [{id, numero, tipo, inicio, fim, detalhe, registrado_por} | {id, cancelada: true}], "completo": bool}

A chave é criada sozinha e guardada aqui (ChaveXerifes); o texto (SQL) para colar no Supabase, já com o endereço
do site e a chave, aparece na tela /sistema-cfap-teste/. Só mexe nas alterações de teste (ids sis-teste-…).
Some (404) quando o sistema real do CFAP estiver ligado."""

import hmac
import json
import secrets

from django.conf import settings
from django.http import Http404, HttpResponse, JsonResponse
from django.views.decorators.csrf import csrf_exempt

from . import sistema_teste as st
from .models import ChaveXerifes

ORIGENS = [o.strip().rstrip("/") for o in
           (getattr(settings, "CFAP_XERIFES_ORIGENS", "") or "https://pel-app.github.io").split(",") if o.strip()]
APP_URL = getattr(settings, "CFAP_XERIFES_URL", "") or "https://pel-app.github.io/cfap-escalas/xerifes/"


def chave():
    c = ChaveXerifes.objects.order_by("pk").first()
    return (c or ChaveXerifes.objects.create(chave=secrets.token_urlsafe(32))).chave


def _cors(request, r):
    origem = (request.headers.get("Origin") or "").rstrip("/")
    if origem in ORIGENS:
        r["Access-Control-Allow-Origin"] = origem
        r["Access-Control-Allow-Headers"] = "Authorization, Content-Type"
        r["Access-Control-Allow-Methods"] = "GET, POST, OPTIONS"
        r["Access-Control-Max-Age"] = "3600"
        r["Vary"] = "Origin"
    return r


def _api(fn):
    @csrf_exempt
    def view(request):
        if getattr(settings, "CFAP_SISTEMA_LIGADO", False):
            raise Http404("o sistema real do CFAP já está ligado")
        if request.method == "OPTIONS":
            return _cors(request, HttpResponse(status=204))
        rec = request.headers.get("Authorization", "")
        rec = rec[7:].strip() if rec.lower().startswith("bearer ") else ""
        if not rec or not hmac.compare_digest(rec.encode(), chave().encode()):
            return _cors(request, JsonResponse({"erro": "Ligação inválida. Abra o app de novo pelo site do CFAP."}, status=401))
        try:
            r = fn(request)
        except (ValueError, TypeError, KeyError) as e:
            r = JsonResponse({"erro": f"dados inválidos: {e}"}, status=400)
        return _cors(request, r)
    return view


def _corpo(request):
    if request.method != "POST":
        raise ValueError("use POST")
    if len(request.body) > 2 * 1024 * 1024:
        raise ValueError("dados grandes demais")
    corpo = json.loads(request.body.decode("utf-8") or "{}")
    if not isinstance(corpo, dict):
        raise ValueError("esperado um objeto")
    return corpo


# ----- Banco dos Xerifes (Supabase): o próprio banco avisa este site a cada alteração -----

SQL_SUPABASE = """-- Banco do Sistema dos Xerifes (teste). Cole TUDO no Supabase › SQL Editor › Run (uma vez).
create extension if not exists pg_net;

create table if not exists public.alteracoes (
  id uuid primary key default gen_random_uuid(),
  numero int not null check (numero between 100 and 99999),
  tipo text not null,
  inicio date not null,
  fim date not null check (fim >= inicio),
  detalhe text not null default '',
  documento text not null default '',
  registrado_por text not null default '',
  criado_em timestamptz not null default now()
);
alter table public.alteracoes enable row level security;
drop policy if exists "xerifes" on public.alteracoes;
create policy "xerifes" on public.alteracoes for all to authenticated using (true) with check (true);

-- envia para o site do CFAP (página e /escala/)
create or replace function public.cfap_enviar(corpo jsonb) returns void language plpgsql security definer as $f$
begin
  perform net.http_post(url := '__SITE__/api/xerifes-teste/receber/', body := corpo,
    headers := jsonb_build_object('Content-Type', 'application/json', 'Authorization', 'Bearer __CHAVE__'));
end $f$;

create or replace function public.cfap_item(a public.alteracoes) returns jsonb language sql as $f$
  select jsonb_build_object('id', a.id, 'numero', a.numero, 'tipo', a.tipo, 'inicio', a.inicio, 'fim', a.fim,
    'detalhe', a.detalhe, 'registrado_por', trim(both ' ·' from a.registrado_por || ' · ' || a.documento))
$f$;

create or replace function public.cfap_ao_mudar() returns trigger language plpgsql security definer as $f$
begin
  if tg_op = 'DELETE' then
    perform public.cfap_enviar(jsonb_build_object('alteracoes', jsonb_build_array(jsonb_build_object('id', old.id, 'cancelada', true))));
  else
    perform public.cfap_enviar(jsonb_build_object('alteracoes', jsonb_build_array(public.cfap_item(new))));
  end if;
  return null;
end $f$;
drop trigger if exists cfap_ao_mudar on public.alteracoes;
create trigger cfap_ao_mudar after insert or update or delete on public.alteracoes
  for each row execute function public.cfap_ao_mudar();

-- "Reenviar tudo": manda a lista inteira (o site acerta o que faltou ou sobrou)
create or replace function public.reenviar_ao_cfap() returns int language plpgsql security definer as $f$
declare n int;
begin
  select count(*) into n from public.alteracoes;
  perform public.cfap_enviar(jsonb_build_object('completo', true, 'alteracoes',
    coalesce((select jsonb_agg(public.cfap_item(a)) from public.alteracoes a), '[]'::jsonb)));
  return n;
end $f$;
revoke all on function public.reenviar_ao_cfap() from public, anon;
grant execute on function public.reenviar_ao_cfap() to authenticated;
"""


def sql_supabase(request):
    site = request.build_absolute_uri("/").rstrip("/")
    return SQL_SUPABASE.replace("__SITE__", site).replace("__CHAVE__", chave())


@_api
def receber(request):
    """O banco dos Xerifes manda: {"alteracoes": [{id, numero, tipo, inicio, fim, detalhe, registrado_por} ou
    {id, cancelada: true}], "completo": bool}. Só mexe nas alterações de teste (ids sis-teste-…)."""
    from .sistema_cfap import _converter, aplicar
    corpo = _corpo(request)
    itens = []
    for x in corpo.get("alteracoes") or []:
        if not isinstance(x, dict) or not x.get("id"):
            continue
        x = {**x, "id": st.PREFIXO + str(x["id"])}
        if x.get("registrado_por") is not None:
            x["registrado_por"] = ("Xerifes · " + str(x["registrado_por"])).strip(" ·")
        itens.append(_converter(x))
    if corpo.get("completo"):
        vieram = {ident for ident, _ in itens}
        itens += [(i, None) for i in [r["id"] for r in st._registradas()]
                  if i.startswith("sis-" + st.PREFIXO) and i not in vieram]
    r = aplicar(itens) if itens else {"novas": 0, "atualizadas": 0, "apagadas": 0}
    return JsonResponse({"ok": True, **r})
