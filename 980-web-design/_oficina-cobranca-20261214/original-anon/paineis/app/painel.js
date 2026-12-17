// Números das telas Hoje e Processos (16/11/2026). Lê /api/painel, que lê o banco com o login da pessoa
// (o banco filtra pela RLS). Todo número sai com a marcação de fonte e quando; o que ainda não existe
// diz de onde vem e de quem depende (lista "O que falta para os números"). Sem script inline.
// 16/11/2026, noite: a tela Hoje se ordena pelo setor de quem abriu (ORDEM) e ganhou ações de um toque:
// "Visto" no que pede atenção e "Entregue" nas entregas do dia (POST /api/marcar), e o resumo de "Ligar hoje".
(function () {
  "use strict";
  var $ = function (id) { return document.getElementById(id); };
  // papel do banco → blocos da tela Hoje, na ordem em que aparecem. O que não está na lista não aparece.
  var ORDEM = {
    vendas: ["ligar", "funil", "atencao", "entregas"],
    financeiro: ["dinheiro", "atencao", "entregas"],
    operacao: ["entregas", "atencao"],
    gestao: ["atencao", "entregas", "dinheiro", "ligar", "funil"],
    dono: ["atencao", "entregas", "dinheiro", "funil"]
  };
  var pedir = window.gsPedir || function (metodo, rota, corpo) {
    return fetch(rota, { method: metodo, credentials: "same-origin", headers: corpo ? { "Content-Type": "application/json" } : {}, body: corpo ? JSON.stringify(corpo) : undefined })
      .then(function (r) { return r.json().catch(function () { return {}; }).then(function (j) { return r.ok ? j : Promise.reject(j); }); });
  };

  function el(tag, classe, texto) { var e = document.createElement(tag); if (classe) e.className = classe; if (texto != null) e.textContent = texto; return e; }
  function por(id, texto) { var e = $(id); if (e) e.textContent = texto; return e; }
  function num(n) { return n == null ? "—" : Number(n).toLocaleString("pt-BR"); }
  function reais(v) {
    v = Number(v || 0);
    if (Math.abs(v) >= 1e6) return "R$ " + (v / 1e6).toLocaleString("pt-BR", { maximumFractionDigits: 1 }) + " mi";
    if (Math.abs(v) >= 1e4) return "R$ " + Math.round(v / 1e3).toLocaleString("pt-BR") + " mil";
    return v.toLocaleString("pt-BR", { style: "currency", currency: "BRL", maximumFractionDigits: 0 });
  }
  function quando(iso) {
    var d = new Date(iso);
    return isNaN(d) ? "" : d.toLocaleDateString("pt-BR", { timeZone: "America/Cuiaba", day: "2-digit", month: "2-digit" }) + " " +
      d.toLocaleTimeString("pt-BR", { timeZone: "America/Cuiaba", hour: "2-digit", minute: "2-digit" });
  }
  function hora(iso) { var d = new Date(iso); return isNaN(d) ? "" : d.toLocaleTimeString("pt-BR", { timeZone: "America/Cuiaba", hour: "2-digit", minute: "2-digit" }); }
  // marcação de fonte: "CRM · lido 16/11 16:15" · velho fica âmbar · sem fonte: "ERP · aguardando arquivo"
  function marcar(id, nome, fonte, semFonte) {
    window.gsMarcarFonte($(id), nome, fonte, semFonte);
  }
  function valor(id, texto, sinal) { var e = por(id, texto); if (e) { if (sinal) e.dataset.sinal = sinal; else delete e.dataset.sinal; } }
  function dizer(texto, sinal) { var a = $("acao-aviso"); if (!a) return; a.textContent = texto || ""; if (sinal) a.dataset.sinal = sinal; else delete a.dataset.sinal; }

  var faltam = [];
  function falta(oque, aviso, dono) { if (aviso) faltam.push({ oque: oque, aviso: aviso, dono: dono }); }
  function desenharFaltam() {
    var lista = $("faltam"); if (!lista) return;
    lista.textContent = "";
    var vistos = Object.create(null);
    faltam.forEach(function (f) {
      if (vistos[f.aviso]) { vistos[f.aviso].querySelector(".item__o-que").textContent += " · " + f.oque; return; }
      var li = el("li", "item"), led = el("i", "led"); led.dataset.sinal = "atencao"; li.appendChild(led);
      var meio = el("div"); meio.appendChild(el("div", "item__o-que", f.oque)); meio.appendChild(el("div", "item__onde", f.aviso));
      li.appendChild(meio); li.appendChild(el("span", "status status--atencao", f.dono || "aguardando"));
      lista.appendChild(li); vistos[f.aviso] = li;
    });
    var caixa = $("faltam-caixa");
    if (!faltam.length && $("et-receber")) lista.append(el("li", "vazio", "Nenhuma observação pendente."));
    if (caixa) caixa.hidden = !lista.childElementCount;
  }

  function semAcesso(idsValor, idsMarca, frase) {
    idsValor.forEach(function (id) { valor(id, "—"); });
    idsMarca.forEach(function (id) { var e = $(id); if (e) { e.textContent = frase; e.dataset.idade = "exemplo"; } });
  }

  // botão de um toque: faz, mostra que está fazendo, e recarrega os números
  function botaoAcao(texto, classe, rotulo, corpo, okFrase) {
    var b = el("button", "botao " + classe, texto); b.type = "button"; b.setAttribute("aria-label", rotulo);
    b.addEventListener("click", function () {
      b.disabled = true; b.setAttribute("aria-busy", "true");
      pedir("POST", "/api/marcar", corpo)
        .then(function () { dizer(okFrase, "ok"); carregar(); })
        .catch(function (j) { dizer((j && j.erro) || "Não foi; tente de novo.", "erro"); b.disabled = false; b.removeAttribute("aria-busy"); });
    });
    return b;
  }

  function pedido(p) {
    if (!$("et-orcamento")) return;
    if (!p.visivel) { semAcesso(["et-orcamento", "et-fechado", "et-producao", "et-saiu", "et-faturado"], ["pedido-marca", "faturado-marca"], "de vendas e da gestão"); return; }
    var e = p.total || p.fonte?.quando ? p.etapas || {} : {};
    valor("et-orcamento", num(e.orcamento)); valor("et-fechado", num(e.fechado)); valor("et-producao", num(e.producao)); valor("et-saiu", num(e.saiu));
    marcar("pedido-marca", "CRM", p.fonte);
    por("pedido-perdido", e.perdido ? num(e.perdido) + " perdido" + (e.perdido > 1 ? "s" : "") : "");
    if (p.aviso) falta("Pedido", p.aviso, p.fonte ? "CRM" : "aguardando");
    for (var etapa of ["orcamento", "fechado"]) {
      var lista = $("funil-" + etapa);
      if (!lista) continue;
      lista.replaceChildren();
      for (var registro of (p.detalhes || {})[etapa] || []) {
        var li = el("li");
        li.append(el("strong", "", registro.oque || "Sem título"),
          el("span", "", registro.quem || "Cliente não vinculado"),
          el("span", "t-nota", [quando(registro.quando), registro.como].filter(Boolean).join(" · ")));
        lista.append(li);
      }
      if (!lista.childElementCount) lista.append(el("li", "t-nota", p.aviso || "Nenhum registro"));
      lista.tabIndex = 0;
    }
    if ($("blocos")?.dataset.papel === "dono") {
      var acoes = p.acoes && Object.entries(p.acoes);
      $("funil-acoes").hidden = false;
      por("funil-acoes-texto", !acoes ? "Falta vincular a responsável ao registro das ações." :
        acoes.length ? acoes.map(([nome, n]) => nome + " · " + num(n)).join(" / ") : "Nenhuma ação confirmada nesta semana.");
    }
    var f = p.faturado || {};
    if ($("et-faturado")) {
      valor("et-faturado", f.n == null ? "—" : num(f.n));
      marcar("faturado-marca", "ERP", f.fonte, "vem do ERP");
      falta("Faturado", f.aviso, "Max · Qxfinz");
    }
  }

  function clientes(c) {
    if (!$("clientes-n")) return;
    var caixa = $("clientes-caixa");
    if (!c.visivel) { if (caixa) caixa.hidden = true; return; }
    if (caixa) caixa.hidden = false;
    por("clientes-n", "Clientes da base do ERP: " + num(c.n_erp));
    var extra = c.n_total > c.n_erp ? " · " + num(c.n_total - c.n_erp) + " abertos direto no CRM" : "";
    por("clientes-onde", "do ERP para o CRM em 13/11, e do CRM para o banco" + extra);
    marcar("clientes-marca", "CRM", c.fonte);
    falta("Clientes", c.aviso, "aguardando");
  }

  function dinheiro(d) {
    var r = d.receber || {}, p = d.pagar || {}, s = d.sem_baixa || {};
    const fonteReceber = r.excluidos_banco?.n ? "ERP · créditos bancários excluídos: " + r.excluidos_banco.n +
      " (" + reais(r.excluidos_banco.total) + ")" : "ERP";
    if ($("dinheiro-semana") && d.visivel) {
      if (d.semana) {
        semana(d);
        resumoDinheiro(d);
      }
    }
    if ($("et-receber")) {
      if (!d.visivel) semAcesso(["et-receber", "et-vencido", "et-pagar", "et-sem-baixa"], ["receber-marca", "vencido-marca", "pagar-marca", "sem-baixa-marca"], "do financeiro e da gestão");
      else {
        const leituraReceber = r.fonte?.quando || r.n != null || r.excluidos_banco?.n;
        const leituraPagar = p.fonte?.quando || p.n != null;
        valor("et-receber", leituraReceber && r.total != null ? reais(r.total) : "—");
        valor("et-vencido", leituraReceber && r.vencido != null ? reais(r.vencido) : "—", r.vencido > 0 ? "erro" : null);
        valor("et-pagar", leituraPagar && p.total != null ? reais(p.total) : "—");
        valor("et-sem-baixa", s.n == null ? "—" : num(s.n), s.n > 0 ? "erro" : null);
        marcar("receber-marca", fonteReceber, r.fonte, "falta o 1º arquivo"); marcar("vencido-marca", "ERP", r.fonte, "falta o 1º arquivo");
        marcar("pagar-marca", "ERP", p.fonte, "falta o 1º arquivo"); marcar("sem-baixa-marca", "extrato", s.fonte, "falta o 1º OFX");
        var et = $("et-vencido"); if (et && et.parentNode) { if (r.vencido > 0) et.parentNode.dataset.sinal = "erro"; else delete et.parentNode.dataset.sinal; }
      }
    }
    if (d.visivel) { falta("A receber", r.aviso, "Max · Qxfinz"); falta("A pagar", p.aviso, "Max · Qxfinz"); if ($("et-receber")) falta("Sem baixa", s.aviso, "Qxfinz"); }
    return d.visivel ? [
      r.n_vencido ? { chave: "receber_vencido", o: num(r.n_vencido) + " a receber vencido" + (r.n_vencido > 1 ? "s" : "") + " · " + reais(r.vencido), onde: "contas a receber do ERP · Qxfinz" } : null,
      p.n_vencido ? { chave: "pagar_vencido", o: num(p.n_vencido) + " conta" + (p.n_vencido > 1 ? "s" : "") + " a pagar vencida" + (p.n_vencido > 1 ? "s" : "") + " · " + reais(p.vencido), onde: "contas a pagar do ERP · Qxfinz" } : null
    ] : [];
  }

  function entregas(e, pode) {
    var programar = $("entregas-programar");
    if (programar && window.gsEu) window.gsEu.then(function (eu) {
      programar.hidden = !eu.pode.programar;
    }).catch(function () {});
    if ($("kpi-entregar")) {
      if (!e.visivel) semAcesso(["kpi-entregar", "kpi-atrasadas"], ["kpi-entregar-marca", "kpi-atrasadas-marca"], "planilha · fora do seu acesso");
      else {
        var tem = e.fonte?.quando || e.a_entregar || e.marcadas;
        valor("kpi-entregar", tem ? num(e.a_entregar) : "—"); marcar("kpi-entregar-marca", "planilha", e.fonte, "leitura a ligar");
        valor("kpi-atrasadas", tem ? num(e.atrasadas) : "—", e.atrasadas > 0 ? "erro" : null); marcar("kpi-atrasadas-marca", "planilha", e.fonte, "leitura a ligar");
      }
    }
    var lista = $("entregas-dia");
    if (lista && e.visivel) {
      lista.textContent = "";
      (e.do_dia || []).forEach(function (x) {
        var feita = x.entregue;
        var li = el("li", "item"), led = el("i", "led"); led.dataset.sinal = feita ? "ok" : "info"; li.appendChild(led);
        var meio = el("div", "entrega-resumo");
        meio.appendChild(el("div", "item__o-que", x.cliente));
        meio.appendChild(el("div", "item__onde", x.produto || (x.quantidade == null ? "sem produto na planilha" : "")));
        meio.appendChild(el("span", "entrega-quantidade", x.quantidade == null ? "" : num(x.quantidade)));
        li.appendChild(meio);
        var lado = el("div", "item__acoes");
        lado.appendChild(el("span", "status status--" + (feita ? "ok" : "info"), feita ? "entregue · " + feita.por + " " + hora(feita.quando) : "hoje"));
        if (pode.entregue && x.chave) {
          lado.appendChild(feita
            ? botaoAcao("Desfazer", "botao--fantasma", "Desfazer entregue de " + x.cliente, { tipo: "entregue", chave: x.chave, desfazer: true }, "Marca desfeita.")
            : botaoAcao("Entregue", "", "Marcar entregue: " + x.cliente, { tipo: "entregue", chave: x.chave }, "Marcado como entregue."));
        }
        li.appendChild(lado); lista.appendChild(li);
      });
      if (!(e.do_dia || []).length && !e.fonte && !e.aviso)
        lista.appendChild(el("li", "vazio", "nada programado"));
      else if (!(e.do_dia || []).length)
        lista.appendChild(el("li", "vazio", e.fonte ? "Nenhuma entrega marcada para hoje na planilha." : "Sem histórico suficiente: a leitura da planilha de entregas ainda não está ligada (veja \"O que falta para os números\")."));
    }
    var programadas = $("entregas-programadas");
    if (programadas && e.visivel) {
      programadas.replaceChildren();
      for (var x of e.programadas || []) {
        var carga = el("li", "entregas-linha");
        carga.append(el("strong", "", x.cliente), el("span", "", [diaBr(x.data_prevista), x.quantidade, x.produto].filter(v => v != null && v !== "").join(" · ")),
          window.gsLinkLocalizacao(x.localizacao) || el("span", "t-nota", "Localização indisponível"));
        programadas.append(carga);
      }
      if (!programadas.childElementCount) programadas.append(el("li", "vazio", "Nenhuma entrega programada nos próximos sete dias."));
    }
    if (e.visivel && ($("kpi-entregar") || lista)) falta("Entregas", e.aviso, "Qxdonó · Qxconsu");
    return e.visivel && e.atrasadas ? [{ chave: "entregas_atrasadas", o: num(e.atrasadas) + " entrega" + (e.atrasadas > 1 ? "s" : "") + " atrasada" + (e.atrasadas > 1 ? "s" : ""), onde: "planilha de entregas · Reginaldo" }] : [];
  }

  function atencao(itens, vistos, pode) {
    var lista = $("atencao"); if (!lista) return;
    itens = itens.filter(Boolean).sort(function (a, b) { return (vistos[a.chave] ? 1 : 0) - (vistos[b.chave] ? 1 : 0); });
    lista.textContent = "";
    itens.forEach(function (x) {
      var v = vistos[x.chave];
      var li = el("li", "item"), led = el("i", "led"); led.dataset.sinal = v ? "info" : "erro"; li.appendChild(led);
      var meio = el("div"); meio.appendChild(el("div", "item__o-que", x.o)); meio.appendChild(el("div", "item__onde", x.onde));
      li.appendChild(meio);
      var lado = el("div", "item__acoes");
      lado.appendChild(el("span", "status status--" + (v ? "info" : "erro"), v ? "visto · " + v.por + " " + hora(v.quando) : "atenção"));
      if (pode.visto) lado.appendChild(v
        ? botaoAcao("Desmarcar", "botao--fantasma", "Desmarcar visto: " + x.o, { tipo: "visto", chave: x.chave, desfazer: true }, "Desmarcado.")
        : botaoAcao("Visto", "", "Marcar visto: " + x.o, { tipo: "visto", chave: x.chave }, "Marcado como visto. Os outros veem quem viu."));
      li.appendChild(lado); lista.appendChild(li);
    });
    if (!itens.length) lista.appendChild(el("li", "vazio", faltam.length
      ? "Nada vencido ou atrasado no que já chegou ao banco. O que ainda não chegou está em \"O que falta para os números\"."
      : "Nada vencido ou atrasado."));
  }

  function ligar(l) {
    if (!$("ligar-total")) return;
    if (l.erro) { por("ligar-feitos", "—"); por("ligar-total", "—"); por("ligar-proximo", l.erro); return; }
    por("ligar-feitos", num(l.feitos)); por("ligar-total", num(l.n));
    var pct = l.n ? Math.round(20 * l.feitos / l.n) * 5 : 0;
    var barra = $("ligar-barra"); if (barra) barra.dataset.larg = String(pct);
    por("ligar-proximo", l.n && l.feitos >= l.n ? "Lista de hoje feita" + (l.orcamentos ? ": " + num(l.orcamentos) + " orçamento" + (l.orcamentos > 1 ? "s" : "") + " aberto" + (l.orcamentos > 1 ? "s" : "") + "." : ".")
      : l.proximo ? "Próximo: " + l.proximo + " · parado há " + l.proximo_parado : "Ninguém na lista hoje.");
    marcar("ligar-marca", "base do ERP no CRM", l.fonte);
  }

  // A ordem e as visões de Hoje respeitam os blocos do perfil.
  function arrumar(j) {
    var caixa = $("blocos"); if (!caixa) return;
    caixa.dataset.papel = j.papel;
    var ordem = (ORDEM[j.papel] || ["atencao", "entregas"]).slice();
    if (j.dinheiro && j.dinheiro.visivel && ordem.indexOf("dinheiro") < 0) ordem.push("dinheiro");
    ordem.forEach(function (b) { var s = caixa.querySelector('[data-bloco="' + b + '"]'); if (s) { s.hidden = false; caixa.appendChild(s); } });
    Array.prototype.forEach.call(caixa.querySelectorAll("[data-bloco]"), function (s) { if (ordem.indexOf(s.dataset.bloco) < 0) s.remove(); });
    if (j.papel === "dono") {
      por("funil-titulo", "Funil de orçamento da Rafa");
      $("hoje-modo-caixa").hidden = false;
      var seletor = $("hoje-modo");
      function mostrarModo() {
        var completo = seletor.value === "completo";
        $("dinheiro-resumo").hidden = completo;
        $("dinheiro-semana").hidden = !completo;
        for (var id of ["funil-orcamento", "funil-fechado"]) $(id).hidden = !completo;
        var dinheiro = caixa.querySelector('[data-bloco="dinheiro"]');
        if (completo) caixa.prepend(dinheiro);
        else caixa.insertBefore(dinheiro, caixa.querySelector('[data-bloco="funil"]'));
      }
      seletor.addEventListener("change", mostrarModo);
      mostrarModo();
    }
    if (j.papel === "operacao") {
      caixa.classList.add("blocos-operacao");
      const medida = $("kpi-entregar").closest(".kpi");
      medida.classList.add("medida");
      $("hoje-titulo").closest(".destaque").append(medida);
      caixa.querySelector('[data-bloco="atencao"]').prepend($("kpi-atrasadas").closest(".kpis"));
    }
    var acao = $("hoje-acao");
    if (acao && j.papel === "vendas") { acao.hidden = false; acao.href = "/ligar"; acao.textContent = "Abrir Ligar hoje"; }
    else if (acao && window.gsEu) window.gsEu.then(function (eu) { acao.hidden = !(eu.pode || {}).importar; }).catch(function () {});
  }

  var DIAS = ["Segunda", "Terça", "Quarta", "Quinta", "Sexta", "Sábado", "Domingo"];
  function dinheiroExato(v) { return Number(v ?? 0).toLocaleString("pt-BR", { style: "currency", currency: "BRL" }); }
  function diaBr(iso) { return iso ? iso.slice(8, 10) + "/" + iso.slice(5, 7) : ""; }
  function valorDaSemana(dado, dia) {
    if (dado.n == null || dado.dias == null || dado.dias[dia] === null) return null;
    return Number(dado.dias[dia] ?? 0);
  }
  function resumoDinheiro(dinheiro) {
    const lista = $("dinheiro-resumo");
    if (!lista) return;
    const sentidos = [["receber", "A receber"], ["pagar", "A pagar"]];
    lista.replaceChildren(...sentidos.map(([sentido, nome]) => {
      const dado = dinheiro[sentido];
      const linha = el("li", "ui-dado");
      const valores = dinheiro.semana.map(dia => valorDaSemana(dado, dia));
      const total = valores.length && valores.every(Number.isFinite) ? valores.reduce((soma, valor) => soma + valor, 0) : null;
      const fonte = el("small", "marcacao");
      fonte.id = "resumo-" + sentido + "-marca";
      linha.append(el("span", "", nome), el("strong", "num", total == null ? "—" : dinheiroExato(total)), fonte);
      return linha;
    }));
    for (const [sentido] of sentidos) marcar("resumo-" + sentido + "-marca", "ERP", dinheiro[sentido].fonte);
  }

  function semana(d) {
    var tabela = el("table");
    tabela.setAttribute("aria-label", "Dinheiro da semana");
    var cab = tabela.createTHead().insertRow(), tipo = el("th", "", "Contas");
    tipo.scope = "col"; cab.append(tipo);
    d.semana.forEach(function (dia, i) {
      var th = el("th", "num", DIAS[i]);
      th.scope = "col"; th.append(el("small", "", diaBr(dia))); cab.append(th);
    });
    var corpo = tabela.createTBody();
    for (var [sentido, nome] of [["receber", "A receber"], ["pagar", "A pagar"]]) {
      var r = d[sentido], tr = corpo.insertRow(), th = el("th", "", nome), fonte = el("small", "marcacao");
      th.scope = "row";
      fonte.id = "kpi-" + sentido + "-marca"; th.append(fonte); tr.append(th);
      for (var dia of d.semana) {
        var td = tr.insertCell(), valor = valorDaSemana(r, dia);
        td.className = "num"; td.textContent = Number.isFinite(valor) ? dinheiroExato(valor) : "—";
      }
    }
    $("dinheiro-semana").tabIndex = 0;
    $("dinheiro-semana").setAttribute("aria-label", "Valores por dia da semana");
    $("dinheiro-semana").setAttribute("role", "region");
    $("dinheiro-semana").replaceChildren(tabela);
    for (var sentido of ["receber", "pagar"]) marcar("kpi-" + sentido + "-marca", "ERP", d[sentido].fonte, "falta o 1º arquivo");
    var excluidos = d.receber.excluidos_semana;
    if (excluidos?.n) $("dinheiro-semana").append(el("p", "t-nota",
      "Créditos bancários excluídos nesta semana · " + num(excluidos.n) + " (" + dinheiroExato(excluidos.total) + ")"));
  }

  function desenharCalendario(j) {
    var inicio = new Date(j.mes + "-01T00:00:00Z"), mes = inicio.getUTCMonth();
    var qtd = new Date(Date.UTC(inicio.getUTCFullYear(), mes + 1, 0)).getUTCDate();
    var antes = (inicio.getUTCDay() + 6) % 7;
    var seccoes = [["receber", "A receber"], ["pagar", "A pagar"]].map(function ([sentido, nome]) {
      var bloco = el("div", "area-tabela calendario-tabela");
      var tabela = el("table");
      var excluidos = j[sentido].excluidos_banco;
      tabela.createCaption().textContent = nome + (excluidos?.n ?
        " · créditos bancários excluídos: " + num(excluidos.n) + " (" + dinheiroExato(excluidos.total) + ")" : "");
      var cab = tabela.createTHead().insertRow();
      for (var dia of DIAS) { var th = el("th", "", dia.slice(0, 3)); th.scope = "col"; cab.append(th); }
      var corpo = tabela.createTBody();
      for (var i = 0; i < Math.ceil((qtd + antes) / 7); i++) {
        var linha = corpo.insertRow();
        for (var coluna = 0; coluna < 7; coluna++) {
          var numero = i * 7 + coluna + 1 - antes, celula = linha.insertCell();
          if (numero < 1 || numero > qtd) continue;
          var iso = j.mes + "-" + String(numero).padStart(2, "0");
          var serie = j[sentido];
          celula.append(el("small", "", numero), el("strong", "", serie.n || serie.excluidos_banco?.n || serie.fonte?.quando ? dinheiroExato(serie.dias[iso]) : "—"));
        }
      }
      bloco.tabIndex = 0;
      bloco.setAttribute("role", "region"); bloco.setAttribute("aria-label", nome + " por semana");
      bloco.append(tabela);
      return bloco;
    });
    $("calendario-grade").replaceChildren(...seccoes);
  }

  var veio = 0;
  async function abrirCalendario() {
    var mes = $("calendario-mes").value;
    if (!$("calendario").open || !mes) return;
    var pedido = ++veio, status = $("calendario-status");
    $("calendario-grade").replaceChildren();
    status.textContent = "Carregando…";
    try {
      var dados = await pedir("GET", "/api/painel/calendario?mes=" + encodeURIComponent(mes));
      if (pedido !== veio) return;
      desenharCalendario(dados);
      status.textContent = "";
    } catch (erro) {
      if (pedido === veio) status.textContent = erro.erro || "O calendário não carregou. Feche e abra para tentar de novo.";
    }
  }
  $("calendario")?.addEventListener("toggle", abrirCalendario);
  $("calendario-mes")?.addEventListener("change", abrirCalendario);

  var arrumado = false;
  function carregar() {
    faltam = [];
    return pedir("GET", "/api/painel?tela=" + ($("blocos") ? "hoje" : "processos"))
      .then(function (j) {
        var d = new Date(j.hoje + "T12:00:00");
        var m = $("hoje-marca"); if (m) m.textContent = d.toLocaleDateString("pt-BR", { weekday: "long", day: "2-digit", month: "2-digit" });
        if (!arrumado) { arrumar(j); arrumado = true; }
        var pode = j.pode || {};
        pedido(j.pedido || {}); clientes(j.clientes || {}); ligar(j.ligar || {});
        var a = dinheiro(j.dinheiro || {}).concat(entregas(j.entregas || {}, pode));
        for (var nota of j.observacoes || []) falta(nota.oque, nota.aviso, nota.dono);
        desenharFaltam(); atencao(a, j.vistos || {}, pode);
        var mes = $("calendario-mes");
        if (mes && !mes.value) mes.value = j.hoje.slice(0, 7);
        var e = $("painel-erro"); if (e) e.textContent = "";
      })
      .catch(function (j) {
        var e = $("painel-erro"); if (e) { e.textContent = (j && j.erro) || "os números não carregaram; recarregue a tela"; e.dataset.sinal = "erro"; }
      });
  }
  carregar();
  // voltou para a tela (do WhatsApp, de outra aba): os números se atualizam sozinhos
  document.addEventListener("visibilitychange", function () { if (!document.hidden) carregar(); });
})();
