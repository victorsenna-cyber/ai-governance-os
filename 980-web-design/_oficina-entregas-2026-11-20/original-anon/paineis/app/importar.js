// Tela de importação: envia o arquivo ao portal (/api/importar) e mostra as últimas importações.
// Sem biblioteca, sem script inline (a política de conteúdo do site proíbe).
(function () {
  "use strict";
  var $ = function (id) { return document.getElementById(id); };
  var form = $("form-envio"), tipo = $("tipo"), arquivo = $("arquivo"), zona = $("zona");
  var nome = $("nome-arquivo"), aviso = $("aviso"), botao = $("enviar"), lista = $("lista");
  var TETO = 25 * 1024 * 1024;
  var ESTADO = {
    recebido: ["info", "info", "recebido"],
    lendo: ["atencao", "atencao", "lendo"],
    aguardando_ia: ["atencao", "atencao", "guardado"],
    lido: ["ok", "ok", "lido"],
    erro: ["erro", "erro", "erro"]
  };

  function dizer(texto, sinal) { aviso.textContent = texto; if (sinal) aviso.dataset.sinal = sinal; else delete aviso.dataset.sinal; }
  function hora(iso) {
    var d = new Date(iso.replace(/([+-]\d\d)(\d\d)$/, "$1:$2"));
    return isNaN(d) ? iso : d.toLocaleString("pt-BR", { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" });
  }
  function el(tag, classe, texto) { var e = document.createElement(tag); if (classe) e.className = classe; if (texto != null) e.textContent = texto; return e; }

  function mostrarArquivo() {
    var f = arquivo.files[0];
    nome.textContent = f ? f.name + " · " + Math.max(1, Math.round(f.size / 1024)) + " KB" : "";
  }
  arquivo.addEventListener("change", mostrarArquivo);
  ["dragenter", "dragover"].forEach(function (ev) { zona.addEventListener(ev, function (e) { e.preventDefault(); zona.dataset.sobre = ""; }); });
  ["dragleave", "drop"].forEach(function (ev) { zona.addEventListener(ev, function (e) { e.preventDefault(); delete zona.dataset.sobre; }); });
  zona.addEventListener("drop", function (e) { if (e.dataTransfer.files.length) { arquivo.files = e.dataTransfer.files; mostrarArquivo(); } });

  form.addEventListener("submit", function (e) {
    e.preventDefault();
    var f = arquivo.files[0];
    if (!tipo.value) { dizer("Escolha que relatório é.", "erro"); tipo.focus(); return; }
    if (!f) { dizer("Escolha o arquivo.", "erro"); return; }
    if (f.size > TETO) { dizer("O arquivo passa de 25 MB.", "erro"); return; }
    botao.disabled = true; botao.setAttribute("aria-busy", "true"); dizer("Enviando…");
    fetch("/api/importar", {
      method: "POST", body: f, credentials: "same-origin",
      headers: { "X-Tipo": tipo.value, "X-Arquivo": encodeURIComponent(f.name), "Content-Type": "application/octet-stream" }
    }).then(function (r) { return r.json().then(function (j) { return [r.ok, j]; }); })
      .then(function (res) {
        if (res[0]) { dizer("Recebido. A leitura começa agora.", "ok"); form.reset(); mostrarArquivo(); carregar(); }
        else dizer(res[1].erro || "Não deu para enviar.", "erro");
      })
      .catch(function () { dizer("Sem conexão com o sistema. Tente de novo.", "erro"); })
      .then(function () { botao.disabled = false; botao.removeAttribute("aria-busy"); });
  });

  function abrirLeitura(r) {
    var painel = $("painel-leitura");
    $("titulo-leitura").textContent = r.tipo_nome + " · " + hora(r.recebido_em);
    $("texto-leitura").textContent = "Carregando…";
    painel.hidden = false;
    fetch("/api/leitura/" + encodeURIComponent(r.id), { credentials: "same-origin" })
      .then(function (x) { return x.ok ? x.text() : Promise.reject(); })
      .then(function (t) { $("texto-leitura").textContent = t; })
      .catch(function () { $("texto-leitura").textContent = r.resumo || "A leitura ainda não está pronta."; });
    painel.scrollIntoView({ behavior: "smooth", block: "start" });
  }
  $("fechar-leitura").addEventListener("click", function () { $("painel-leitura").hidden = true; });

  function desenhar(itens) {
    lista.textContent = "";
    if (!itens.length) { lista.appendChild(el("li", "vazio", "Nenhum relatório enviado ainda.")); return; }
    itens.forEach(function (r) {
      var s = ESTADO[r.estado] || ESTADO.recebido;
      var li = el("li", "item"), led = el("i", "led"), meio = el("div");
      led.dataset.sinal = s[0];
      meio.appendChild(el("div", "item__o-que", r.tipo_nome));
      meio.appendChild(el("div", "item__onde", (r.resumo || r.arquivo_original) + " · " + r.por + " · " + hora(r.recebido_em)));
      li.appendChild(led); li.appendChild(meio); li.appendChild(el("span", "status status--" + s[1], s[2]));
      if (r.estado === "lido") {
        li.setAttribute("role", "button"); li.tabIndex = 0;
        li.addEventListener("click", function () { abrirLeitura(r); });
        li.addEventListener("keydown", function (e) { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); abrirLeitura(r); } });
      }
      lista.appendChild(li);
    });
  }

  function carregar() {
    fetch("/api/importacoes", { credentials: "same-origin" })
      .then(function (r) { return r.ok ? r.json() : Promise.reject(r.status); })
      .then(desenhar)
      .catch(function () { lista.textContent = ""; lista.appendChild(el("li", "vazio", "Não deu para carregar a lista agora.")); });
  }
  fetch("/api/eu", { credentials: "same-origin" }).then(function (r) { return r.ok ? r.json() : null; })
    .then(function (j) { if (j) $("quem").textContent = "você: " + j.usuario; }).catch(function () {});
  carregar();
  setInterval(function () { if (!document.hidden) carregar(); }, 15000);
})();
