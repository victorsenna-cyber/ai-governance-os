// Quadro "Folha do mês" da tela Hoje (16/11/2026, migração 0003, pedido do Qxdonó na call de 13/11).
// O Qxdonó anota o pagamento feito por fora; Max, Qxfinz e quem fecha a folha marcam: vai na folha,
// não vai na folha ou pago em dinheiro. Quem não tem acesso à folha não vê o quadro (o portal
// responde 403 e o bloco fica escondido). O banco filtra o que cada um lê. Sem script inline.
(function () {
  "use strict";
  var $ = function (id) { return document.getElementById(id); };
  var caixa = $("folha");
  if (!caixa) return;
  var estado = { situacoes: {}, podeAnotar: false, podeClassificar: false, mes: "" };
  var SINAL = { a_classificar: "atencao", vai_na_folha: "ok", nao_vai_na_folha: "info", pago_em_dinheiro: "ok" };

  function el(tag, classe, texto) { var e = document.createElement(tag); if (classe) e.className = classe; if (texto != null) e.textContent = texto; return e; }
  function dizer(texto, sinal) { var a = $("folha-aviso"); a.textContent = texto || ""; if (sinal) a.dataset.sinal = sinal; else delete a.dataset.sinal; }
  function reais(v) { return v == null ? "sem valor" : Number(v).toLocaleString("pt-BR", { style: "currency", currency: "BRL" }); }
  function mesNome(iso) { var p = (iso || "").split("-"); var d = new Date(+p[0], +p[1] - 1, 1); return isNaN(d) ? "" : d.toLocaleDateString("pt-BR", { month: "long", year: "numeric" }); }
  function pedir(metodo, rota, corpo) {
    return fetch(rota, { method: metodo, credentials: "same-origin", headers: corpo ? { "Content-Type": "application/json" } : {}, body: corpo ? JSON.stringify(corpo) : undefined })
      .then(function (r) {
        return r.json().catch(function () { return {}; }).then(function (j) { j._status = r.status; return r.ok ? j : Promise.reject(j); });
      });
  }

  function linha(o) {
    var li = el("li", "item");
    var selo = el("span", "marcacao", estado.situacoes[o.situacao] || o.situacao);
    if (SINAL[o.situacao] === "atencao") selo.dataset.idade = "velho";
    var meio = el("div");
    meio.appendChild(el("div", "item__o-que", o.pessoa_nome + " · " + reais(o.valor)));
    var onde = o.motivo + " · " + mesNome(o.mes);
    if (o.origem === "ia") onde += " · pela IA";
    if (o.nota) onde += " · nota: " + o.nota;
    meio.appendChild(el("div", "item__onde", onde));
    li.appendChild(selo); li.appendChild(meio);
    var acoes = el("div", "fila");
    if (estado.podeClassificar) {
      var envolve = el("div", "campo"), sel = el("select"); envolve.appendChild(sel); sel.setAttribute("aria-label", "Classificar " + o.pessoa_nome);
      Object.keys(estado.situacoes).forEach(function (k) { var op = el("option", null, estado.situacoes[k]); op.value = k; if (k === o.situacao) op.selected = true; sel.appendChild(op); });
      sel.addEventListener("change", function () {
        pedir("POST", "/api/folha/" + o.id + "/classificar", { situacao: sel.value })
          .then(function () { dizer("Classificado.", "ok"); carregar(); })
          .catch(function (j) { dizer(j.erro || "não foi; tente de novo", "erro"); sel.value = o.situacao; });
      });
      acoes.appendChild(envolve);
    }
    if (estado.podeAnotar && o.situacao === "a_classificar") {
      var b = el("button", "botao botao--fantasma", "Apagar"); b.type = "button";
      b.addEventListener("click", function () {
        if (!confirm("Apagar a anotação de " + o.pessoa_nome + "?")) return;
        pedir("POST", "/api/folha/" + o.id + "/apagar").then(function () { dizer("Apagada.", "ok"); carregar(); })
          .catch(function (j) { dizer(j.erro || "não foi; tente de novo", "erro"); });
      });
      acoes.appendChild(b);
    }
    li.appendChild(acoes);
    return li;
  }

  function desenhar(j) {
    estado.situacoes = j.situacoes || {}; estado.podeAnotar = !!j.pode_anotar; estado.podeClassificar = !!j.pode_classificar; estado.mes = j.mes;
    var itens = j.itens || [], lista = $("folha-lista"), falta = 0;
    lista.textContent = "";
    itens.forEach(function (o) { if (o.situacao === "a_classificar") falta++; lista.appendChild(linha(o)); });
    if (!itens.length) lista.appendChild(el("li", "vazio", "Nada anotado em " + mesNome(j.mes + "-01") + "."));
    $("folha-nota").textContent = falta ? falta + " a classificar" : "tudo classificado";
    $("folha-form").hidden = !estado.podeAnotar;
    if (estado.podeAnotar && !$("folha-mes").value) $("folha-mes").value = j.mes;
    const abrirPeloMenu = caixa.hidden && location.hash === "#folha";
    caixa.hidden = false;
    if (abrirPeloMenu) caixa.scrollIntoView({block:"start"});
  }

  function carregar() {
    pedir("GET", "/api/folha").then(desenhar).catch(function (j) { if (j && j._status && j._status !== 403 && j._status !== 401 && j._status !== 503) { caixa.hidden = false; dizer(j.erro || "a folha não carregou", "erro"); } });
  }

  $("folha-form").addEventListener("submit", function (ev) {
    ev.preventDefault();
    var corpo = { mes: $("folha-mes").value, pessoa: $("folha-pessoa").value, valor: $("folha-valor").value, motivo: $("folha-motivo").value };
    pedir("POST", "/api/folha", corpo).then(function () {
      dizer("Anotado. Fica a classificar até o Max ou a Qxfinz marcarem.", "ok");
      $("folha-pessoa").value = ""; $("folha-valor").value = ""; $("folha-motivo").value = "";
      carregar();
    }).catch(function (j) { dizer(j.erro || "não foi; tente de novo", "erro"); });
  });

  carregar();
})();
