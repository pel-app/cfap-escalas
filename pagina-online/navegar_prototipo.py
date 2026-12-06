import sys
src, dst, proto = sys.argv[1], sys.argv[2], sys.argv[3] == "1"
s = open(src, encoding="utf8").read()
def sub(old, new, n=1):
    global s
    c = s.count(old)
    if c != n: raise SystemExit(f"esperava {n}, achei {c}: {old[:90]}")
    s = s.replace(old, new)

CSS = r"""
/* ---- navegação simples: 3 botões (A) ou menu ☰ (B) ---- */
body.nav-A .tabs,body.nav-B .tabs{display:none}
.nav3{position:sticky;top:env(safe-area-inset-top,0px);z-index:6;background:var(--surface);border-bottom:1px solid var(--line)}
.nav3 .wrap{display:flex;gap:4px}
.nav3 a{flex:none;display:flex;align-items:center;gap:7px;padding:11px 16px;text-decoration:none;color:var(--muted);font-weight:600;border-bottom:3px solid transparent;position:relative}
.nav3 a[aria-current="page"]{color:var(--fg);border-bottom-color:var(--accent)}
.nav3 .ico{font-size:1.1rem;line-height:1}
.conta{display:inline-flex;align-items:center;justify-content:center;min-width:19px;height:19px;padding:0 5px;border-radius:99px;background:var(--crit);color:#fff;font-size:.72rem;font-weight:700}
.conta:empty{display:none}
@media (max-width:799px){
  body.nav-A{padding-bottom:calc(64px + env(safe-area-inset-bottom,0px))}
  .nav3{position:fixed;top:auto;bottom:0;left:0;right:0;border-bottom:0;border-top:1px solid var(--line);padding-bottom:env(safe-area-inset-bottom,0px);box-shadow:0 -2px 10px rgba(0,0,0,.06)}
  .nav3 .wrap{padding:0;gap:0}
  .nav3 a{flex:1;flex-direction:column;gap:1px;padding:8px 4px 9px;font-size:.78rem;border-bottom:0;border-top:3px solid transparent}
  .nav3 a[aria-current="page"]{border-top-color:var(--accent)}
  .nav3 .ico{font-size:1.35rem}
  .nav3 .conta{position:absolute;top:4px;left:calc(50% + 6px)}
  .ed-barra{display:none}
}
.ham{display:inline-flex;align-items:center;justify-content:center;width:40px;height:40px;border-radius:8px;border:1px solid rgba(255,255,255,.25);background:rgba(255,255,255,.08);color:var(--hdr-fg);font-size:1.3rem;cursor:pointer;position:relative;flex:none}
.ham .conta{position:absolute;top:-5px;right:-6px}
.gaveta{border:0;padding:0;margin:0;max-width:none;max-height:none;width:min(330px,86vw);height:100%;background:var(--surface);color:var(--fg);box-shadow:4px 0 24px rgba(0,0,0,.25)}
.gaveta::backdrop{background:rgba(0,0,0,.35)}
.gaveta .gv{display:flex;flex-direction:column;padding:calc(14px + env(safe-area-inset-top,0px)) 12px 16px;gap:4px}
.gaveta .gv-top{display:flex;justify-content:space-between;align-items:center;padding:0 4px 8px;border-bottom:1px solid var(--line);margin-bottom:6px}
.gaveta .gv-top b{font-family:var(--font-d);font-size:1.4rem}
.lista-mais{display:flex;flex-direction:column;gap:0;background:var(--surface);border:1px solid var(--line);border-radius:10px;overflow:hidden}
.lista-mais a,.lista-mais button{all:unset;box-sizing:border-box;display:flex;gap:12px;align-items:center;padding:13px 14px;border-bottom:1px solid var(--line);cursor:pointer;color:var(--fg)}
.lista-mais>:last-child{border-bottom:0}
.lista-mais a:hover,.lista-mais button:hover,.lista-mais a:focus-visible,.lista-mais button:focus-visible{background:var(--surface2)}
.lista-mais .ic{width:34px;height:34px;border-radius:8px;background:var(--surface2);display:grid;place-items:center;font-size:1.05rem;flex:none}
.lista-mais b{display:block;font-weight:600}
.lista-mais small{display:block;color:var(--muted);font-size:.82rem}
.lista-mais .seta{margin-left:auto;color:var(--muted)}
.gaveta .lista-mais{border:0;border-radius:0}
.xerifes{border-style:dashed;border-color:var(--brass)}
.xerifes .ph b{font-family:var(--font-d);font-size:1.25rem}
.pill.ex{color:var(--brass);background:color-mix(in srgb,var(--brass) 10%,var(--surface))}
.drop-alt{display:flex;align-items:center;gap:10px;flex-wrap:wrap}
.proto{background:#5b3d00;color:#ffe7b0;font-size:.82rem;padding:6px 0}
.proto .wrap{display:flex;gap:8px 14px;align-items:center;flex-wrap:wrap}
.proto .seg{display:inline-flex;border:1px solid #ffe7b0;border-radius:7px;overflow:hidden}
.proto .seg button{all:unset;cursor:pointer;padding:3px 12px;font-weight:600}
.proto .seg button[aria-pressed="true"]{background:#ffe7b0;color:#5b3d00}
"""
sub("</style>\n<div id=\"raiz\"></div>", CSS + "</style>\n<div id=\"raiz\"></div>")

