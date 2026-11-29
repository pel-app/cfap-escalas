/* Comportamentos simples das telas. Sem bibliotecas externas. */
(function () {
  "use strict";

  // Botões com data-confirmar: o primeiro clique pede confirmação, o segundo executa.
  document.addEventListener("click", function (ev) {
    var b = ev.target.closest("[data-confirmar]");
    if (!b) return;
    if (!b.hasAttribute("data-armed")) {
      ev.preventDefault();
      var texto = b.textContent;
      b.setAttribute("data-armed", "");
      b.textContent = b.getAttribute("data-confirmar") || "Confirmar?";
      setTimeout(function () {
        if (b.isConnected) { b.removeAttribute("data-armed"); b.textContent = texto; }
      }, 4000);
    }
  });

  // Campos com data-auto enviam o formulário assim que mudam (seletor de data, vagas da escala).
  document.addEventListener("change", function (ev) {
    var el = ev.target;
    if (el.hasAttribute && el.hasAttribute("data-auto") && el.form) el.form.submit();
  });

  // "Compartilhar no grupo": envia o PDF pelo menu do celular (WhatsApp, Telegram...).
  document.addEventListener("click", function (ev) {
    var b = ev.target.closest("[data-compartilhar]");
    if (!b) return;
    var url = b.getAttribute("data-compartilhar"), nome = b.getAttribute("data-nome") || "escala.pdf";
    fetch(url, { credentials: "same-origin" }).then(function (r) { return r.blob(); }).then(function (blob) {
      var arquivo = new File([blob], nome, { type: "application/pdf" });
      if (navigator.canShare && navigator.canShare({ files: [arquivo] })) {
        return navigator.share({ files: [arquivo], title: nome });
      }
      var a = document.createElement("a");  // computador: baixa o arquivo
      a.href = URL.createObjectURL(blob); a.download = nome; document.body.appendChild(a); a.click(); a.remove();
    }).catch(function () {});
  });

  // Telas com data-atualizar="60" recarregam sozinhas, para acompanhar em tempo real.
  var seg = parseInt(document.body.getAttribute("data-atualizar") || "0", 10);
  if (seg > 0) {
    setInterval(function () {
      var ativo = document.activeElement;
      var editando = ativo && /INPUT|SELECT|TEXTAREA/.test(ativo.tagName);
      if (!editando && document.visibilityState === "visible") location.reload();
    }, seg * 1000);
  }
})();
