/* Sistema de design da Fabricaxé · aparência (pele marinho, 10/11/2026).
   Um tema só (marinho). O que a pessoa escolhe é o modo: claro (padrão) ou escuro.
   A escolha fica no aparelho de quem escolheu (localStorage).
   Uso: <html data-tema="marinho" data-modo="claro"> + <script src="design/tema.js"></script> no <head>
        e qualquer botão com data-escolhe-modo="claro|escuro".
   A chave antiga ("fabricax-tema", com Sala de controle e Engenharia) é ignorada de propósito:
   quem tinha o tema antigo gravado no aparelho passa a ver a pele nova sem fazer nada. */
(function () {
  var h = document.documentElement, CHAVE = "fabricax-aparencia";
  function ler() { try { return JSON.parse(localStorage.getItem(CHAVE)) || {}; } catch (e) { return {}; } }
  function gravar(v) { try { localStorage.setItem(CHAVE, JSON.stringify(v)); } catch (e) {} }
  function aplicar(v) {
    h.setAttribute("data-tema", "marinho");
    h.setAttribute("data-modo", v.modo === "escuro" ? "escuro" : "claro");
    document.querySelectorAll("[data-escolhe-modo]").forEach(function (b) { b.setAttribute("aria-pressed", String(b.dataset.escolheModo === h.dataset.modo)); });
  }
  var atual = ler();
  /* ?modo=escuro ou ?modo=claro na barra de endereço mostra o modo sem gravar (para demonstrar e conferir). */
  try { var q = new URLSearchParams(location.search).get("modo"); if (q === "escuro" || q === "claro") atual = { modo: q }; } catch (e) {}
  aplicar(atual);
  document.addEventListener("click", function (e) {
    var b = e.target.closest("[data-escolhe-modo]"); if (!b) return;
    atual.modo = b.dataset.escolheModo;
    gravar(atual); aplicar(atual);
  });
  document.addEventListener("DOMContentLoaded", function () { aplicar(atual); });
})();