# rotas: "mais" e documento como tela inicial
sub('ui.view = ["escala","documento","alunos","alteracoes","ajustes"].includes(h) ? h : "escala";',
    'ui.view = ["escala","documento","alunos","alteracoes","ajustes","mais"].includes(h) ? h : (NAV ? "documento" : "escala");\n  navMarcar();')
sub('const v = {escala:vEscala, documento:vDocumento, alunos:vAlunos, alteracoes:vImp, ajustes:vAjustes}[ui.view];',
    'const v = {escala:vEscala, documento:vDocumento, alunos:vAlunos, alteracoes:vImp, ajustes:vAjustes, mais:vMais}[ui.view];')
sub('  main.innerHTML = html + v();\n', '  main.innerHTML = html + v();\n  navContar();\n')

NAVJS = r'''
/* ===================== navegação simples ===================== */
// A: três botões (Escala = documento do dia, Alterações, Mais) — embaixo no celular, no topo no computador.
// B: só a escala do dia, com o resto no menu ☰.
let NAV = __NAVPADRAO__;
try { const g = localStorage.getItem("cfap-nav"); if (__PROTO__ && (g==="A" || g==="B" || g==="")) NAV = g || null; } catch(_){}
function altHoje(){ const d = hoje(); return S.imp.filter(i=>i.ini<=d && d<=i.fim).length; }
function navMontar(){
  document.body.classList.remove("nav-A","nav-B");
  document.querySelectorAll(".nav3,#gaveta,#ham").forEach(x=>x.remove());
  if (NAV) document.body.classList.add("nav-"+NAV);
  if (NAV==="A"){
    const n = document.createElement("nav"); n.className = "nav3"; n.setAttribute("aria-label","Seções");
    n.innerHTML = `<div class="wrap"><a href="#documento" data-v="documento escala"><span class="ico" aria-hidden="true">▤</span>Escala</a>
      <a href="#alteracoes" data-v="alteracoes"><span class="ico" aria-hidden="true">✚</span>Alterações<span class="conta"></span></a>
      <a href="#mais" data-v="mais alunos ajustes"><span class="ico" aria-hidden="true">☰</span>Mais</a></div>`;
    document.querySelector(".tabs").after(n);
  }
  if (NAV==="B"){
    const b = document.createElement("button"); b.id = "ham"; b.className = "ham"; b.type = "button"; b.setAttribute("aria-label","Menu"); b.innerHTML = '☰<span class="conta"></span>';
    document.querySelector(".top .wrap").prepend(b);
    const g = document.createElement("dialog"); g.id = "gaveta"; g.className = "gaveta";
    g.innerHTML = `<div class="gv"><div class="gv-top"><b>CFAP</b><button class="btn ghost sm" type="button" data-gv="fechar" aria-label="Fechar">✕</button></div>
      <div class="lista-mais">${itensMenu(true)}</div></div>`;
    document.body.append(g);
    b.onclick = ()=>{ g.querySelector(".lista-mais").innerHTML = itensMenu(true); g.showModal(); };
    g.addEventListener("click", ev=>{ if (ev.target===g || ev.target.closest('[data-gv="fechar"], a')) g.close(); });
  }
  navMarcar(); navContar();
}
function navMarcar(){ document.querySelectorAll(".nav3 a").forEach(a=>a.setAttribute("aria-current", a.dataset.v.split(" ").includes(ui.view) ? "page" : "false")); }
function navContar(){ const n = altHoje(); document.querySelectorAll(".nav3 .conta, #ham .conta").forEach(c=>c.textContent = n ? String(n) : ""); }
function itensMenu(tudo){
  const n = altHoje();
  const it = (href, ic, t, sub) => `<a href="${href}"><span class="ic" aria-hidden="true">${ic}</span><span><b>${t}</b><small>${sub}</small></span><span class="seta" aria-hidden="true">›</span></a>`;
  return (tudo ? it("#documento","▤","Escala do dia","O documento oficial, pronto para conferir e baixar")
              + it("#alteracoes","✚","Alterações", n ? `${n} aluno(s) com alteração hoje` : "Faltas, DM, dispensas, fora do CFAP…") : "")
    + it("#escala","📋","Lista das escalas","Dias gerados, rascunhos e publicadas; trocar aluno")
    + it("#alunos","👥","Alunos", `${S.ativos.length} cadastrados · subir documento com a lista`)
    + it("#ajustes","⚙","Ajustes","Assinatura, escalante, dispositivo, brasões, cópia dos dados");
}
function vMais(){
  return `<div class="pagehead"><h1>Mais</h1></div><div class="lista-mais">${itensMenu(false)}</div>
    <p class="hint">O dia a dia fica em <b>Escala</b> e <b>Alterações</b>. Aqui fica o que se usa de vez em quando.</p>`;
}
function vXerifes(){
  return `<section class="panel xerifes"><div class="ph"><b>Sistema dos Xerifes</b><span class="pill warn">pronto para ligar</span></div>
    <p class="hint" style="margin:0">Quando a ligação for feita, as alterações lançadas pelos xerifes, monitores e oficiais (faltas, DM, dispensas…) aparecem aqui sozinhas. Até lá, use o documento de alterações ou lance à mão.</p>
    ${podeEscrever ? `<label class="drop-alt"><span class="btn">Enviar documento de alterações</span><input type="file" id="alt-arq" accept=".pdf,.doc,.docx,.odt,.xlsx,.xls,.ods,.csv,.txt" hidden>
      <span class="muted" style="font-size:.85rem">PDF, Word ou planilha. Entra marcado como <b>exemplo</b>.</span></label>` : ""}
    ${S.imp.some(i=>i.ex) && podeEscrever ? `<div><button class="btn ghost sm danger" data-act="apagar-exemplos" data-confirm>Apagar as alterações de exemplo (${S.imp.filter(i=>i.ex).length})</button></div>` : ""}</section>`;
}
// planilha de alterações: uma linha por alteração (número, tipo, início, fim, detalhe)
async function textoAlteracoes(file){
  const nome = file.name.toLowerCase();
  if (!/\.(xlsx|xls|ods|csv)$/.test(nome)) return textoDoArquivo(file);
  const wb = window.XLSX.read(await file.arrayBuffer(), {type:"array", cellDates:true});
  const linhas = window.XLSX.utils.sheet_to_json(wb.Sheets[wb.SheetNames[0]], {header:1, raw:true, defval:""});
  const cab = (linhas[0]||[]).map(c=>String(c).toUpperCase());
  const col = rx => cab.findIndex(c=>rx.test(c));
  const iN = col(/N[UÚ]M|^N[º°O]?$|MATR/), iT = col(/TIPO|MOTIVO|ALTERA/), iI = col(/IN[IÍ]C|^DE$|DATA/), iF = col(/FIM|T[EÉ]RM|AT[EÉ]/), iD = col(/DETAL|OBS/);
  const dt = v => v instanceof Date ? `${pad(v.getDate())}/${pad(v.getMonth()+1)}/${v.getFullYear()}` : String(v||"").trim();
  if (iN<0 || iT<0) return linhas.map(l=>l.join("  ")).join("\n");
  return linhas.slice(1).filter(l=>String(l[iN]).trim()).map(l=>{
    const ini = iI>=0 ? dt(l[iI]) : "", fim = iF>=0 ? dt(l[iF]) : "";
    return `${l[iN]} ${l[iT]} ${ini}${fim && fim!==ini ? " a "+fim : ""} ${iD>=0 ? l[iD] : ""}`.trim(); }).join("\n");
}
document.addEventListener("change", async ev=>{
  if (ev.target.id!=="alt-arq" || !ev.target.files[0]) return;
  const f = ev.target.files[0];
  try {
    const l = parseAlteracoes(await textoAlteracoes(f), ui.data);
    if (l.length){ l.forEach(x=>x.exemplo = true); ui.altPrevia = l; ui.altOrigem = f.name; }
    else flash(`Nenhuma alteração encontrada em “${f.name}”. Cada linha precisa começar pelo número do aluno.`, "warn");
  } catch(_){ flash(`Não foi possível ler “${f.name}”.`, "crit"); }
  render();
});
'''
NAVJS = NAVJS.replace("__NAVPADRAO__", '"A"').replace("__PROTO__", "true" if proto else "false")
sub('/* ===================== telas ===================== */', NAVJS + '\n/* ===================== telas ===================== */')

