(function () {
  "use strict";
  const $ = id => document.getElementById(id);
  const rota = "/api/cobranca";
  const reais = v => v.toLocaleString("pt-BR", {style: "currency", currency: "BRL"});
  const estado = n => n.decisao && !n.decisao.a_rever ? n.decisao.decisao : "pendente";
  const lista = $("cob-lista");
  const erro = $("com-erro");
  let notas = [], filtro = "pendente", ocupado = false;

  function el(tag, classe, texto) {
    const e = document.createElement(tag);
    if (classe) e.className = classe;
    if (texto != null) e.textContent = texto;
    return e;
  }

  function botao(texto, acao) {
    const b = el("button", "botao", texto);
    b.type = "button";
    b.onclick = acao;
    return b;
  }

  function segurar(n, acoes) {
    const form = el("form");
    const motivo = el("select");
    motivo.setAttribute("aria-label", "Motivo");
    motivo.required = true;
    motivo.add(new Option("Escolha o motivo", ""));
    for (const m of ["nota cancelada", "faturado em outra nota", "já combinado com o cliente", "outro"])
      motivo.add(new Option(m, m));
    const obs = el("input");
    obs.maxLength = 200;
    obs.placeholder = "Observação";
    obs.setAttribute("aria-label", "Observação");
    obs.hidden = true;
    const salvar = el("button", "botao botao--acao", "Salvar");
    salvar.disabled = true;
    motivo.onchange = () => {
      salvar.disabled = !motivo.value;
      obs.hidden = motivo.value !== "outro";
    };
    const linha = el("div", "cob-acoes");
    linha.append(salvar, botao("Cancelar", () => form.replaceWith(acoes)));
    form.append(motivo, obs, linha);
    form.onsubmit = e => {
      e.preventDefault();
      if (motivo.value) atualizar({chave: n.chave, decisao: "segurar", motivo: motivo.value,
        obs: motivo.value === "outro" ? obs.value : null});
    };
    acoes.replaceWith(form);
    motivo.focus();
  }

  function ficha(n) {
    const artigo = el("article", "cartao cob-nota");
    const topo = el("header");
    topo.append(el("h2", "t-secao", n.cliente), el("strong", "", reais(n.total_em_aberto)));
    const prazo = n.dias_vencida ? "vencida há " + n.dias_vencida + " dias" : "a vencer";
    artigo.append(topo, el("p", "t-nota", "Nota " + n.documento + " · " + prazo));
    const detalhes = el("details");
    detalhes.append(el("summary", "", "Parcelas (" + n.parcelas.length + ")"));
    for (const p of n.parcelas) {
      detalhes.append(el("p", "t-nota", [p.parcela, p.vencimento && p.vencimento.split("-").reverse().join("/"),
        reais(p.em_aberto) + " em aberto de " + reais(p.valor), p.status].filter(Boolean).join(" · ")));
    }
    artigo.append(detalhes);
    function aviso(texto) {
      const linha = el("p", "aviso", texto);
      linha.dataset.sinal = "atencao";
      artigo.append(linha);
    }
    for (const sinal of n.sinais) aviso(sinal.texto);
    const acoes = el("div", "cob-acoes");
    const d = n.decisao;
    if (estado(n) === "pendente") {
      if (d) aviso("Mudou desde a sua decisão: decida de novo.");
      acoes.append(botao("Cobrar", () => atualizar({chave: n.chave, decisao: "cobrar", motivo: null})),
        botao("Segurar", () => segurar(n, acoes)));
    } else {
      const dia = d.em.slice(5, 10).split("-").reverse().join("/");
      artigo.append(el("strong", "", d.decisao === "cobrar" ? "Cobrar · por " + d.por + " em " + dia :
        "Segurada: " + d.motivo + (d.obs ? " · " + d.obs : "")));
      acoes.append(botao("Desfazer", () => atualizar({chave: n.chave, decisao: null, motivo: null})));
    }
    artigo.append(acoes);
    return artigo;
  }

  function filtrar() {
    for (const b of $("cob-filtros").children) b.setAttribute("aria-pressed", String(b.value === filtro));
    const visiveis = notas.filter(n => filtro === "todas" || estado(n) === filtro);
    lista.replaceChildren(...visiveis.map(ficha));
    if (!visiveis.length) lista.append(el("p", "vazio", "Nenhuma nota neste filtro."));
  }

  for (const b of $("cob-filtros").children) b.onclick = () => {
    filtro = b.value;
    filtrar();
  };

  function mostrar(j) {
    $("cob-filtros").inert = false;
    notas = j.notas;
    $("cob-aviso").hidden = !j.aviso;
    $("cob-aviso").textContent = j.aviso || "";
    const contar = tipo => notas.filter(n => estado(n) === tipo).length;
    const total = notas.reduce((s, n) => s + Math.round(n.total_em_aberto * 100), 0) / 100;
    $("cob-contagem").textContent = notas.length + " notas · " + reais(total) + " em aberto · " +
      contar("cobrar") + " para cobrar · " + contar("segurar") + " seguradas · " + contar("pendente") + " sem decisão";
    const fora = f => f.n + " (" + reais(f.total) + ")";
    $("cob-fora").textContent = "Fora da lista · Crédito bancário " + fora(j.fora.credito_bancario) + " · Troca " + fora(j.fora.troca);
    filtrar();
  }

  async function atualizar(corpo) {
    if (ocupado) return;
    ocupado = true;
    $("cob-filtros").inert = lista.inert = true;
    erro.textContent = "";
    let mensagem = "";
    if (corpo) {
      try { await window.gsPedir("POST", rota, corpo); }
      catch (e) { mensagem = e.erro || "Não foi possível salvar a decisão."; }
    }
    try { mostrar(await window.gsPedir("GET", rota)); }
    catch (e) {
      notas = [];
      lista.replaceChildren(botao("Tentar novamente", () => atualizar()));
      $("cob-contagem").textContent = $("cob-fora").textContent = "";
      mensagem = [mensagem, e.erro || "Não foi possível carregar as notas."].filter(Boolean).join(" ");
    } finally {
      lista.inert = false;
      ocupado = false;
      erro.dataset.sinal = "erro";
      erro.textContent = mensagem;
      if (mensagem) erro.scrollIntoView({block: "center"});
    }
  }
  atualizar();
})();
