/* Editor visual da escala: editar o documento como uma planilha do Excel.
   - clique seleciona a célula (Ctrl/Shift + clique seleciona várias); dois cliques edita o texto;
   - cores de fundo e da letra: as mesmas usadas no Excel dos originais;
   - seções acrescentadas (ex.: instrução de tiro): + linha, + coluna, juntar com a de cima, apagar...;
   - linhas do documento podem ser tiradas e voltar;
   - Salvar grava tudo (daqui para frente ou só neste dia). Mudanças de estrutura salvam na hora. */
(function () {
  "use strict";
  const ED = window.ED || {};
  const ler = id => JSON.parse(document.getElementById(id).textContent);
  const S = ler("ed-estado");                 // estilos, textos_celula, ocultas, blocos, destaque_turma
  const SECAO_POS = ler("ed-secao-pos");
  const GUARDADAS = ler("ed-guardadas");
  const tab = document.getElementById("ed-tab");
  const aviso = document.getElementById("ed-aviso");
  let selecao = [];          // <td> selecionados
  let alterado = false;

  const dadosDe = td => JSON.parse(td.dataset.c);
  const linhaDe = td => td.closest("tr");
  const bloco = id => S.blocos.find(b => String(b.id) === String(id));
  const novoId = () => Math.random().toString(36).slice(2, 10);
  const avisar = (t, erro) => { if (aviso) { aviso.textContent = t; aviso.style.color = erro ? "var(--crit)" : ""; } };
  const marcar = () => { alterado = true; avisar("Há mudanças não salvas."); };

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

  /* ---------- seleção ---------- */
  function selecionar(td, somar) {
    if (!somar) { selecao.forEach(x => x.classList.remove("ed-on")); selecao = []; }
    if (selecao.includes(td)) { td.classList.remove("ed-on"); selecao = selecao.filter(x => x !== td); }
    else { td.classList.add("ed-on"); selecao.push(td); }
    atualizarBarra();
  }
  function atualizarBarra() {
    const rot = document.getElementById("ed-sel");
    const sec = document.getElementById("ed-secao");
    if (!rot) return;
    const ativarSecao = on => { if (sec) { sec.classList.toggle("ed-inativo", !on); sec.querySelectorAll("button,select").forEach(x => x.disabled = !on); } };
    if (!selecao.length) { rot.textContent = "clique numa célula"; ativarSecao(false); return; }
    const d = dadosDe(selecao[0]);
    const tipo = {fixo: "texto do documento", aluno: "aluno (troca pelo rodízio/Trocar)", dados: "dados do dia", extra: "seção acrescentada"}[d.tipo] || "";
    rot.textContent = (selecao.length > 1 ? selecao.length + " células · " : "") + tipo;
    const ext = d.tipo === "extra" && bloco(d.bloco);
    ativarSecao(!!ext);   // a barra não muda de tamanho: a página não “pula” entre os cliques
    if (ext) document.getElementById("ed-posicao").value = ext.posicao || "depois_balizamento";
  }

  /* ---------- editar texto ---------- */
  function editarTexto(td) {
    const d = dadosDe(td);
    if (d.tipo === "aluno") {
      if (d.servico_id && confirm("Os alunos saem do rodízio. Abrir “Trocar” para escolher outro aluno nesta vaga?"))
        location.href = ED.trocar.replace("/0/", "/" + d.servico_id + "/");
      return;
    }
    if (d.tipo === "dados") { alert("Data, Oficial de Dia, Adjunto, Auxiliar e manutenção vêm da escala do dia. Mude na tela da escala."); return; }
    let tecla = null;
    td.contentEditable = "true"; td.classList.add("ed-editando");
    const fim = () => {
      td.contentEditable = "false"; td.classList.remove("ed-editando");
      td.removeEventListener("blur", fim); td.removeEventListener("keydown", tecla);
      const texto = td.innerText.replace(/\r/g, "").replace(/\n+$/, "").trim();
      if (d.tipo === "fixo") {
        if (d.chave === "turma_hdr:0") S.destaque_turma = texto;   // destaque vermelho sobre amarelo
        else S.textos_celula[d.chave] = texto;
      } else if (d.tipo === "extra") {
        const b = bloco(d.bloco); if (!b) return;
        const e = estrutura(b);
        if (d.parte === "titulo") b.titulo = texto;
        else if (d.parte === "coluna") e.cols[d.j] = texto || "—";
        else if (d.parte === "celula") e.linhas[d.r][d.j] = texto || "—";
        else if (d.parte === "nota") e.notas[d.r] = texto;
        if (d.parte !== "titulo") gravar(b, e);
      }
      marcar();
    };
    tecla = ev => {
      ev.stopPropagation();   // não deixa o Enter que termina a edição reabrir a célula
      if ((ev.key === "Enter" && !ev.shiftKey) || ev.key === "Escape") { ev.preventDefault(); td.removeEventListener("keydown", tecla); td.blur(); }
    };
    td.focus();
    const r = document.createRange(); r.selectNodeContents(td);
    const sel = getSelection(); sel.removeAllRanges(); sel.addRange(r);
    td.addEventListener("blur", fim);
    td.addEventListener("keydown", tecla);
  }

  /* ---------- cores ---------- */
  function pintar(campo, cor) {
    if (!selecao.length) { avisar("Selecione uma ou mais células primeiro.", true); return; }
    selecao.forEach(td => {
      const d = dadosDe(td);
      const e = S.estilos[d.chave] = S.estilos[d.chave] || {};
      if (campo === "fundo") { e.fundo = cor === "FFFFFF" ? "" : cor; td.style.background = "#" + cor; }
      else { e.cor = cor; td.style.color = "#" + cor; }
    });
    marcar();
  }

  /* ---------- salvar ---------- */
  async function salvar(extra) {
    const alcance = (document.querySelector("input[name=alcance]:checked") || {}).value || "frente";
    avisar("Salvando…");
    try {
      const r = await fetch(ED.url, {method: "POST", headers: {"Content-Type": "application/json", "X-CSRFToken": ED.csrf},
        body: JSON.stringify(Object.assign({}, S, {alcance}, extra || {}))});
      const j = await r.json().catch(() => ({}));
      if (!r.ok || !j.ok) throw new Error(j.erro || ("erro " + r.status));
      alterado = false; avisar(j.mensagem || "Salvo.");
      return true;
    } catch (e) { avisar("Não foi possível salvar: " + e.message, true); return false; }
  }
  async function salvarERecarregar(msg, extra) {
    if (await salvar(extra)) { try { sessionStorage.setItem("ed-msg", msg); } catch (_) {} location.reload(); }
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
  const acoes = {
    texto() { if (selecao[0]) editarTexto(selecao[0]); else avisar("Selecione uma célula.", true); },
    "nova-secao"() {
      inserirBloco({id: novoId(), titulo: "NOVA SEÇÃO", cor_titulo: "azul", cor_texto_titulo: "preto",
        colunas: "COLUNA 1 | COLUNA 2 | COLUNA 3 | HORÁRIO", cor_colunas: "cinza", linhas: "— | — | — | —", notas: ""}, selecao[0]);
      salvarERecarregar("Seção nova inserida. Dê dois cliques nas células para escrever.");
    },
    ocultar() {
      const trs = [...new Set(selecao.map(linhaDe))];
      if (!trs.length) return avisar("Selecione uma célula da linha.", true);
      const nao = trs.filter(tr => tr.dataset.ocultavel !== "1");
      if (nao.length) return avisar("Essa linha não pode ser tirada (faz parte de um grupo da escala). Em seções acrescentadas use “− Linha”.", true);
      trs.forEach(tr => { if (!S.ocultas.includes(tr.dataset.linha)) S.ocultas.push(tr.dataset.linha); });
      salvarERecarregar("Linha tirada do documento.");
    },
    mostrar() {
      const trs = [...new Set(selecao.map(linhaDe))].filter(tr => tr.classList.contains("ed-oculta"));
      if (!trs.length) return avisar("Selecione uma linha apagada (aparece riscada) para voltar com ela.", true);
      S.ocultas = S.ocultas.filter(k => !trs.some(tr => tr.dataset.linha === k));
      salvarERecarregar("Linha de volta no documento.");
    },
    "mais-linha"() { estruturaSel((e, d) => {
      const r = d.parte === "celula" ? d.r + 1 : e.linhas.length;
      e.linhas.splice(r, 0, Array(e.n).fill("—")); }, "Linha incluída."); },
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
      if (!d || d.tipo !== "extra") return;
      if (!confirm("Apagar esta seção da escala?")) return;
      S.blocos = S.blocos.filter(b => String(b.id) !== String(d.bloco));
      salvarERecarregar("Seção apagada.");
    },
    salvar() { salvar(); },
    async "salvar-baixar"() { if (await salvar()) location.href = ED.pdf; },
  };
  function estruturaSel(fn, msg) {
    const d = selecao[0] && dadosDe(selecao[0]);
    if (!d || d.tipo !== "extra") return avisar("Selecione uma célula de uma seção acrescentada.", true);
    const b = bloco(d.bloco); const e = estrutura(b);
    const erro = fn(e, d);
    if (erro) return avisar(erro, true);
    gravar(b, e);
    salvarERecarregar(msg);
  }

  /* ---------- eventos ---------- */
  tab.addEventListener("click", ev => {
    const td = ev.target.closest("td"); if (!td || td.isContentEditable) return;
    selecionar(td, ev.ctrlKey || ev.metaKey || ev.shiftKey);
  });
  tab.addEventListener("dblclick", ev => { const td = ev.target.closest("td"); if (td && ED.pode) { selecionar(td); editarTexto(td); } });
  tab.addEventListener("keydown", ev => {
    const td = ev.target.closest("td"); if (!td || td.isContentEditable) return;
    if (ev.key === "Enter" || ev.key === "F2") { ev.preventDefault(); selecionar(td); if (ED.pode) editarTexto(td); }
    if (ev.key === " ") { ev.preventDefault(); selecionar(td, ev.ctrlKey || ev.shiftKey); }
  });
  document.querySelectorAll("[data-ed]").forEach(b => b.addEventListener("click", () => {
    const a = b.dataset.ed;
    if (a === "fundo" || a === "letra") return pintar(a, b.dataset.cor);
    if (acoes[a]) acoes[a]();
  }));
  const pos = document.getElementById("ed-posicao");
  if (pos) pos.addEventListener("change", () => {
    const d = selecao[0] && dadosDe(selecao[0]); const b = d && bloco(d.bloco);
    if (b) { b.posicao = pos.value; salvarERecarregar("Seção movida."); }
  });
  const sg = document.getElementById("ed-guardada");
  if (sg) {
    GUARDADAS.forEach((g, i) => { const o = document.createElement("option"); o.value = i; o.textContent = g.nome; sg.appendChild(o); });
    if (!GUARDADAS.length) sg.hidden = true;
    sg.addEventListener("change", () => {
      const g = GUARDADAS[+sg.value]; if (!g) return;
      const novo = Object.assign({}, g.dados, {id: novoId()});
      if (selecao[0]) delete novo.posicao;
      inserirBloco(novo, selecao[0]);
      salvarERecarregar("Seção “" + g.nome + "” inserida.");
    });
  }
  window.addEventListener("beforeunload", ev => { if (alterado) { ev.preventDefault(); ev.returnValue = ""; } });
  atualizarBarra();
  try { const m = sessionStorage.getItem("ed-msg"); if (m) { avisar(m); sessionStorage.removeItem("ed-msg"); } } catch (_) {}
  if (!ED.pode) document.querySelectorAll("#ed-tab td").forEach(td => td.removeAttribute("tabindex"));
})();