# Alterações: quadro do Sistema dos Xerifes no topo, marcação "exemplo"
sub('  if (podeEscrever) h += `<div class="cols2">\n    <section class="panel"><h2>Lançar uma alteração</h2>',
    '  h += vXerifes();\n  if (podeEscrever) h += `<div class="cols2">\n    <section class="panel"><h2>Lançar uma alteração</h2>')
sub('return h + `<section class="panel destaque"><h2>Conferir alterações</h2>',
    'return h + `<section class="panel destaque"><h2>Conferir alterações${p.some(x=>x.exemplo) ? ` <span class="pill ex">exemplo · ${esc(ui.altOrigem||"documento")}</span>` : ""}</h2>')
sub('S.imp.push({id: Date.now().toString(36)+Math.random().toString(36).slice(2,6), n:x.n, tipo:x.tipo, det:x.det||"", ini:x.ini, fim:x.fim, em:new Date().toISOString()});',
    'S.imp.push(Object.assign({id: Date.now().toString(36)+Math.random().toString(36).slice(2,6), n:x.n, tipo:x.tipo, det:x.det||"", ini:x.ini, fim:x.fim, em:new Date().toISOString()}, x.exemplo ? {ex:1} : {}));')
sub('<td><span class="pill crit">${esc(i.tipo)}</span> ${esc(i.det||"")}</td>',
    '<td><span class="pill crit">${esc(i.tipo)}</span>${i.ex?\' <span class="pill ex">exemplo</span>\':""} ${esc(i.det||"")}</td>')
