// Tela "Ligar hoje" (16/11/2026, migração 0005). Lista do dia de /api/ligar (o banco monta, com o login da
// pessoa); o resultado de cada contato vai num toque para POST /api/ligar. O sistema não manda mensagem a
// cliente (regra 7): o botão "WhatsApp" só abre a conversa no celular de quem toca. Sem script inline.
(function () {
  "use strict";
  var $ = function (id) { return document.getElementById(id); };
  var SINAL = { ligou: "info", sem_resposta: "atencao", orcamento: "ok", nao_quer: "" };
  var ORDEM = ["ligou", "sem_resposta", "orcamento", "nao_quer"];
  var estado = { resultados: {}, podeRegistrar: false };
  var pedir = window.gsPedir;

  function el(tag, classe, texto) { var e = document.createElement(tag); if (classe) e.className = classe; if (texto != null) e.textContent = texto; return e; }
  function dizer(texto, sinal, link) {
    var a = $("aviso"); a.textContent = texto || ""; if (sinal) a.dataset.sinal = sinal; else delete a.dataset.sinal;
    if (link) { a.appendChild(document.createTextNode(" ")); var l = el("a", null, link[0]); l.href = link[1]; l.target = "_blank"; l.rel = "noopener"; a.appendChild(l); }
  }
  function hora(iso) { var d = new Date(iso); return isNaN(d) ? "" : d.toLocaleTimeString("pt-BR", { timeZone: "America/Cuiaba", hour: "2-digit", minute: "2-digit" }); }
  function quando(iso) { var d = new Date(iso); return isNaN(d) ? "" : d.toLocaleDateString("pt-BR", { timeZone: "America/Cuiaba", day: "2-digit", month: "2-digit" }) + " " + hora(iso); }
  function ico(caminho) {
    var s = document.createElementNS("http://www.w3.org/2000/svg", "svg"); s.setAttribute("class", "ico"); s.setAttribute("viewBox", "0 0 24 24"); s.setAttribute("aria-hidden", "true");
    var p = document.createElementNS("http://www.w3.org/2000/svg", "path"); p.setAttribute("d", caminho); s.appendChild(p); return s;
  }
  var FONE = "M21 16.4v2.9a1.9 1.9 0 0 1-2.1 1.9 18.8 18.8 0 0 1-8.2-2.9 18.5 18.5 0 0 1-5.7-5.7A18.8 18.8 0 0 1 2.1 4.4 1.9 1.9 0 0 1 4 2.3h2.9a1.9 1.9 0 0 1 1.9 1.6c.1.9.4 1.8.7 2.7a1.9 1.9 0 0 1-.4 2L7.9 9.8a15.2 15.2 0 0 0 5.7 5.7l1.2-1.2a1.9 1.9 0 0 1 2-.4c.9.3 1.8.6 2.7.7a1.9 1.9 0 0 1 1.6 1.9z";
  var BALAO = "M20.5 11.6a8.4 8.4 0 0 1-12.4 7.4L3.5 20.5l1.5-4.4a8.4 8.4 0 1 1 15.5-4.5z";

  function enviar(corpo, botao, frase, link) {
    var painel = botao.closest("dialog");
    var botoes = painel ? [...painel.querySelectorAll("[data-resultado]")] : [botao];
    botoes.forEach(b => b.disabled = true);
    botao.setAttribute("aria-busy", "true");
    pedir("POST", "/api/ligar", corpo)
      .then(function () { if (painel && painel.open) painel.close();
        dizer(frase, "ok", link);
        return carregar().then(() => {
          const proximo = document.querySelector("#pendentes a, #feitos-lista button");
          if (proximo) proximo.focus();
        }); })
      .catch(function (j) { dizer((j && j.erro) || "Não foi; tente de novo.", "erro"); botoes.forEach(b => b.disabled = false); botao.removeAttribute("aria-busy");
        if (painel && painel.open) {
          let msg = painel.querySelector('[role="alert"]');
          if (!msg) { msg = el("p", "aviso"); msg.setAttribute("role", "alert"); painel.append(msg); }
          msg.textContent = $("aviso").textContent;
        } });
  }

  function onde(c) {
    var partes = [];
    if (c.cidade) partes.push(c.cidade);
    partes.push("parado há " + c.parado);
    if (c.compras) partes.push(c.compras + (c.compras > 1 ? " compras" : " compra") + (c.ultima ? ", a última em " + c.ultima : ""));
    return partes.join(" · ");
  }

  function mostrarErro(e) { dizer(e.erro || "Falha ao consultar", "erro"); }
  function detalhe(c, registrar) {
    var caixa = el("div", "ligar__detalhe");
    var abrir = el("button", "linha-abrir", "Histórico e orçamentos");
    abrir.type = "button";
    caixa.appendChild(abrir);
    var conteudo = el("div", "corpo-detalhe");
    var painel = gsDetalhe(abrir, "Histórico e orçamentos · " + c.nome, conteudo);
    function preencher(j) {
      conteudo.replaceChildren();
      var perfil = j.cliente;
      conteudo.appendChild(el("p", null, [perfil.nome, perfil.cidade, perfil.telefone].filter(Boolean).join(" · ")));
      if (perfil.crm) {
        var cadastro = el("a", "botao", "Abrir no CRM"); cadastro.href = perfil.crm;
        cadastro.target = "_blank"; cadastro.rel = "noopener"; conteudo.appendChild(cadastro);
      }
      for (var h of j.historico) {
        conteudo.appendChild(el("p", null, [quando(h.quando), h.por, h.resultado, h.motivo,
          h.passo, h.retorno, h.corrigido_em ? "Desfeito" : h.estado].filter(Boolean).join(" · ")));
        if (h.atualizado_crm) conteudo.appendChild(el("p", "t-nota",
          ["Twenty", h.atividade, h.vencimento_crm, h.concluida ? "Concluída" : ""].filter(Boolean).join(" · ")));
      }
      var escolha = el("select"); escolha.appendChild(el("option", null, "Selecione o orçamento"));
      escolha.options[0].value = "";
      for (var o of j.abertos) {
        var descricao = [o.titulo, o.estagio, o.valor != null ? Number(o.valor).toLocaleString("pt-BR", {style:"currency",currency:"BRL"}) : "", o.previsao].filter(Boolean).join(" · ");
        var link = el("a", "botao", descricao);
        link.href = j.crm_site + "/object/opportunity/" + encodeURIComponent(o.id_crm);
        link.target = "_blank"; link.rel = "noopener"; conteudo.appendChild(link);
        var opcao = el("option", null, descricao); opcao.value = o.id_crm; escolha.appendChild(opcao);
      }
      if (!j.historico.length && !j.abertos.length) conteudo.appendChild(el("p", null, "Sem registros"));
      if (registrar) registrar(escolha, j.abertos.length);
    }
    var leitura;
    caixa.carregar = function () {
      if (!leitura) leitura = pedir("GET", "/api/ligar?cliente=" + c.id).then(preencher)
        .catch(function (e) { leitura = null; throw e; });
      return leitura;
    };
    abrir.addEventListener("click", function () {
      caixa.carregar().catch(function (e) { conteudo.textContent = e.erro || "Falha ao consultar"; });
    });
    caixa.abrir = function () { if (!painel.open) abrir.click(); };
    return caixa;
  }
  function campo(grupo, rotulo, tipo) {
    var label = el("label", null, rotulo + " "), input = el("input");
    input.type = tipo; input.maxLength = 500; label.appendChild(input); grupo.appendChild(label); return input;
  }

  function selecao(grupo, rotulo, opcoes) {
    const label = el("label", null, rotulo + " "), select = el("select");
    select.appendChild(el("option", null, "Selecione")).value = "";
    Object.entries(opcoes).forEach(([valor, texto]) => {
      select.appendChild(el("option", null, texto)).value = valor;
    });
    label.appendChild(select);
    grupo.appendChild(label);
    return select;
  }

  function pendente(c) {
    var li = el("li", "item ligar__item");
    var cab = el("div", "ligar__cabeca");
    cab.appendChild(el("div", "item__o-que", c.nome)); cab.appendChild(el("div", "item__onde", onde(c)));
    li.appendChild(cab);
    var contato = el("div", "ligar__contato");
    var tel = el("a", "botao"); tel.href = "tel:" + (c.fone ? "+" + c.fone : c.telefone); tel.appendChild(ico(FONE)); tel.appendChild(document.createTextNode("Ligar"));
    tel.setAttribute("aria-label", "Ligar para " + c.nome); contato.appendChild(tel);
    if (c.fone) {
      var wa = el("a", "botao"); wa.href = "https://wa.me/" + c.fone; wa.target = "_blank"; wa.rel = "noopener";
      wa.appendChild(ico(BALAO)); wa.appendChild(document.createTextNode("WhatsApp")); wa.setAttribute("aria-label", "Abrir o WhatsApp de " + c.nome);
      contato.appendChild(wa);
    }
    // 28/11/2026 (mapa de clientes): abre a área Clientes com este cliente selecionado na ficha e no mapa.
    var noMapa = el("a", "botao botao--fantasma", "Ver no mapa"); noMapa.href = "/areas/clientes?cliente=" + encodeURIComponent(c.id);
    noMapa.setAttribute("aria-label", "Ver " + c.nome + " no mapa"); contato.appendChild(noMapa);
    li.appendChild(contato);
    var seletor, quantidade;
    var ficha = detalhe(c, function (escolha, n) {
      seletor = escolha; quantidade = n;
      if (n && estado.podeRegistrar) ficha.querySelector(".corpo-detalhe").append(escolha);
    });
    li.appendChild(ficha);
    if (estado.podeRegistrar) {
      var grupo = el("div", "ligar__resultado"); grupo.setAttribute("role", "group"); grupo.setAttribute("aria-label", "Como foi com " + c.nome);
      grupo.appendChild(el("span", "t-rotulo ligar__como", "Como foi"));
      var passo = campo(grupo, "Próximo passo", "text"), retorno = campo(grupo, "Data do retorno", "date");
      var motivo = campo(grupo, "Motivo do não", "text");
      const classificacao = el("fieldset", "ligar__classificacao");
      classificacao.hidden = true;
      classificacao.appendChild(el("legend", null, "Novo orçamento"));
      const tipoCliente = selecao(classificacao, "Tipo de cliente da venda", {
        CLIENTE_NOVO: "Cliente novo",
        RECOMPRA_MESMO_PRODUTO: "Recompra (mesmo produto)",
        RECOMPRA_NOVO_PRODUTO: "Recompra (novo tipo de produto)",
      });
      const origemContato = selecao(classificacao, "Origem do contato", {
        PROSPECCAO_ATIVA: "Prospecção ativa (vendedora buscou)",
        PROCURA_CLIENTE: "Procura do cliente (cliente veio até a fábrica/WhatsApp)",
      });
      grupo.appendChild(classificacao);
      var acao = crypto.randomUUID();
      ORDEM.forEach(function (k) {
        var b = el("button", "botao ligar__opcao", estado.resultados[k] || k); b.type = "button"; b.dataset.resultado = k;
        b.addEventListener("click", async function () {
          const venda = {};
          if (k === "orcamento") {
            const opcoes = grupo.querySelectorAll("[data-resultado]");
            opcoes.forEach(opcao => opcao.disabled = true);
            try { await ficha.carregar(); }
            catch (e) { resultado.close(); mostrarErro(e); return; }
            finally { opcoes.forEach(opcao => opcao.disabled = false); }
            if (!resultado.open || !li.isConnected) return;
            if (quantidade && !seletor.value) {
              resultado.close(); ficha.abrir(); seletor.focus(); dizer("Selecione o orçamento.", "atencao"); return;
            }
            if (!quantidade && (!tipoCliente.value || !origemContato.value)) {
              classificacao.hidden = false;
              (tipoCliente.value ? origemContato : tipoCliente).focus();
              dizer("Informe o tipo de cliente da venda e a origem do contato.", "atencao");
              return;
            }
            if (!quantidade) {
              venda.tipo_cliente_venda = tipoCliente.value;
              venda.origem_contato = origemContato.value;
            }
          }
          enviar({ cliente_id: c.id, acao: acao, resultado: k, motivo: k === "nao_quer" ? motivo.value : "",
            passo: passo.value, retorno: retorno.value, indicado: k === "orcamento" && quantidade ? seletor.value : null,
            ...venda },
            b, c.nome + ": " + (estado.resultados[k] || k).toLowerCase() + ".");
        });
        grupo.appendChild(b);
      });
      const abrir = el("button", "linha-abrir", "Como foi");
      abrir.type = "button";
      li.append(abrir);
      const resultado = gsDetalhe(abrir, "Como foi · " + c.nome, grupo);
    }
    return li;
  }

  function feito(c) {
    var li = el("li", "item ligar__item ligar__item--feito");
    var cab = el("div", "ligar__cabeca");
    cab.appendChild(el("div", "item__o-que", c.nome));
    cab.appendChild(el("div", "item__onde", (c.por ? c.por + " · " : "") + hora(c.quando) + " · " + onde(c)));
    li.appendChild(cab);
    var lado = el("div", "ligar__contato");
    lado.appendChild(el("span", "status" + (SINAL[c.resultado] ? " status--" + SINAL[c.resultado] : ""), c.resultado_nome));
    li.appendChild(detalhe(c));
    var status = el("span", "status"), crm = el("a", "botao", "Abrir no CRM");
    crm.target = "_blank"; crm.rel = "noopener"; lado.append(status, crm);
    function atualizar(estadoCrm, erro, url) {
      status.hidden = !estadoCrm; status.textContent = erro || estadoCrm || "";
      crm.hidden = !url; if (url) crm.href = url;
    }
    atualizar(c.estado, c.erro, c.cartao);
    async function consultarEnvio() {
      if (!li.isConnected || document.hidden) return;
      var atraso = 15000;
      try {
        var r = await pedir("GET", "/api/ligar?acao=" + encodeURIComponent(c.acao));
        atualizar(r.estado, r.erro, r.cartao && r.crm_site + "/object/opportunity/" + encodeURIComponent(r.cartao));
        if (!["pendente", "enviando", "corrigir"].includes(r.estado)) return;
        if (r.erro) atraso = 60000;
      } catch (_) { atraso = 60000; }
      setTimeout(consultarEnvio, atraso);
    }
    if (c.acao && ["pendente", "enviando", "corrigir"].includes(c.estado)) setTimeout(consultarEnvio, 2000);
    if (estado.podeRegistrar) {
      var d = el("button", "botao botao--fantasma", "Desfazer"); d.type = "button"; d.setAttribute("aria-label", "Desfazer o registro de " + c.nome);
      d.addEventListener("click", function () { enviar({ cliente_id: c.id, anterior: c.acao, desfazer: true }, d, "Desfeito: " + c.nome + " voltou para a lista."); });
      lado.appendChild(d);
    }
    li.appendChild(lado);
    return li;
  }

  function desenhar(j) {
    estado.resultados = j.resultados || {}; estado.podeRegistrar = !!j.pode_registrar;
    var itens = j.itens || [], pend = itens.filter(function (c) { return !c.resultado; }), feitos = itens.filter(function (c) { return c.resultado; });
    $("feitos").textContent = feitos.length; $("total").textContent = itens.length;
    $("barra").dataset.larg = String(itens.length ? Math.round(20 * feitos.length / itens.length) * 5 : 0);
    var d = new Date(j.hoje + "T12:00:00");
    $("ligar-dia").textContent = "Ligar hoje · " + d.toLocaleDateString("pt-BR", { weekday: "long", day: "2-digit", month: "2-digit" });
    window.gsMarcarFonte($("fonte"), "base do ERP no CRM", j.fonte, "aguardando leitura");
    var ul = $("pendentes"); ul.textContent = "";
    pend.forEach(function (c) { ul.appendChild(pendente(c)); });
    if (!pend.length && !j.mais) ul.appendChild(itens.length ? el("li", "vazio", "Lista de hoje feita. Amanhã entram os próximos.") :
      filtroAtivo() ? vazioDoFiltro() : el("li", "vazio", "Ninguém para procurar hoje: a base do CRM ainda não trouxe a última compra e o telefone dos clientes."));
    $("pend-nota").textContent = pend.length ? pend.length + " por fazer" : "";
    var uf = $("feitos-lista"); uf.textContent = "";
    feitos.forEach(function (c) { uf.appendChild(feito(c)); });
    $("feitos-caixa").hidden = !feitos.length;
  }

  var carregados = [], versao = "", filtros = "", geracao = 0;
  // 06/12/2026 (B2): lista vazia com filtro é o filtro, não o CRM. Ativo = algum campo do filtro preenchido.
  function filtroAtivo() { return [...new URLSearchParams(filtros).values()].some(function (v) { return v.trim(); }); }
  function vazioDoFiltro() {
    var li = el("li", "vazio ligar-vazio-filtro", "Nenhum cliente com esse filtro.");
    var limpar = el("button", "botao", "Limpar filtro"); limpar.type = "button";
    limpar.onclick = function () { $("filtros").reset(); filtros = ""; carregados = []; carregar(); };
    li.appendChild(limpar);
    return li;
  }
  async function carregar(mais) {
    var turno = ++geracao, linhas = mais ? carregados.slice() : [];
    var alvo = mais ? linhas.length + 10 : Math.max(10, carregados.length);
    var v = mais ? versao : "", pagina;
    $("mais-clientes").disabled = true;
    try {
      do {
        var q = new URLSearchParams(filtros); q.set("pagina", "1"); q.set("offset", linhas.length);
        if (v) q.set("versao", v);
        pagina = await pedir("GET", "/api/ligar?" + q);
        if (turno !== geracao) return;
        v = pagina.versao; linhas.push(...pagina.itens);
      } while (pagina.mais && linhas.length < alvo);
      carregados = linhas; versao = v; desenhar({...pagina, itens: linhas});
      $("mais-clientes").hidden = !pagina.mais;
    } catch (e) {
      if (turno !== geracao) return;
      mostrarErro(e);
      if (!carregados.length) $("pendentes").replaceChildren(el("li", "vazio", $("aviso").textContent));
    }
    finally { if (turno === geracao) $("mais-clientes").disabled = false; }
  }
  $("mais-clientes").onclick = function () { carregar(true); };
  const filtro = gsDetalhe($("abrir-filtros"), "Filtrar", $("filtros"));
  $("filtros").onsubmit = function (e) {
    filtro.close();
    e.preventDefault(); filtros = new URLSearchParams(new FormData(this)).toString(); carregados = []; carregar();
  };
  $("consulta").onsubmit = async function (e) {
    e.preventDefault();
    try {
      var j = await pedir("GET", "/api/ligar?" + new URLSearchParams(new FormData(this)));
      var alvo = $("encontrados"); alvo.replaceChildren();
      j.clientes.forEach(function (c) { var d = detalhe(c); d.firstChild.textContent = c.nome; alvo.appendChild(d); });
      if (!j.clientes.length) alvo.textContent = "Sem registros";
    } catch (erro) { mostrarErro(erro); }
  };
  $("retornos").ontoggle = async function () {
    if (!this.open) return;
    try {
      var j = await pedir("GET", "/api/ligar?retornos=1"), alvo = this.querySelector("div"); alvo.replaceChildren();
      for (var r of j.retornos) {
        var d = detalhe({id:r.cliente_id, nome:r.com.nome}); d.firstChild.textContent = [r.com.nome, r.atividade || r.passo, r.data].join(" · "); alvo.appendChild(d);
      }
      if (!j.retornos.length) alvo.textContent = "Sem registros";
    } catch (erro) { mostrarErro(erro); }
  };
  carregar();
  document.addEventListener("visibilitychange", function () { if (!document.hidden && !document.querySelector(".ligar__item dialog[open]")) carregar(); });
})();
