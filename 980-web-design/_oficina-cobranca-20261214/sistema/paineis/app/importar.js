// Tela de importação: envia o arquivo ao portal (/api/importar) e mostra as últimas importações.
// 06/12/2026 (call de 03/12 com a Qxvend): o orçamento lido abre a conferência (/api/orcamento/<id>) e,
// conferido, vai para o CRM (/api/orcamento/<id>/crm). Campo vazio é obrigatório (nº, cliente, valor, origem).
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
    aguardando_ia: ["atencao", "atencao", "aguardando IA"],
    lido: ["ok", "ok", "lido"],
    erro: ["erro", "erro", "erro"]
  };

  function dizer(texto, sinal) { aviso.textContent = texto; if (sinal) aviso.dataset.sinal = sinal; else delete aviso.dataset.sinal; }
  function hora(iso) {
    var d = new Date(iso.replace(/([+-]\d\d)(\d\d)$/, "$1:$2"));
    return isNaN(d) ? iso : d.toLocaleString("pt-BR", { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" });
  }
  function el(tag, classe, texto) { var e = document.createElement(tag); if (classe) e.className = classe; if (texto != null) e.textContent = texto; return e; }

  var ACEITA = arquivo.accept, ACEITA_TIPO = { orcamento: ".pdf,.html,.htm,.txt" };
  tipo.addEventListener("change", function () { arquivo.accept = ACEITA_TIPO[tipo.value] || ACEITA; });
  function estadoDe(r) {
    if (r.tipo !== "orcamento" || r.estado !== "lido") return ESTADO[r.estado] || ESTADO.recebido;
    var c = r.crm;
    if (!c) return ["atencao", "atencao", "conferir"];
    if (c.estado === "confirmado") return ["ok", "ok", c.sem_empresa ? "no CRM · sem empresa" : "no CRM"];
    return c.erro ? ["atencao", "atencao", "CRM: aguardando"] : ["info", "info", "indo ao CRM"];
  }

  tipo.disabled = true;
  gsPedir("GET", "/api/tipos").then(tipos => {
    for (const [valor, rotulo] of Object.entries(tipos)) {
      if (valor !== "_status") tipo.add(new Option(rotulo, valor));
    }
    tipo.disabled = false;
  }).catch(() => dizer("Não deu para carregar a lista agora.", "erro"));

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
    if (!f) { dizer("Escolha o arquivo.", "erro"); arquivo.focus(); return; }
    if (f.size > TETO) { dizer("O arquivo passa de 25 MB.", "erro"); return; }
    botao.disabled = true; botao.setAttribute("aria-busy", "true"); dizer("Enviando…");
    fetch("/api/importar", {
      method: "POST", body: f, credentials: "same-origin",
      headers: { "X-Tipo": tipo.value, "X-Arquivo": encodeURIComponent(f.name), "Content-Type": "application/octet-stream" }
    }).then(function (r) { return r.json().then(function (j) { return [r.ok, j]; }); })
      .then(function (res) {
        if (res[0]) { dizer("Recebido. Acompanhe a leitura na lista abaixo.", "ok"); form.reset(); mostrarArquivo(); pendente = true; carregar(); }
        else dizer(res[1].erro || "Não deu para enviar.", "erro");
      })
      .catch(function () { dizer("Sem conexão com o sistema. Tente de novo.", "erro"); })
      .then(function () { botao.disabled = false; botao.removeAttribute("aria-busy"); });
  });

  var ultimaLinha, leituraAtual = 0;
  function abrirLeitura(r, linha) {
    ultimaLinha = linha;
    const leitura = ++leituraAtual;
    var painel = $("painel-leitura");
    $("titulo-leitura").textContent = r.tipo_nome + " · " + hora(r.recebido_em);
    $("texto-leitura").textContent = "Carregando…";
    painel.hidden = false; $("painel-orcamento").hidden = true; ++orcPedido;
    fetch("/api/leitura/" + encodeURIComponent(r.id), { credentials: "same-origin" })
      .then(function (x) { return x.ok ? x.text() : Promise.reject(); })
      .then(function (t) { if (leitura === leituraAtual) $("texto-leitura").textContent = t; })
      .catch(function () { if (leitura === leituraAtual) $("texto-leitura").textContent = r.resumo || "A leitura ainda não está pronta."; });
    $("fechar-leitura").focus();
  }
  $("fechar-leitura").addEventListener("click", function () { $("painel-leitura").hidden = true; ++leituraAtual;
    if (ultimaLinha?.isConnected) ultimaLinha.focus();
    else lista.querySelector('[role="button"]')?.focus();
  });

  document.addEventListener("keydown", e => {
    if (e.key === "Escape" && !$("painel-leitura").hidden) {
      e.preventDefault();
      $("fechar-leitura").click();
    } else if (e.key === "Escape" && !$("painel-orcamento").hidden) {
      e.preventDefault();
      $("fechar-orcamento").click();
    }
  });

  // ── Conferência do orçamento ──────────────────────────────────────────────────────────────
  var orcAtual = null, orcLinha = null, orcPedido = 0;
  var formOrc = $("form-orcamento"), orcAviso = $("orc-aviso"), orcBotao = $("orc-enviar");
  var CAMPOS_ORC = ["numero", "cliente", "valor", "peso", "origem"];
  var OBRIGATORIO = { numero: "o nº do orçamento", cliente: "o cliente", valor: "o valor total", origem: "onde o orçamento foi feito" };
  function brl(v) { return Number(v).toLocaleString("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 2 }); }
  function paraCampo(nome, v) {
    if (v == null || v === "") return "";
    if (nome === "valor") return brl(v);
    if (nome === "peso") return Number(v).toLocaleString("pt-BR", { maximumFractionDigits: 3 });
    return String(v);
  }
  function dizerOrc(texto, sinal) { orcAviso.textContent = texto; if (sinal) orcAviso.dataset.sinal = sinal; else delete orcAviso.dataset.sinal; }
  function preencherOrc(c) {
    orcAtual = c;
    CAMPOS_ORC.forEach(function (nome) {
      var f = (c.campos || {})[nome] || {}, entrada = $("orc-" + nome), nota = $("orc-" + nome + "-lido");
      entrada.value = paraCampo(nome, f.valor);
      entrada.parentNode.removeAttribute("data-erro");
      nota.textContent = f.estado === "lido" ? "lido do arquivo" : f.estado === "enviado" ? "como foi para o CRM"
        : (OBRIGATORIO[nome] ? "não encontrado no arquivo · preencha" : "não encontrado no arquivo");
    });
    var ul = $("orc-produtos"); ul.textContent = "";
    (c.produtos || []).forEach(function (p) {
      var li = el("li", "item"), d = el("div");
      d.appendChild(el("div", "item__o-que", p.descricao));
      d.appendChild(el("div", "item__onde", (p.quantidade != null ? p.quantidade.toLocaleString("pt-BR") + " × " : "") + (p.total != null ? "R$ " + brl(p.total) : "")));
      li.appendChild(d); ul.appendChild(li);
    });
    ul.hidden = !(c.produtos || []).length;
    var e = c.envio;
    if (e && e.estado === "confirmado") dizerOrc(e.sem_empresa ? "Está no CRM. O cliente não foi achado pelo nome: ligue a empresa no cartão." : "Está no CRM. Mandar de novo atualiza valor e peso, não duplica.", "ok");
    else if (e && e.estado === "pendente") dizerOrc(e.erro ? "Ainda não chegou ao CRM: " + e.erro : "Indo para o CRM…", e.erro ? "erro" : null);
    else dizerOrc((c.atencao || []).join(" · "));
    orcBotao.hidden = !c.pode_enviar;
    orcBotao.textContent = e ? "Mandar de novo para o CRM" : "Mandar para o CRM";
  }
  function abrirOrcamento(r, linha) {
    orcLinha = linha; var pedido = ++orcPedido;
    $("painel-leitura").hidden = true;
    var painel = $("painel-orcamento");
    $("titulo-orcamento").textContent = "Conferir o orçamento · " + hora(r.recebido_em);
    formOrc.reset(); dizerOrc("Carregando…"); orcAtual = null; painel.hidden = false;
    gsPedir("GET", "/api/orcamento/" + encodeURIComponent(r.id))
      .then(function (c) { if (pedido === orcPedido) { preencherOrc(c); $("orc-numero").focus(); } })
      .catch(function (e) { if (pedido === orcPedido) dizerOrc((e && (e.erro || e.message)) || "Não deu para abrir a leitura agora.", "erro"); });
  }
  $("fechar-orcamento").addEventListener("click", function () {
    $("painel-orcamento").hidden = true; ++orcPedido; orcAtual = null;
    if (orcLinha && orcLinha.isConnected) orcLinha.focus();
  });
  formOrc.addEventListener("submit", function (e) {
    e.preventDefault();
    if (!orcAtual) return;
    var corpo = {}, falta = null;
    CAMPOS_ORC.forEach(function (nome) {
      var entrada = $("orc-" + nome), v = entrada.value.trim();
      corpo[nome] = v;
      if (OBRIGATORIO[nome] && !v) { entrada.parentNode.dataset.erro = ""; if (!falta) falta = [nome, entrada]; }
      else entrada.parentNode.removeAttribute("data-erro");
    });
    if (falta) { dizerOrc("Preencha " + OBRIGATORIO[falta[0]] + ".", "erro"); falta[1].focus(); return; }
    orcBotao.disabled = true; orcBotao.setAttribute("aria-busy", "true"); dizerOrc("Mandando…");
    var id = orcAtual.id;
    gsPedir("POST", "/api/orcamento/" + encodeURIComponent(id) + "/crm", corpo)
      .then(function (envio) {
        dizerOrc("Recebido. O orçamento vai para o CRM em instantes; o estado aparece na lista.", "ok");
        orcBotao.textContent = "Mandar de novo para o CRM";
        if (orcAtual && orcAtual.id === id) orcAtual.envio = envio;
        pendente = true; carregar();
      })
      .catch(function (e) { dizerOrc((e && (e.erro || e.message)) || "Não deu para mandar. Tente de novo.", "erro"); })
      .then(function () { orcBotao.disabled = false; orcBotao.removeAttribute("aria-busy"); });
  });

  function desenhar(itens) {
    const foco = lista.contains(document.activeElement) ? document.activeElement.dataset.id : null;
    lista.textContent = "";
    if (!itens.length) { lista.appendChild(el("li", "vazio", "Nenhum relatório enviado ainda.")); return; }
    itens.forEach(function (r) {
      var s = estadoDe(r);
      var li = el("li", "item"), led = el("i", "led"), meio = el("div");
      led.dataset.sinal = s[0];
      meio.appendChild(el("div", "item__o-que", r.tipo_nome));
      const legenda = [r.resumo || r.arquivo_original, r.por, r.recebido_em && hora(r.recebido_em)].filter(Boolean).join(" · ");
      if (legenda) meio.appendChild(el("div", "item__onde", legenda));
      li.appendChild(led); li.appendChild(meio); li.appendChild(el("span", "status status--" + s[1], s[2]));
      if (r.estado === "lido") {
        var abrir = r.tipo === "orcamento" ? abrirOrcamento : abrirLeitura;
        li.dataset.id = r.id;
        li.setAttribute("role", "button"); li.tabIndex = 0;
        li.addEventListener("click", function () { abrir(r, li); });
        li.addEventListener("keydown", function (e) { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); abrir(r, li); } });
      }
      lista.appendChild(li);
      if (foco && foco === r.id) li.focus();
      if (ultimaLinha?.dataset.id === r.id) ultimaLinha = li;
    });
  }

  function carregar() {
    if (consultando) return;
    consultando = true;
    fetch("/api/importacoes", { credentials: "same-origin" })
      .then(function (r) { return r.ok ? r.json() : Promise.reject(r.status); })
      .then(function (itens) {
        pendente = itens.some(r => r.estado === "recebido" || r.estado === "lendo" || (r.crm && r.crm.estado === "pendente"));
        desenhar(itens);
      })
      .catch(function () { lista.textContent = ""; lista.appendChild(el("li", "vazio", "Não deu para carregar a lista agora.")); })
      .finally(function () { consultando = false; });
  }
  fetch("/api/eu", { credentials: "same-origin" }).then(function (r) { return r.ok ? r.json() : null; })
    .then(function (j) { if (j) $("quem").textContent = "você: " + j.usuario; }).catch(function () {});
  var consultando = false;
  var pendente = false;
  carregar();
  setInterval(function () {
    if (!document.hidden && pendente) carregar();
  }, 3000);
  setInterval(function () { if (!document.hidden) carregar(); }, 15000);
})();
