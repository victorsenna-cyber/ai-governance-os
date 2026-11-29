// O que toda tela do sistema usa (16/11/2026, noite). Sem biblioteca, sem script inline.
//  1. gsPedir: fala com o portal; se o acesso de 1 hora venceu, renova em silêncio uma vez e repete.
//     Sem renovação possível, volta para /entrar, que traz a pessoa de volta a esta tela.
//  2. o menu mostra "Ligar hoje" só para quem tem a lista (vendas, gestão, dono) e esconde "Importar"
//     de quem só lê; as telas que já leram /api/eu reaproveitam a resposta (gsEu).
//  3. o aplicativo: registra o service worker (sw.js), que só guarda a página "sem conexão";
//     nenhum dado da empresa fica guardado no aparelho.
(function () {
  "use strict";
  var renovando = null;

  function renovar() {
    if (!renovando) {
      renovando = fetch("/api/renovar", { method: "POST", credentials: "same-origin", headers: { "Content-Type": "application/json" }, body: "{}" })
        .then(function (r) { return r.ok; }).catch(function () { return false; })
        .then(function (ok) { renovando = null; return ok; });
    }
    return renovando;
  }

  function sairPara() { location.href = "/entrar?volta=" + encodeURIComponent(location.pathname); }

  window.gsPedir = function (metodo, rota, corpo, jaRenovou) {
    return fetch(rota, { method: metodo, credentials: "same-origin",
      headers: corpo ? { "Content-Type": "application/json" } : {}, body: corpo ? JSON.stringify(corpo) : undefined })
      .then(function (r) {
        if (r.status === 401 && !jaRenovou) {
          return renovar().then(function (ok) {
            if (ok) return window.gsPedir(metodo, rota, corpo, true);
            sairPara(); return Promise.reject({ erro: "entre de novo" });
          });
        }
        return r.json().catch(function () { return {}; }).then(function (j) { j._status = r.status; return r.ok ? j : Promise.reject(j); });
      });
  };

  var nav = document.querySelector(".nav-baixo");
  if (nav) {
    window.gsEu = window.gsPedir("GET", "/api/eu").then(function (eu) {
      var pode = eu.pode || {};
      pode.entregas = ["dono", "gestao", "vendas", "financeiro", "operacao"].includes(eu.papel);
      Array.prototype.forEach.call(nav.querySelectorAll("[data-so]"), function (a) { a.hidden = !pode[a.dataset.so]; });
      return eu;
    });
    window.gsEu.catch(function () {});
  }

  if ("serviceWorker" in navigator && location.protocol === "https:") {
    window.addEventListener("load", function () { navigator.serviceWorker.register("/sw.js").catch(function () {}); });
  }
})();
