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
