/* Ponte: faz a página verde (pagina-online/escala.html) guardar os dados NESTE sistema,
   no lugar do armazenamento do claude.ai. Imita só o que a página usa:
   db.doc("col/id").set / onSnapshot / acquire, db.collection("col").doc(id).set / delete,
   db.collection("col").onSnapshot, user.can("data.write") e artifact.publish (link público).
   As mudanças de outras pessoas chegam sozinhas (a ponte consulta o servidor a cada poucos segundos). */
(function(){
  const CFG = window.CFAP_PONTE || {};
  const API = CFG.api || "/pagina/api/";
  const cache = {};            // "col/id" -> dados
  let versao = 0, carregado = false, falhou = false;
  const ouvDoc = [], ouvCol = [];

  function csrf(){
    const m = document.cookie.match(/(?:^|;\s*)csrftoken=([^;]+)/);
    return m ? decodeURIComponent(m[1]) : (CFG.csrf || "");
  }
  async function chamar(caminho, corpo){
    const r = await fetch(API + caminho, {
      method: corpo === undefined ? "GET" : "POST",
      credentials: "same-origin",
      headers: corpo === undefined ? {} : {"Content-Type": "application/json", "X-CSRFToken": csrf()},
      body: corpo === undefined ? undefined : JSON.stringify(corpo),
    });
    if (r.status === 401 || r.status === 403){
      if (r.status === 401) location.href = CFG.entrar || "/entrar/";
      const e = new Error("sem permissão"); e.code = "not_granted"; throw e;
    }
    if (!r.ok) throw new Error("servidor respondeu " + r.status);
    return r.json();
  }
  const copia = v => v === undefined ? undefined : JSON.parse(JSON.stringify(v));
  const snapDoc = chave => ({exists: chave in cache, data: () => copia(cache[chave])});
  const snapCol = col => ({docs: Object.keys(cache).filter(k => k.startsWith(col + "/")).sort()
                              .map(k => ({id: k.slice(col.length + 1), data: () => copia(cache[k])}))});
  function avisar(chaves){
    ouvDoc.forEach(o => { if (!chaves || chaves.has(o.chave)) { try { o.fn(snapDoc(o.chave)); } catch(e){ console.error(e); } } });
    ouvCol.forEach(o => { if (!chaves || [...chaves].some(k => k.startsWith(o.col + "/"))) { try { o.fn(snapCol(o.col)); } catch(e){ console.error(e); } } });
  }
  function aplicar(docs){
    const mud = new Set();
    docs.forEach(d => { const k = d.col + "/" + d.id; if (d.apagado) delete cache[k]; else cache[k] = d.dados; mud.add(k); });
    return mud;
  }
  async function buscar(){
    try {
      const r = await chamar("dados/?desde=" + versao);
      const mud = aplicar(r.docs || []);
      versao = r.versao || versao;
      if (!carregado){ carregado = true; avisar(null); } else if (mud.size) avisar(mud);
      falhou = false;
    } catch(e){
      if (!carregado && !falhou){ falhou = true; ouvDoc.concat(ouvCol).forEach(o => o.erro && o.erro(e)); }
    }
  }
  let rodando = false;
  async function ciclo(){
    if (rodando) return; rodando = true;
    try { await buscar(); } finally { rodando = false; }
  }
  setInterval(() => { if (document.visibilityState !== "hidden") ciclo(); }, 4000);
  document.addEventListener("visibilitychange", () => { if (document.visibilityState === "visible") ciclo(); });

  async function gravar(col, id, dados){
    const k = col + "/" + id;
    if (dados === null) delete cache[k]; else cache[k] = copia(dados);
    avisar(new Set([k]));
    const r = await chamar("gravar/", {col, id, dados});
    if (r.versao && r.versao === versao + 1) versao = r.versao;   // a nossa própria mudança
  }
  function refDoc(col, id){
    const chave = col + "/" + id;
    return {
      set: dados => gravar(col, id, dados),
      delete: () => gravar(col, id, null),
      onSnapshot(fn, erro){ const o = {chave, fn, erro}; ouvDoc.push(o); if (carregado) fn(snapDoc(chave)); return () => ouvDoc.splice(ouvDoc.indexOf(o), 1); },
      acquire: opc => chamar("trava/", {chave, ttl_ms: (opc && opc.ttlMs) || 30000}),
    };
  }
  const db = {
    doc(caminho){ const i = caminho.indexOf("/"); return refDoc(caminho.slice(0, i), caminho.slice(i + 1)); },
    collection(col){
      return {
        doc: id => refDoc(col, id),
        onSnapshot(fn, erro){ const o = {col, fn, erro}; ouvCol.push(o); if (carregado) fn(snapCol(col)); return () => ouvCol.splice(ouvCol.indexOf(o), 1); },
      };
    },
  };
  const user = {can: async perm => perm === "data.write" ? !!CFG.podeEscrever : true};
  const artifact = {
    async publish(html){
      await chamar("publicar/", {html});
      setTimeout(() => location.reload(), 300);
    },
  };
  window.claude = {use: async nome => ({db, user, artifact})[nome] || null};
  /* Ajustes › CONFERIR: trocar o PDF que o link abre (null = voltar ao padrão) */
  window.cfapConferir = async arquivo => {
    const fd = new FormData(); if (arquivo) fd.append("arquivo", arquivo);
    const r = await fetch(API + "conferir/", {method: "POST", credentials: "same-origin", headers: {"X-CSRFToken": csrf()}, body: fd});
    const j = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error(j.erro || ("servidor respondeu " + r.status));
    return j;
  };
  ciclo();

  /* Primeira vez neste sistema: sem alunos aqui ainda → oferece trazer a cópia da página antiga. */
  if (CFG.podeEscrever){
    const timer = setInterval(() => {
      if (!carregado) return; clearInterval(timer);
      if ("cfap/alunos" in cache) return;
      const caixa = document.createElement("div");
      caixa.style.cssText = "position:fixed;left:12px;right:12px;bottom:calc(76px + env(safe-area-inset-bottom,0px));z-index:50;max-width:560px;margin:0 auto;background:#fffbe8;color:#3a2c00;border:2px solid #d0101b;border-radius:10px;padding:12px 14px;box-shadow:0 6px 20px rgba(0,0,0,.25);font:15px/1.4 system-ui,sans-serif";
      caixa.innerHTML = '<b>Ainda não há dados aqui.</b><br>Na página antiga (claude.ai), abra <b>Ajustes › Baixar cópia dos dados</b>. Depois toque abaixo e escolha o arquivo baixado (cfap-dados-….json).'
        + '<div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:10px"><label style="background:#0b1f7e;color:#fff;border-radius:6px;padding:8px 14px;font-weight:600;cursor:pointer">Escolher o arquivo<input type="file" accept=".json,application/json" hidden></label>'
        + '<button type="button" style="background:none;border:1px solid #0b1f7e;border-radius:6px;padding:8px 12px;cursor:pointer">Agora não</button></div><p style="margin:8px 0 0" data-msg></p>';
      document.body.appendChild(caixa);
      caixa.querySelector("button").onclick = () => caixa.remove();
      caixa.querySelector("input").onchange = async ev => {
        const msg = caixa.querySelector("[data-msg]"), f = ev.target.files[0]; if (!f) return;
        msg.textContent = "Trazendo os dados…";
        try {
          const dados = JSON.parse(await f.text());
          const r = await chamar("importar/", dados);
          msg.textContent = `Pronto: ${r.alunos} alunos e ${r.escalas} escalas. Abrindo…`;
          setTimeout(() => location.reload(), 900);
        } catch(e){ msg.textContent = "Não deu certo: " + (e.message || e) + ". Confira se é o arquivo cfap-dados-….json."; }
      };
    }, 300);
  }
})();
