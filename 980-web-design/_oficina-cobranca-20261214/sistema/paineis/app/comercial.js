// Tela Comercial (06/12/2026, call de 03/12 com a Qxvend, P-JD-03): o funil do CRM por etapa, o que andou hoje e na
// semana e o que está parado. Lê /api/comercial, que lê o espelho do CRM no banco com o login da pessoa (RLS).
// Todo número sai com a marcação de fonte; sem leitura do CRM, a tela diz de onde vem em vez de mostrar zero.
// Sem meta, sem comissão e sem previsão nesta versão. Sem script inline.
(function () {
  "use strict";
  var $ = function (id) { return document.getElementById(id); };
  var pedir = window.gsPedir || function (metodo, rota, corpo) {
    return fetch(rota, { method: metodo, credentials: "same-origin",
      headers: corpo ? { "Content-Type": "application/json" } : {}, body: corpo ? JSON.stringify(corpo) : undefined })
      .then(function (r) { return r.json().catch(function () { return {}; }).then(function (j) { return r.ok ? j : Promise.reject(j); }); });
  };

  function el(tag, classe, texto) { var e = document.createElement(tag); if (classe) e.className = classe; if (texto != null) e.textContent = texto; return e; }
  function por(id, texto) { var e = $(id); if (e) e.textContent = texto; return e; }
  function num(n) { return n == null ? "—" : Number(n).toLocaleString("pt-BR"); }
  function reais(v) {
    if (v == null) return "—";
    v = Number(v);
    if (Math.abs(v) >= 1e6) return "R$ " + (v / 1e6).toLocaleString("pt-BR", { maximumFractionDigits: 1 }) + " mi";
    if (Math.abs(v) >= 1e4) return "R$ " + Math.round(v / 1e3).toLocaleString("pt-BR") + " mil";
    return v.toLocaleString("pt-BR", { style: "currency", currency: "BRL", maximumFractionDigits: 0 });
  }
  function plural(n, um, varios) { return num(n) + " " + (n === 1 ? um : varios); }
  // marcação de fonte, como na Hoje: "CRM · lido 06/12 16:15"; velha (mais de 30 min) ou com falha fica âmbar
  function marcar(e, fonte) {
    window.gsMarcarFonte(e, "CRM", fonte, "aguardando a primeira leitura");
  }

  function funil(j, temDado) {
    var abertas = $("etapas-abertas"), depois = $("etapas-depois");
    abertas.replaceChildren(); depois.replaceChildren();
    var et = j.etapas || [];
    et.filter(function (e) { return e.grupo === "aberta"; }).forEach(function (e) {
      var c = el("div", "etapa");
      c.append(el("span", "etapa__nome", e.nome), el("span", "etapa__qtd", temDado ? num(e.n) : "—"),
        el("span", "dinheiro t-nota", temDado ? reais(e.valor) + (e.sem_valor ? " · " + num(e.sem_valor) + " sem valor" : "") : "—"));
      abertas.append(c);
    });
    var a = j.aberto || {};
    if (!abertas.childElementCount && temDado) abertas.append(el("p", "vazio", "Nenhuma oportunidade em aberto."));
    por("abertas-titulo", temDado ? "Em aberto · " + plural(a.n, "oportunidade", "oportunidades") + " · " + reais(a.valor) : "Em aberto");
    function linha(nome, n, valor, detalhe, sinal) {
      var li = el("li", "item"), led = el("i", "led");
      if (sinal) led.dataset.sinal = sinal;
      var meio = el("div");
      meio.append(el("div", "item__o-que", nome), el("div", "item__onde", [temDado ? reais(valor) : "—", detalhe].filter(Boolean).join(" · ")));
      li.append(led, meio, el("span", "etapa__qtd num", temDado ? num(n) : "—"));
      depois.append(li);
    }
    et.filter(function (e) { return e.grupo === "fechada" || e.grupo === "producao"; })
      .forEach(function (e) { linha(e.nome, e.n, e.valor); });
    var ganhos = et.filter(function (e) { return e.grupo === "ganho"; });
    if (ganhos.length === 1) linha("Ganhos · " + ganhos[0].nome, ganhos[0].n, ganhos[0].valor, null, "ok");
    else if (ganhos.length) linha("Ganhos", (j.ganhos || {}).n, (j.ganhos || {}).valor,
      temDado ? ganhos.map(function (e) { return e.nome + " " + num(e.n); }).join(" · ") : null, "ok");
    et.filter(function (e) { return e.grupo === "perdido"; }).forEach(function (e) { linha(e.nome, e.n, e.valor, "à parte"); });
    if (!depois.childElementCount) depois.append(el("li", "vazio", "Nenhuma etapa depois do fechamento."));
  }

  function indicadores(j, temDado) {
    var d = j.dia || {}, a = j.aberto || {};
    function kpi(id, valor, extra) { por(id, temDado ? valor : "—"); por(id + "-extra", temDado ? extra || "" : ""); }
    kpi("kpi-criadas", num(d.criadas_hoje), d.criadas_7d == null ? "Conta a partir do registro da etapa do CRM" : num(d.criadas_7d) + " em 7 dias");
    if (d.enviados_hoje == null) {
      por("kpi-enviados-rotulo", "Em Orçamento enviado agora");
      kpi("kpi-enviados", num(d.em_enviado), "Enviados por dia: a partir do registro da etapa do CRM");
    } else {
      por("kpi-enviados-rotulo", "Orçamentos enviados hoje");
      kpi("kpi-enviados", num(d.enviados_hoje), num(d.enviados_7d) + " em 7 dias · " + num(d.em_enviado) + " em Orçamento enviado agora");
    }
    var f = d.fechados_mes;
    kpi("kpi-fechados", f ? reais(f.valor) : "—", f ? plural(f.n, "oportunidade", "oportunidades") : "Conta a partir do registro da etapa do CRM");
    kpi("kpi-aberto", reais(a.valor), plural(a.n, "oportunidade", "oportunidades") + (a.sem_valor ? " · " + num(a.sem_valor) + " sem valor" : ""));
  }

  function parados(j, temDado) {
    var lista = $("parados");
    lista.replaceChildren();
    (temDado ? j.parados || [] : []).forEach(function (p) {
      var li = el("li", "item"), led = el("i", "led"), meio = el("div");
      led.dataset.sinal = "atencao";
      meio.append(el("div", "item__o-que", p.titulo || "Sem título"),
        el("div", "item__onde", [p.cliente || "Cliente não vinculado", p.etapa, p.valor != null ? reais(p.valor) : ""].filter(Boolean).join(" · ")));
      li.append(led, meio, el("span", "status status--atencao", p.dias === 1 ? "1 dia" : num(p.dias) + " dias"));
      lista.append(li);
    });
    if (!lista.childElementCount) lista.append(el("li", "vazio", temDado ? "Nenhuma oportunidade aberta parada há mais de 2 dias úteis." :
      "Aparece aqui depois da primeira leitura do CRM."));
    por("parados-mais", temDado && j.parados_total > (j.parados || []).length ?
      "Mostrando " + num((j.parados || []).length) + " de " + num(j.parados_total) + ". Os outros estão no CRM." : "");
  }

  function carregar() {
    return pedir("GET", "/api/comercial").then(function (j) {
      // sem leitura do CRM, nenhum número: zero aqui diria que o funil está vazio, e ele só não foi lido
      var temDado = !!(j.fonte && j.fonte.quando);
      if (j.hoje) {
        var d = new Date(j.hoje + "T12:00:00");
        por("com-dia", "Comercial · CRM · " + d.toLocaleDateString("pt-BR", { weekday: "long", day: "2-digit", month: "2-digit" }));
      }
      funil(j, temDado); indicadores(j, temDado); parados(j, temDado);
      Array.prototype.forEach.call(document.querySelectorAll("#funil-marca, #parados-marca, [data-fonte]"), function (e) { marcar(e, j.fonte); });
      por("com-aviso", j.aviso || "");
      por("com-nota", temDado ? j.sem_registro || "" : "");
      por("com-erro", "");
    }).catch(function (j) {
      var e = por("com-erro", (j && j.erro) || "Os números não carregaram; recarregue a tela.");
      if (e) e.dataset.sinal = "erro";
    });
  }
  function dataBR(iso) { return iso.split("-").reverse().join("/"); }

  // 14/12/2026 (call de 14/12, C-04 e D-05; T-2026-12-14-012): o Qxdonó define, conta a conta, quem liga em janeiro
  // (ele ou a Qxvend) e a ordem. Só dono e gestão marcam (pode_marcar); a Qxvend vê o que foi marcado.
  var QUEM = { qxdono: "Qxdonó", qxvend: "Qxvend" };
  function ordinal(n) { return n + "º"; }
  function escolha(rotulo, valores, atual, nomeConta, mudou) {
    var campo = el("label", "campo campo--curto"), sel = el("select");
    campo.append(el("span", "", rotulo), sel);
    valores.forEach(function (v) {
      var o = el("option", "", v[1]); o.value = v[0];
      if (String(atual == null ? "" : atual) === v[0]) o.selected = true;
      sel.append(o);
    });
    sel.setAttribute("aria-label", rotulo + " · " + nomeConta);
    sel.addEventListener("change", function () { mudou(sel); });
    return campo;
  }
  function blocoQuem(conta, podeMarcar, salvar) {
    var bloco = el("div", "conta-quem");
    bloco.dataset.conta = conta.id;
    if (!podeMarcar) {
      var texto = conta.quem ? "Liga: " + QUEM[conta.quem] : "Quem liga: a definir pelo Qxdonó";
      if (conta.ordem) texto += " · " + ordinal(conta.ordem) + " da lista";
      bloco.append(el("span", conta.quem ? "conta-quem__marca" : "t-nota", texto));
      return bloco;
    }
    var quem = [["", "A definir"], ["qxdono", "Qxdonó"], ["qxvend", "Qxvend"]];
    var ordem = [["", "Sem ordem"]];
    for (var i = 1; i <= 20; i++) ordem.push([String(i), ordinal(i)]);
    var selQuem, selOrdem;
    function enviar(sel) {
      salvar(conta, selQuem.value || null, selOrdem.value ? Number(selOrdem.value) : null, sel.dataset.campo);
    }
    var cQuem = escolha("Quem liga", quem, conta.quem, conta.nome, enviar);
    var cOrdem = escolha("Ordem", ordem, conta.ordem, conta.nome, enviar);
    selQuem = cQuem.querySelector("select"); selQuem.dataset.campo = "quem";
    selOrdem = cOrdem.querySelector("select"); selOrdem.dataset.campo = "ordem";
    bloco.append(cQuem, cOrdem);
    return bloco;
  }

  function linhaConta(conta, posicao, podeMarcar, salvar) {
    var li = el("li", "item"), dados = el("div"), compras = el("div", "conta-historico");
    li.value = posicao;
    dados.append(el("div", "item__o-que", conta.nome), el("div", "item__onde", conta.cidade));
    var resumo = plural(conta.compras, "compra", "compras");
    if (conta.valor != null) resumo += " · " + conta.valor.toLocaleString("pt-BR", { style: "currency", currency: "BRL" });
    compras.append(el("strong", "", resumo), el("div", "item__onde", "Última no período em " + dataBR(conta.ultima)));
    var acoes = el("div", "conta-acoes");
    function atalho(texto, href) {
      var link = el("a", "botao", texto);
      link.href = href; link.target = "_blank"; link.rel = "noopener noreferrer";
      link.setAttribute("aria-label", texto + " de " + conta.nome);
      acoes.append(link);
    }
    if (conta.fone) atalho("WhatsApp", "https://wa.me/" + conta.fone);
    else acoes.append(el("span", "t-nota", "Conferir telefone"));
    if (conta.crm) atalho("CRM", conta.crm);
    else atalho("Ficha", "/areas/clientes?cliente=" + encodeURIComponent(conta.id));
    var numero = el("span", "conta-posicao", String(posicao).padStart(2, "0"));
    numero.setAttribute("aria-hidden", "true");
    li.append(numero, dados, compras, acoes, blocoQuem(conta, podeMarcar, salvar));
    return li;
  }

  function abrirCarteira() {
    var busca = $("carteira-busca"), lista = $("carteira-lista"), tentar = $("carteira-tentar");
    var contas = [], carregando = false, podeMarcar = false;
    $("comercial").hidden = true;
    $("ver-funil").removeAttribute("aria-current");
    $("ver-janeiro").setAttribute("aria-current", "page");
    $("carteira").hidden = false;
    por("com-dia", "Comercial · ERP");
    function normalizar(s) { return s.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().trim(); }
    function filtrar() {
      var termo = normalizar(busca.value);
      lista.replaceChildren();
      contas.forEach(function (c, i) {
        if (normalizar(c.nome + " " + c.cidade).includes(termo)) lista.append(linhaConta(c, i + 1, podeMarcar, salvar));
      });
      resumo();
      var n = lista.childElementCount;
      lista.hidden = !n;
      por("carteira-contagem", !contas.length ? "Sem vendas identificadas no período." :
        !n ? "Nenhuma conta encontrada. Tente outro nome ou cidade." :
        n + " de " + plural(contas.length, "conta", "contas") + (contas.length < 20 ? " · Lista incompleta" : ""));
    }
    // O quadro "Ordem das ligações": as contas com ordem, na ordem; e quantas estão com cada um.
    function resumo() {
      var caixa = $("carteira-ordem"), ol = $("carteira-ordem-lista");
      if (!caixa || !ol) return;
      var comOrdem = contas.filter(function (c) { return c.ordem; }).sort(function (a, b) { return a.ordem - b.ordem; });
      var qxdono = contas.filter(function (c) { return c.quem === "qxdono"; }).length;
      var rafa = contas.filter(function (c) { return c.quem === "qxvend"; }).length;
      var definidas = contas.filter(function (c) { return c.quem; }).length;
      ol.replaceChildren();
      comOrdem.forEach(function (c) {
        var li = el("li", "", c.nome + " · " + (c.quem ? QUEM[c.quem] : "quem liga a definir"));
        li.value = c.ordem;
        ol.append(li);
      });
      ol.hidden = !comOrdem.length;
      caixa.hidden = !contas.length;
      por("carteira-ordem-resumo", !contas.length ? "" :
        "Quem liga definido em " + definidas + " de " + contas.length + " · Qxdonó " + qxdono + " · Qxvend " + rafa +
        (comOrdem.length ? "" : (podeMarcar ? " · Escolha a ordem em cada conta, abaixo." : " · Ordem ainda não definida pelo Qxdonó.")));
    }
    function salvar(conta, quem, ordem, campo) {
      por("com-erro", "Salvando…");
      return pedir("POST", "/api/comercial/carteira-janeiro", { id: conta.id, quem: quem, ordem: ordem }).then(function (j) {
        var marcas = j.marcas || {};
        contas.forEach(function (c) {
          var m = marcas[String(c.id)] || {};
          c.quem = m.quem || null; c.ordem = m.ordem || null;
        });
        filtrar();
        por("com-erro", "Salvo.");
        var volta = lista.querySelector('.conta-quem[data-conta="' + conta.id + '"] select[data-campo="' + campo + '"]');
        if (volta) volta.focus();
      }).catch(function (e) {
        var frase = (e && e.erro) || "Não foi possível salvar. Tente de novo.";
        // relê o que está gravado (o campo volta ao valor salvo) e só então mostra a recusa, que a releitura limparia
        Promise.resolve(atualizar()).then(function () { por("com-erro", frase).dataset.sinal = "erro"; });
      });
    }
    function atualizar() {
      if (carregando) return;
      carregando = true;
      tentar.hidden = true;
      var aviso = por("com-erro", lista.hidden ? "Carregando contas…" : "");
      delete aviso.dataset.sinal;
      return pedir("GET", "/api/comercial/carteira-janeiro").then(function (j) {
        contas = j.contas;
        podeMarcar = !!j.pode_marcar;
        por("carteira-fonte", "Por valor comprado no ERP de " + dataBR(j.inicio) + " a " + dataBR(j.corte) + ".");
        busca.disabled = false;
        filtrar();
        por("com-erro", "");
      }).catch(function (e) {
        contas = [];
        lista.replaceChildren();
        lista.hidden = true;
        busca.disabled = true;
        por("carteira-contagem", "");
        por("com-erro", (e && e.erro) || "Não foi possível carregar as contas.").dataset.sinal = "erro";
        tentar.hidden = false;
      }).finally(function () { carregando = false; });
    }
    busca.addEventListener("input", filtrar);
    tentar.addEventListener("click", atualizar);
    atualizar();
    document.addEventListener("visibilitychange", function () { if (!document.hidden) atualizar(); });
  }

  if (new URLSearchParams(location.search).get("carteira") === "janeiro") {
    abrirCarteira();
    return;
  }
  carregar();
  // voltou para a tela (do WhatsApp, do CRM): os números se atualizam sozinhos
  document.addEventListener("visibilitychange", function () { if (!document.hidden) carregar(); });
})();