sub('${futuras.map(i=>`<tr><td>${esc(nomeAl(i.n))}</td><td>${esc(i.tipo)}</td>',
    '${futuras.map(i=>`<tr><td>${esc(nomeAl(i.n))}</td><td>${esc(i.tipo)}${i.ex?\' <span class="pill ex">exemplo</span>\':""}</td>')
sub('    else if (act==="rm-imp"){',
    '    else if (act==="apagar-exemplos"){ const k = S.imp.filter(i=>i.ex).length; S.imp = S.imp.filter(i=>!i.ex); await salvarImp(); flash(`${k} alteração(ões) de exemplo apagada(s). As outras continuam.`); }\n    else if (act==="rm-imp"){')
sub('    else if (act==="alt-salvar"){', '    else if (act==="alt-cancelar"){ ui.altOrigem = null; ui.altPrevia = null; }\n    else if (act==="alt-salvar"){')

# monta a navegação assim que a página começa
sub('window.addEventListener("hashchange", setView);', 'window.addEventListener("hashchange", setView);\nnavMontar();')

if proto:
    PB = r'''
// ---- só na cópia de teste: faixa para trocar entre A, B e o jeito atual ----
(function(){ const f = document.createElement("div"); f.className = "proto";
  const marca = ()=>f.querySelectorAll("button").forEach(b=>b.setAttribute("aria-pressed", String((b.dataset.n||null)===(NAV||null))));
  f.innerHTML = `<div class="wrap"><span><b>Cópia de teste</b> · os dados são uma cópia; nada aqui muda a página real.</span>
    <span class="seg" role="group" aria-label="Jeito de navegar"><button data-n="A">A · 3 botões</button><button data-n="B">B · menu ☰</button><button data-n="">Atual</button></span></div>`;
  f.addEventListener("click", ev=>{ const b = ev.target.closest("button[data-n]"); if (!b) return; NAV = b.dataset.n || null;
    try { localStorage.setItem("cfap-nav", b.dataset.n); } catch(_){}
    navMontar(); marca(); if (!NAV && ui.view==="mais") location.hash = "escala"; else setView(); });
  document.getElementById("raiz").prepend(f); marca(); })();
'''
    sub('navMontar();\n', 'navMontar();\n' + PB, 1)
    sub('<title>Escalas CFAP</title>', '<title>Escalas CFAP (teste)</title>')
    sub('<title>Escalas CFAP<\\/title>', '<title>Escalas CFAP (teste)<\\/title>')
