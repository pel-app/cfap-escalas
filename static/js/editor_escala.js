/* Documento da escala editável, como uma planilha do Excel.
   - clique seleciona (Ctrl/Shift + clique: várias); começar a digitar substitui o texto;
     dois cliques, Enter ou F2 corrigem o texto; setas e Tab andam; Delete apaga; Ctrl+Z desfaz;
   - cores de fundo e da letra: as do Excel dos originais;
   - seções acrescentadas (ex.: instrução de tiro): + linha, + coluna, juntar, separar, apagar...;
   - linhas do documento podem ser tiradas e voltar;
   - alunos: dois cliques abrem a troca (com o motivo de cada um, pelas regras do rodízio);
   - Oficial de Dia, Adjunto, observação e pelotões da manutenção escritos aqui valem só neste dia;
   - salva sozinho. “Vale daqui para frente” (padrão) ou “só neste dia”. */
(function () {
  "use strict";
  const ED = window.ED || {};
  const ler = id => JSON.parse(document.getElementById(id).textContent);
  const S = ler("ed-estado");
  const SECAO_POS = ler("ed-secao-pos");
  const GUARDADAS = ler("ed-guardadas");
  const tab = document.getElementById("ed-tab");
  const aviso = document.getElementById("ed-aviso");
  let selecao = [];
  let alterado = false, timer = null, salvando = null;
  const historico = [];                       // para o Ctrl+Z (estados anteriores)

  const dadosDe = td => JSON.parse(td.dataset.c);
  const linhaDe = td => td.closest("tr");
  const bloco = id => S.blocos.find(b => String(b.id) === String(id));
  const novoId = () => Math.random().toString(36).slice(2, 10);
  const avisar = (t, erro) => { if (aviso) { aviso.textContent = t; aviso.style.color = erro ? "var(--crit)" : ""; } };
  const editavel = d => ["fixo", "extra", "oficial", "dados", "observacao"].includes(d.tipo);
  const guardarHistorico = () => { historico.push(JSON.stringify(S)); if (historico.length > 50) historico.shift(); };

  /* ---------- seções acrescentadas: texto <-> estrutura ---------- */
  const celulas = t => String(t || "").split("|").map(c => c.split("//").map(p => p.trim()).join("\n").trim());
  const juntarCel = c => String(c).split("\n").map(p => p.trim()).join(" // ");
  function estrutura(b) {
    const cols = celulas(b.colunas).filter(c => c).slice(0, 5);
    const n = Math.max(cols.length, 1);
    const linhas = String(b.linhas || "").split("\n").filter(l => l.trim())
      .map(l => { const c = celulas(l); while (c.length < n) c.push(""); return c.slice(0, n); });
    const notas = String(b.notas || "").split("\n").filter(l => l.trim()).map(l => l.trim().replace(/\/\//g, "\n"));
    return {cols, n, linhas, notas};
  }
  function gravar(b, e) {
    b.colunas = e.cols.map(juntarCel).join(" | ");
    b.linhas = e.linhas.map(l => l.map(juntarCel).join(" | ")).join("\n");
    b.notas = e.notas.map(juntarCel).join("\n");
  }

  /* ---------- salvar ---------- */
  async function salvar(extra) {
    clearTimeout(timer);
    const alcance = (document.querySelector("input[name=alcance]:checked") || {}).value || "frente";
    avisar("Salvando…");
    salvando = (async () => {
      try {
        const r = await fetch(ED.url, {method: "POST", headers: {"Content-Type": "application/json", "X-CSRFToken": ED.csrf},
          body: JSON.stringify(Object.assign({}, S, {alcance}, extra || {}))});
        const j = await r.json().catch(() => ({}));
        if (!r.ok || !j.ok) throw new Error(j.erro || ("erro " + r.status));
        alterado = false; avisar("✓ " + (j.mensagem || "Salvo."));
        return true;
      } catch (e) { avisar("Não foi possível salvar: " + e.message + ". Tente de novo.", true); return false; }
      finally { salvando = null; }
    })();
    return salvando;
  }
  function mudou() {                         // salva sozinho, um instante depois da última mudança
    alterado = true; avisar("Salvando em instantes…");
    clearTimeout(timer); timer = setTimeout(() => salvar(), 1200);
  }
  async function salvarERecarregar(msg, extra) {
    if (await salvar(extra)) { try { sessionStorage.setItem("ed-msg", msg); } catch (_) {} location.reload(); }
  }

  /* ---------- seleção e navegação ---------- */
  function selecionar(td, somar) {
    if (!td) return;
    if (!somar) { selecao.forEach(x => x.classList.remove("ed-on")); selecao = []; }
    if (selecao.includes(td) && somar) { td.classList.remove("ed-on"); selecao = selecao.filter(x => x !== td); }
    else if (!selecao.includes(td)) { td.classList.add("ed-on"); selecao.push(td); }
    td.focus();
    atualizarBarra();
  }
  function vizinha(td, dx, dy) {               // célula ao lado, pela posição na tela (funciona com mescladas)
    const r = td.getBoundingClientRect();
    const x = dx ? (dx > 0 ? r.right + 4 : r.left - 4) : r.left + Math.min(r.width / 2, 12);
    const y = dy ? (dy > 0 ? r.bottom + 4 : r.top - 4) : r.top + r.height / 2;
    const alvo = document.elementFromPoint(x, y);
    const v = alvo && alvo.closest && alvo.closest("#ed-tab td");
    return v && v !== td ? v : null;
  }
  function atualizarBarra() {
    const rot = document.getElementById("ed-sel");
    const sec = document.getElementById("ed-secao");
    const ativarSecao = on => { if (sec) { sec.classList.toggle("ed-inativo", !on); sec.querySelectorAll("button,select").forEach(x => x.disabled = !on); } };
    if (!rot) return;
    if (!selecao.length) { rot.textContent = "clique numa célula"; ativarSecao(false); return; }
    const d = dadosDe(selecao[0]);
    const tipo = {fixo: "texto (vale daqui para frente)", aluno: "aluno — dois cliques para trocar", oficial: "data / Oficial / Adjunto (só deste dia)",
      dados: "pelotões da manutenção (só deste dia)", observacao: "observação (só deste dia)", extra: "seção acrescentada"}[d.tipo] || "";
    rot.textContent = (selecao.length > 1 ? selecao.length + " células · " : "") + tipo;
    const f = d.formato || {};
    document.querySelectorAll(".ed-texto [data-ed]").forEach(b => {
      const a = b.dataset.ed;
      const on = a === "alinhar" ? f.alinhar === b.dataset.v : a === "valign" ? f.valign === b.dataset.v : a === "negrito" ? !!f.negrito : a === "italico" ? !!f.italico : null;
      if (on !== null) b.setAttribute("aria-pressed", on ? "true" : "false");
    });
    const tm = document.getElementById("ed-tam"); if (tm && f.tam) tm.textContent = String(Math.round(f.tam * 0.84 * 10) / 10).replace(".", ",");
    const ext = d.tipo === "extra" && bloco(d.bloco);
    ativarSecao(!!ext);
    if (ext) document.getElementById("ed-posicao").value = ext.posicao || "depois_balizamento";
  }

  /* ---------- editar texto ---------- */
  function aplicarTexto(td, texto) {
    const d = dadosDe(td);
    if (d.tipo === "fixo") {
      if (d.chave === "turma_hdr:0") S.destaque_turma = texto;   // destaque vermelho sobre amarelo
      else S.textos_celula[d.chave] = texto;
    } else if (d.tipo === "dados") {
      S.textos_dia[d.chave] = texto;
    } else if (d.tipo === "observacao") {
      S.observacao = texto.replace(/^OBS\.?:\s*/i, "");
    } else if (d.tipo === "oficial") {
      texto.split("\n").forEach(l => {
        const m = l.match(/^\s*(OFICIAL DE DIA|ADJUNTO AO OF\. DE DIA)\s*:\s*(.*)$/i);
        if (!m) return;
        const v = m[2].replace(/^_+$/, "").trim();
        if (/^OFICIAL/i.test(m[1])) S.oficial_dia = v; else S.adjunto = v;
      });
    } else if (d.tipo === "extra") {
      const b = bloco(d.bloco); if (!b) return;
      const e = estrutura(b);
      if (d.parte === "titulo") { b.titulo = texto; return; }
      if (d.parte === "coluna") e.cols[d.j] = texto || "—";
      else if (d.parte === "celula") e.linhas[d.r][d.j] = texto || "—";
      else if (d.parte === "nota") e.notas[d.r] = texto;
      gravar(b, e);
    }
  }
  function editarTexto(td, inicial) {
    const d = dadosDe(td);
    if (d.tipo === "aluno") return abrirTroca(d);
    if (!editavel(d)) return;
    const original = td.innerText;
    let tecla = null, cancelado = false;
    td.contentEditable = "true"; td.classList.add("ed-editando");
    if (inicial != null) td.textContent = inicial;             // começou a digitar: substitui, como no Excel
    td.focus();
    const r = document.createRange(); r.selectNodeContents(td);
    if (inicial != null) r.collapse(false);
    const sel = getSelection(); sel.removeAllRanges(); sel.addRange(r);
    const fim = () => {
      td.contentEditable = "false"; td.classList.remove("ed-editando");
      td.removeEventListener("blur", fim); td.removeEventListener("keydown", tecla);
      if (cancelado) { td.innerText = original; return; }
      const texto = td.innerText.replace(/\r/g, "").replace(/\n+$/, "").trim();
      if (texto === original.trim()) return;
      guardarHistorico();
      aplicarTexto(td, texto);
      mudou();
    };
    tecla = ev => {
      ev.stopPropagation();
      if (ev.key === "Escape") { cancelado = true; ev.preventDefault(); td.blur(); return; }
      if ((ev.key === "Enter" && !ev.shiftKey) || ev.key === "Tab") {
        ev.preventDefault(); td.blur();
        const prox = ev.key === "Tab" ? vizinha(td, ev.shiftKey ? -1 : 1, 0) : vizinha(td, 0, 1);
        if (prox) selecionar(prox);
      }
    };
    td.addEventListener("blur", fim);
    td.addEventListener("keydown", tecla);
  }

  /* ---------- trocar aluno direto na célula ---------- */
  const dlg = document.getElementById("ed-troca");
  let vagaAtual = null, buscaTimer = null;
  function abrirTroca(d) {
    if (!dlg || !d.vagas || !d.vagas.length) { avisar("Vaga em aberto: use a tela da escala para preencher.", true); return; }
    const caixa = document.getElementById("ed-troca-vagas");
    caixa.innerHTML = "";
    d.vagas.forEach((v, i) => {
      const b = document.createElement("button"); b.type = "button"; b.className = "btn sm" + (i ? " ghost" : "");
      b.textContent = v.rotulo || "Esta vaga";
      b.onclick = () => { caixa.querySelectorAll("button").forEach(x => x.classList.add("ghost")); b.classList.remove("ghost"); carregar(v.id); };
      caixa.appendChild(b);
    });
    caixa.hidden = d.vagas.length < 2;
    document.getElementById("ed-troca-busca").value = "";
    dlg.showModal();
    carregar(d.vagas[0].id);
  }
  async function carregar(id, busca) {
    vagaAtual = id;
    const lista = document.getElementById("ed-troca-lista");
    lista.innerHTML = "<li class='muted'>Carregando…</li>";
    try {
      const r = await fetch(ED.candidatos.replace("/0/", "/" + id + "/") + "?busca=" + encodeURIComponent(busca || ""));
      const j = await r.json();
      document.getElementById("ed-troca-tit").textContent = "Trocar: " + j.vaga;
      document.getElementById("ed-troca-atual").textContent = "Hoje: " + (j.atual || "vaga em aberto");
      lista.innerHTML = "";
      j.candidatos.forEach(c => {
        const li = document.createElement("li");
        const cls = c.nivel === "bloqueio" ? "crit" : c.nivel === "aviso" ? "warn" : "ok";
        li.innerHTML = `<span class="ed-nome"></span><span class="pill ${cls}"></span>`;
        li.querySelector(".ed-nome").textContent = c.nome;
        li.querySelector(".pill").textContent = c.texto;
        if (c.nivel !== "bloqueio") {
          const b = document.createElement("button"); b.type = "button"; b.className = "btn sm"; b.textContent = "Escolher";
          b.onclick = () => escolher(c.numero); li.appendChild(b);
        }
        lista.appendChild(li);
      });
      if (!j.candidatos.length) lista.innerHTML = "<li class='muted'>Nenhum aluno encontrado.</li>";
    } catch (e) { lista.innerHTML = "<li class='muted'>Não foi possível carregar. Tente de novo.</li>"; }
  }
  async function escolher(numero) {
    if (alterado) await salvar();
    const r = await fetch(ED.definir.replace("/0/", "/" + vagaAtual + "/"), {method: "POST",
      headers: {"Content-Type": "application/json", "X-CSRFToken": ED.csrf}, body: JSON.stringify({aluno: numero})});
    const j = await r.json().catch(() => ({ok: false, mensagem: "erro"}));
    if (!j.ok) { alert(j.mensagem); return; }
    try { sessionStorage.setItem("ed-msg", j.mensagem); } catch (_) {}
    location.reload();
  }
  const campoBusca = document.getElementById("ed-troca-busca");
  if (campoBusca) campoBusca.addEventListener("input", () => { clearTimeout(buscaTimer); buscaTimer = setTimeout(() => carregar(vagaAtual, campoBusca.value), 300); });

  /* ---------- formatação do texto (alinhamento, negrito, itálico, tamanho) ---------- */
  function formatar(acao, valor) {
    if (!selecao.length) { avisar("Selecione uma ou mais células primeiro.", true); return; }
    guardarHistorico();
    if (acao === "limpar") {
      selecao.forEach(td => { delete S.estilos[dadosDe(td).chave]; });
      salvarERecarregar("Formatação padrão de volta."); return;
    }
    const prim = dadosDe(selecao[0]).formato || {};
    selecao.forEach(td => {
      const d = dadosDe(td), f = d.formato = d.formato || {};
      const e = S.estilos[d.chave] = S.estilos[d.chave] || {};
      if (acao === "alinhar") { e.alinhar = f.alinhar = valor; td.style.textAlign = valor; }
      else if (acao === "valign") { e.valign = f.valign = valor; td.style.verticalAlign = valor; }
      else if (acao === "negrito") { e.negrito = f.negrito = !prim.negrito; td.style.fontWeight = f.negrito ? 700 : 400; }
      else if (acao === "italico") { e.italico = f.italico = !prim.italico; td.style.fontStyle = f.italico ? "italic" : "normal"; }
      else if (acao === "maior" || acao === "menor") {
        const t = Math.min(16, Math.max(4, Math.round(((e.tam || f.tam || 7.2) + (acao === "maior" ? 0.6 : -0.6)) * 10) / 10));
        e.tam = f.tam = t; td.style.fontSize = (t * 1.12).toFixed(1) + "px";
      }
      td.dataset.c = JSON.stringify(d);
    });
    atualizarBarra(); mudou();
  }

  /* ---------- cores ---------- */
  function pintar(campo, cor) {
    if (!selecao.length) { avisar("Selecione uma ou mais células primeiro.", true); return; }
    guardarHistorico();
    selecao.forEach(td => {
      const d = dadosDe(td);
      const e = S.estilos[d.chave] = S.estilos[d.chave] || {};
      if (campo === "fundo") { e.fundo = cor === "FFFFFF" ? "" : cor; td.style.background = "#" + cor; }
      else { e.cor = cor; td.style.color = "#" + cor; }
    });
    mudou();
  }

  /* ---------- estrutura ---------- */
  function posicaoDaLinha(td) {
    const sec = linhaDe(td).dataset.secao;
    if (sec.startsWith("extra:")) { const b = bloco(sec.slice(6)); return {pos: b ? b.posicao : "depois_balizamento", depoisDe: b}; }
    return {pos: SECAO_POS[sec] || "depois_balizamento", depoisDe: null};
  }
  function inserirBloco(novo, td) {
    const {pos, depoisDe} = td ? posicaoDaLinha(td) : {pos: "depois_balizamento", depoisDe: null};
    novo.posicao = novo.posicao || pos;
    if (depoisDe) S.blocos.splice(S.blocos.indexOf(depoisDe) + 1, 0, novo);
    else S.blocos.push(novo);
  }
  function estruturaSel(fn, msg) {
    const d = selecao[0] && dadosDe(selecao[0]);
    if (!d || d.tipo !== "extra") return avisar("Selecione uma célula de uma seção acrescentada.", true);
    const b = bloco(d.bloco); const e = estrutura(b);
    guardarHistorico();
    const erro = fn(e, d);
    if (erro) { historico.pop(); return avisar(erro, true); }
    gravar(b, e);
    salvarERecarregar(msg);
  }
  const acoes = {
    texto() { if (selecao[0]) editarTexto(selecao[0]); else avisar("Selecione uma célula.", true); },
    desfazer() {
      if (!historico.length) return avisar("Nada para desfazer.");
      const antes = JSON.parse(historico.pop());
      Object.keys(S).forEach(k => delete S[k]); Object.assign(S, antes);
      salvarERecarregar("Desfeito.");
    },
    "nova-secao"() {
      guardarHistorico();
      inserirBloco({id: novoId(), titulo: "NOVA SEÇÃO", cor_titulo: "azul", cor_texto_titulo: "preto",
        colunas: "COLUNA 1 | COLUNA 2 | COLUNA 3 | HORÁRIO", cor_colunas: "cinza", linhas: "— | — | — | —", notas: ""}, selecao[0]);
      salvarERecarregar("Seção nova inserida. Clique nas células e digite.");
    },
    ocultar() {
      const trs = [...new Set(selecao.map(linhaDe))];
      if (!trs.length) return avisar("Selecione uma célula da linha.", true);
      if (trs.some(tr => tr.dataset.ocultavel !== "1"))
        return avisar("Essa linha não pode ser tirada (é vaga do rodízio). Em seções acrescentadas use “− Linha”.", true);
      guardarHistorico();
      trs.forEach(tr => { if (!S.ocultas.includes(tr.dataset.linha)) S.ocultas.push(tr.dataset.linha); });
      salvarERecarregar("Linha tirada do documento.");
    },
    mostrar() {
      const trs = [...new Set(selecao.map(linhaDe))].filter(tr => tr.classList.contains("ed-oculta"));
      if (!trs.length) return avisar("Selecione uma linha riscada para voltar com ela.", true);
      guardarHistorico();
      S.ocultas = S.ocultas.filter(k => !trs.some(tr => tr.dataset.linha === k));
      salvarERecarregar("Linha de volta no documento.");
    },
    "mais-linha"() { estruturaSel((e, d) => {
      e.linhas.splice(d.parte === "celula" ? d.r + 1 : e.linhas.length, 0, Array(e.n).fill("—")); }, "Linha incluída."); },
    "menos-linha"() { estruturaSel((e, d) => {
      if (d.parte === "celula") e.linhas.splice(d.r, 1);
      else if (d.parte === "nota") e.notas.splice(d.r, 1);
      else return "Selecione uma célula da linha que quer tirar."; }, "Linha tirada da seção."); },
    "mais-coluna"() { estruturaSel(e => {
      if (e.n >= 5) return "A escala tem no máximo 5 colunas.";
      e.cols.push("NOVA"); e.linhas.forEach(l => l.push("—")); e.n++; }, "Coluna incluída."); },
    "menos-coluna"() { estruturaSel((e, d) => {
      if (e.n <= 1) return "A seção precisa de pelo menos 1 coluna.";
      const j = d.j == null ? e.n - 1 : d.j; e.cols.splice(j, 1); e.linhas.forEach(l => l.splice(j, 1)); e.n--; }, "Coluna tirada."); },
    juntar() { estruturaSel((e, d) => {
      if (d.parte !== "celula" || d.r === 0) return "Selecione uma célula de linha da seção (não a primeira).";
      e.linhas[d.r][d.j] = ""; }, "Célula juntada com a de cima."); },
    separar() { estruturaSel((e, d) => {
      if (d.parte !== "celula" || !(d.rs > 1)) return "Selecione uma célula juntada (que ocupa mais de uma linha).";
      for (let r = d.r + 1; r < d.r + d.rs; r++) e.linhas[r][d.j] = "—"; }, "Células separadas."); },
    "mais-nota"() { estruturaSel(e => { e.notas.push("NOVA LINHA"); }, "Linha livre incluída."); },
    guardar() {
      const d = selecao[0] && dadosDe(selecao[0]);
      if (!d || d.tipo !== "extra") return avisar("Selecione uma célula da seção.", true);
      salvarERecarregar("Seção guardada: aparece em “+ Seção guardada…” em qualquer dia.", {guardar_secao: d.bloco});
    },
    "apagar-secao"() {
      const d = selecao[0] && dadosDe(selecao[0]);
      if (!d || d.tipo !== "extra" || !confirm("Apagar esta seção da escala?")) return;
      guardarHistorico();
      S.blocos = S.blocos.filter(b => String(b.id) !== String(d.bloco));
      salvarERecarregar("Seção apagada.");
    },
  };

  /* ---------- eventos ---------- */
  tab.addEventListener("click", ev => {
    const td = ev.target.closest("td"); if (!td || td.isContentEditable) return;
    selecionar(td, ev.ctrlKey || ev.metaKey || ev.shiftKey);
  });
  tab.addEventListener("dblclick", ev => { const td = ev.target.closest("td"); if (td && ED.pode && !td.isContentEditable) { selecionar(td); editarTexto(td); } });
  document.addEventListener("keydown", ev => {
    const td = document.activeElement && document.activeElement.closest && document.activeElement.closest("#ed-tab td");
    if (!ED.pode) return;
    const ativo = document.activeElement || {};
    if ((ev.ctrlKey || ev.metaKey) && selecao.length && !ativo.isContentEditable && !/INPUT|TEXTAREA|SELECT/.test(ativo.tagName || "")
        && ["b", "i"].includes(ev.key.toLowerCase())) { ev.preventDefault(); formatar(ev.key.toLowerCase() === "b" ? "negrito" : "italico"); return; }
    if ((ev.ctrlKey || ev.metaKey) && ev.key.toLowerCase() === "z" && !(td && td.isContentEditable)
        && !(document.activeElement && /INPUT|TEXTAREA/.test(document.activeElement.tagName))) { ev.preventDefault(); acoes.desfazer(); return; }
    if (!td || td.isContentEditable) return;
    const mover = {ArrowRight: [1, 0], ArrowLeft: [-1, 0], ArrowDown: [0, 1], ArrowUp: [0, -1]}[ev.key];
    if (mover) { ev.preventDefault(); selecionar(vizinha(td, mover[0], mover[1]) || td); return; }
    if (ev.key === "Tab") { ev.preventDefault(); selecionar(vizinha(td, ev.shiftKey ? -1 : 1, 0) || td); return; }
    if (ev.key === "Enter" || ev.key === "F2") { ev.preventDefault(); editarTexto(td); return; }
    const d = dadosDe(td);
    if ((ev.key === "Delete" || ev.key === "Backspace") && editavel(d) && d.tipo !== "oficial") {
      ev.preventDefault(); guardarHistorico();
      const vazio = d.tipo === "extra" && d.parte !== "titulo" && d.parte !== "nota" ? "—" : "";
      aplicarTexto(td, vazio); td.textContent = vazio; mudou(); return;
    }
    if (ev.key.length === 1 && !ev.ctrlKey && !ev.metaKey && !ev.altKey) {
      if (d.tipo === "aluno") { ev.preventDefault(); abrirTroca(d); return; }
      if (editavel(d) && d.tipo !== "oficial") { ev.preventDefault(); editarTexto(td, ev.key); }
    }
  });
  document.querySelectorAll("[data-ed]").forEach(b => b.addEventListener("click", () => {
    const a = b.dataset.ed;
    if (a === "fundo" || a === "letra") return pintar(a, b.dataset.cor);
    if (["alinhar", "valign", "negrito", "italico", "maior", "menor", "limpar"].includes(a)) return formatar(a, b.dataset.v);
    if (acoes[a]) acoes[a]();
  }));
  const pos = document.getElementById("ed-posicao");
  if (pos) pos.addEventListener("change", () => {
    const d = selecao[0] && dadosDe(selecao[0]); const b = d && bloco(d.bloco);
    if (b) { guardarHistorico(); b.posicao = pos.value; salvarERecarregar("Seção movida."); }
  });
  document.querySelectorAll("input[name=alcance]").forEach(r => r.addEventListener("change", () => salvar()));
  const sg = document.getElementById("ed-guardada");
  if (sg) {
    GUARDADAS.forEach((g, i) => { const o = document.createElement("option"); o.value = i; o.textContent = g.nome; sg.appendChild(o); });
    if (!GUARDADAS.length) sg.hidden = true;
    sg.addEventListener("change", () => {
      const g = GUARDADAS[+sg.value]; if (!g) return;
      guardarHistorico();
      const novo = Object.assign({}, g.dados, {id: novoId()});
      if (selecao[0]) delete novo.posicao;
      inserirBloco(novo, selecao[0]);
      salvarERecarregar("Seção “" + g.nome + "” inserida.");
    });
  }
  // baixar o PDF sempre com o que acabou de ser mudado
  const baixar = document.getElementById("ed-baixar");
  if (baixar) baixar.addEventListener("click", async ev => {
    if (alterado || salvando) { ev.preventDefault(); if (alterado) await salvar(); else await salvando; location.href = baixar.href; }
  });
  window.addEventListener("beforeunload", ev => { if (alterado) { ev.preventDefault(); ev.returnValue = ""; } });

  // a folha A4 cabe na largura da tela (celular)
  const zoom = document.getElementById("ed-zoom"), folha = document.getElementById("ed-folha");
  // escala por transform (igual em Android, iPhone e computador; o "zoom" do iPhone aumenta letras sozinho)
  function ajustar() {
    if (!zoom || !folha) return;
    const k = Math.min(1, (zoom.clientWidth - 2) / 794);
    folha.style.transformOrigin = "top left";
    folha.style.transform = k < 1 ? `scale(${k})` : "";
    folha.style.marginLeft = k < 1 ? "0" : "";
    zoom.style.height = k < 1 ? Math.ceil(folha.offsetHeight * k + 8) + "px" : "";
  }
  window.addEventListener("resize", ajustar); ajustar();
  if (window.ResizeObserver && folha) new ResizeObserver(ajustar).observe(folha);

  atualizarBarra();
  try { const m = sessionStorage.getItem("ed-msg"); if (m) { avisar(m); sessionStorage.removeItem("ed-msg"); } } catch (_) {}
  if (!ED.pode) tab.querySelectorAll("td").forEach(td => td.removeAttribute("tabindex"));
})();