open(dst, "w", encoding="utf8").write(s)
print("ok", dst)
s = open(dst, encoding="utf8").read()
def sub2(old, new):
    global s
    if s.count(old) != 1: raise SystemExit("tela escala: " + old[:60])
    s = s.replace(old, new)
sub2('<h1>Documento · ${DIAS_C[w]}, ${fmtLongo(d)}</h1>', '<h1>${NAV ? "Escala" : "Documento"} · ${DIAS_C[w]}, ${fmtLongo(d)}</h1>')
sub2('<button class="btn grande" data-act="pdf" id="ed-baixar">Baixar PDF</button><a class="btn ghost" href="#escala">Tela da escala</a>',
     '<button class="btn grande" data-act="pdf" id="ed-baixar">Baixar PDF</button>${NAV ? "" : \'<a class="btn ghost" href="#escala">Tela da escala</a>\'}')
sub2('<p class="hint ed-dica">Clique numa célula:', '<p class="hint ed-dica">${NAV ? "Toque numa célula para mudar. <b>Salva sozinho.</b></p><p hidden>" : ""}Clique numa célula:')
open(dst, "w", encoding="utf8").write(s); print("tela escala ok")
# versão pública (link sem login): só a escala, sem barra de navegação
s = open(dst, encoding="utf8").read()
old = "    document.querySelectorAll('.tabs a').forEach(a=>{ if (a.dataset.view!==\"escala\") a.hidden = true; });"
if s.count(old) != 1: raise SystemExit("publico")
s = s.replace(old, "    NAV = null; navMontar();\n" + old)
open(dst, "w", encoding="utf8").write(s); print("publico ok")
# tela Escala: "Marcar como publicada" junto do Baixar PDF
s = open(dst, encoding="utf8").read()
old = """${e.situacao==="publicada" ? '<span class="pill ok">Publicada</span>' : '<span class="pill warn">Rascunho</span>'}"""
if s.count(old) != 1: raise SystemExit("publicada: %d" % s.count(old))
s = s.replace(old, """${e.situacao==="publicada" ? '<span class="pill ok">Publicada</span>' : NAV && podeEscrever ? '<span class="pill warn">Rascunho</span><button class="btn ghost" data-act="publicar">Marcar como publicada</button>' : '<span class="pill warn">Rascunho</span>'}""")
open(dst, "w", encoding="utf8").write(s); print("publicada ok")
# o menu da célula não fica atrás da barra de navegação (embaixo no celular, no topo no computador)
s = open(dst, encoding="utf8").read()
old = '  const ab = document.querySelector(".tabs"); if (ab){ const r = ab.getBoundingClientRect(); if (r.bottom > top && r.top <= top + 2) top = r.bottom; }\n'
if s.count(old) != 1: raise SystemExit("area")
s = s.replace(old, old + '  const nv = document.querySelector(".nav3"); if (nv){ const r = nv.getBoundingClientRect(); if (r.height){ if (r.top <= top + 2 && r.bottom > top) top = r.bottom; else if (r.top < bot && r.bottom >= bot - 2) bot = r.top; } }\n')
open(dst, "w", encoding="utf8").write(s); print("area ok")
