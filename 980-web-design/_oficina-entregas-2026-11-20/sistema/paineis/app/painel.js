// Números das telas Hoje e Processos (16/11/2026). Lê /api/painel, que lê o banco com o login da pessoa
// (o banco filtra pela RLS). Todo número sai com a marcação de fonte e quando; o que ainda não existe
// diz de onde vem e de quem depende (lista "O que falta para os números"). Sem script inline.
// 16/11/2026, noite: a tela Hoje se ordena pelo setor de quem abriu (ORDEM) e ganhou ações de um toque:
// "Visto" no que pede atenção e "Entregue" nas entregas do dia (POST /api/marcar), e o resumo de "Ligar hoje".
(function () {
  "use strict";
  var $ = function (id) { return document.getElementById(id); };
  var VELHO_H = 26;
  // papel do banco → blocos da tela Hoje, na ordem em que aparecem. O que não está na lista não aparece.
  var ORDEM = {
    vendas: ["ligar", "funil", "atencao", "entregas"],
    financeiro: ["dinheiro", "atencao", "entregas"],
    operacao: ["entregas", "atencao"],
    gestao: ["atencao", "entregas", "dinheiro", "ligar", "funil"],
    dono: ["atencao", "dinheiro", "ligar", "funil", "entregas"]
  };
  var FRASE = {
    vendas: ["Seu dia de vendas", "Primeiro a lista de quem ligar, depois o funil. Quem fala com o cliente é você; o sistema guarda o que deu."],
    financeiro: ["Seu dia no financeiro", "O que entra e o que sai em 7 dias e o que pede atenção. Cada número diz de onde veio."],
    operacao: ["Seu dia na operação", "As entregas de hoje e as atrasadas. Toque em \"Entregue\" quando a carga sair."],
    gestao: null, dono: null
  };
  var pedir = window.gsPedir || function (metodo, rota, corpo) {
    return fetch(rota, { method: metodo, credentials: "same-origin", headers: corpo ? { "Content-Type": "application/json" } : {}, body: corpo ? JSON.stringify(corpo) : undefined })
      .then(function (r) { return r.json().catch(function () { return {}; }).then(function (j) { return r.ok ? j : Promise.reject(j); }); });
  };

  function el(tag, classe, texto) { var e = document.createElement(tag); if (classe) e.className = classe; if (texto != null) e.textContent = texto; return e; }
  function por(id, texto) { var e = $(id); if (e) e.textContent = texto; return e; }
  function num(n) { return Number(n || 0).toLocaleString("pt-BR"); }
  function reais(v) {
    v = Number(v || 0);
    if (Math.abs(v) >= 1e6) return "R$ " + (v / 1e6).toLocaleString("pt-BR", { maximumFractionDigits: 1 }) + " mi";
    if (Math.abs(v) >= 1e4) return "R$ " + Math.round(v / 1e3).toLocaleString("pt-BR") + " mil";
    return v.toLocaleString("pt-BR", { style: "currency", currency: "BRL", maximumFractionDigits: 0 });
  }
  function quando(iso) {
    var d = new Date(iso);
    return isNaN(d) ? "" : d.toLocaleDateString("pt-BR", { day: "2-digit", month: "2-digit" }) + " " +
      d.toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" });
  }
  function hora(iso) { var d = new Date(iso); return isNaN(d) ? "" : d.toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" }); }
  // marcação de fonte: "CRM · lido 16/11 16:15" · velho fica âmbar · sem fonte: "ERP · aguardando arquivo"
  function marcar(id, nome, fonte, semFonte) {
    var e = $(id); if (!e) return;
    delete e.dataset.idade;
    if (fonte && fonte.quando) {
      e.textContent = nome + " · lido " + quando(fonte.quando) + (fonte.status === "erro" ? " · última leitura falhou" : "");
      if (fonte.status === "erro" || (Date.now() - new Date(fonte.quando)) / 36e5 > VELHO_H) e.dataset.idade = "velho";
    } else {
      e.textContent = nome + " · " + (semFonte || "aguardando");
      e.dataset.idade = "exemplo";
    }
  }
  function valor(id, texto, sinal) { var e = por(id, texto); if (e) { if (sinal) e.dataset.sinal = sinal; else delete e.dataset.sinal; } }
  function dizer(texto, sinal) { var a = $("acao-aviso"); if (!a) return; a.textContent = texto || ""; if (sinal) a.dataset.sinal = sinal; else delete a.dataset.sinal; }

  var faltam = [];
  function falta(oque, aviso, dono) { if (aviso) faltam.push({ oque: oque, aviso: aviso, dono: dono }); }
  function desenharFaltam() {
    var lista = $("faltam"); if (!lista) return;
    lista.textContent = "";
    var vistos = {};
    faltam.forEach(function (f) {
      if (vistos[f.aviso]) { vistos[f.aviso].querySelector(".item__o-que").textContent += " · " + f.oque; return; }
      var li = el("li", "item"), led = el("i", "led"); led.dataset.sinal = "atencao"; li.appendChild(led);
      var meio = el("div"); meio.appendChild(el("div", "item__o-que", f.oque)); meio.appendChild(el("div", "item__onde", f.aviso));
      li.appendChild(meio); li.appendChild(el("span", "status status--atencao", f.dono || "aguardando"));
      lista.appendChild(li); vistos[f.aviso] = li;
    });
    var caixa = $("faltam-caixa"); if (caixa) caixa.hidden = !faltam.length;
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
    var e = p.etapas || {};
    valor("et-orcamento", num(e.orcamento)); valor("et-fechado", num(e.fechado)); valor("et-producao", num(e.producao)); valor("et-saiu", num(e.saiu));
    marcar("pedido-marca", "CRM", p.fonte);
    por("pedido-perdido", e.perdido ? num(e.perdido) + " perdido" + (e.perdido > 1 ? "s" : "") : "");
    if (p.aviso) falta("Pedido", p.aviso, p.fonte ? "CRM" : "aguardando");
    var f = p.faturado || {};
    if ($("et-faturado")) {
      valor("et-faturado", f.n == null ? "—" : num(f.n));
      marcar("faturado-marca", "ERP", f.fonte, "vem do ERP");
      falta("Faturado", f.aviso, "Max · Pessoadx");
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
    if ($("kpi-receber")) {
      if (!d.visivel) semAcesso(["kpi-receber", "kpi-pagar"], ["kpi-receber-marca", "kpi-pagar-marca"], "ERP · financeiro e gestão");
      else {
        valor("kpi-receber", r.fonte || r.n ? reais(r.em7) : "—"); marcar("kpi-receber-marca", "ERP", r.fonte, "falta o 1º arquivo");
        valor("kpi-pagar", p.fonte || p.n ? reais(p.em7) : "—"); marcar("kpi-pagar-marca", "ERP", p.fonte, "falta o 1º arquivo");
      }
    }
    if ($("et-receber")) {
      if (!d.visivel) semAcesso(["et-receber", "et-vencido", "et-pagar", "et-sem-baixa"], ["receber-marca", "vencido-marca", "pagar-marca", "sem-baixa-marca"], "do financeiro e da gestão");
      else {
        valor("et-receber", r.fonte || r.n ? reais(r.total) : "—");
        valor("et-vencido", r.fonte || r.n ? reais(r.vencido) : "—", r.vencido > 0 ? "erro" : null);
        valor("et-pagar", p.fonte || p.n ? reais(p.total) : "—");
        valor("et-sem-baixa", s.n == null ? "—" : num(s.n), s.n > 0 ? "erro" : null);
        marcar("receber-marca", "ERP", r.fonte, "falta o 1º arquivo"); marcar("vencido-marca", "ERP", r.fonte, "falta o 1º arquivo");
        marcar("pagar-marca", "ERP", p.fonte, "falta o 1º arquivo"); marcar("sem-baixa-marca", "extrato", s.fonte, "falta o 1º OFX");
        var et = $("et-vencido"); if (et && et.parentNode) { if (r.vencido > 0) et.parentNode.dataset.sinal = "erro"; else delete et.parentNode.dataset.sinal; }
      }
    }
    if (d.visivel) { falta("A receber", r.aviso, "Max · Pessoadx"); falta("A pagar", p.aviso, "Max · Pessoadx"); if ($("et-sem-baixa")) falta("Sem baixa", s.aviso, "Pessoadx"); }
    return d.visivel ? [
      r.n_vencido ? { chave: "receber_vencido", o: num(r.n_vencido) + " a receber vencido" + (r.n_vencido > 1 ? "s" : "") + " · " + reais(r.vencido), onde: "contas a receber do ERP · Pessoadx" } : null,
      p.n_vencido ? { chave: "pagar_vencido", o: num(p.n_vencido) + " conta" + (p.n_vencido > 1 ? "s" : "") + " a pagar vencida" + (p.n_vencido > 1 ? "s" : "") + " · " + reais(p.vencido), onde: "contas a pagar do ERP · Pessoadx" } : null
    ] : [];
  }

  function entregas(e, pode) {
    var programar = $("entregas-programar");
    if (programar && window.gsEu) window.gsEu.then(function (eu) {
      programar.hidden = eu.nivel === "leitura" || !["dono", "gestao", "vendas"].includes(eu.papel);
    }).catch(function () {});
    if ($("kpi-entregar")) {
      if (!e.visivel) semAcesso(["kpi-entregar", "kpi-atrasadas"], ["kpi-entregar-marca", "kpi-atrasadas-marca"], "planilha · fora do seu acesso");
      else {
        var tem = e.fonte || e.a_entregar || e.marcadas;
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
        var meio = el("div"); meio.appendChild(el("div", "item__o-que", x.cliente));
        meio.appendChild(el("div", "item__onde", [x.produto, x.quantidade != null ? num(x.quantidade) : ""].filter(Boolean).join(" · ") || "sem produto na planilha"));
        li.appendChild(meio);
        var lado = el("div", "item__acoes");
        lado.appendChild(el("span", "status status--" + (feita ? "ok" : "info"), feita ? "entregue · " + feita.por + " " + hora(feita.quando) : "hoje"));
        if (pode.entregue) {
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
    if (e.visivel && ($("kpi-entregar") || lista)) falta("Entregas", e.aviso, "Donox · Continuum");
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

  // a tela Hoje: quais blocos, em que ordem, e a frase de cima, pelo papel de quem abriu
  function arrumar(j) {
    var caixa = $("blocos"); if (!caixa) return;
    var ordem = ORDEM[j.papel] || ["atencao", "entregas"];
    ordem.forEach(function (b) { var s = caixa.querySelector('[data-bloco="' + b + '"]'); if (s) { s.hidden = false; caixa.appendChild(s); } });
    Array.prototype.forEach.call(caixa.querySelectorAll("[data-bloco]"), function (s) { if (ordem.indexOf(s.dataset.bloco) < 0) s.remove(); });
    var f = FRASE[j.papel];
    if (f) { por("hoje-titulo", f[0]); por("hoje-frase", f[1]); }
    var acao = $("hoje-acao");
    if (acao && j.papel === "vendas") { acao.href = "/ligar"; acao.textContent = "Abrir Ligar hoje"; }
    else if (acao && window.gsEu) window.gsEu.then(function (eu) { if (!(eu.pode || {}).importar) acao.hidden = true; }).catch(function () {});
  }

  var arrumado = false;
  function carregar() {
    faltam = [];
    return pedir("GET", "/api/painel")
      .then(function (j) {
        var d = new Date(j.hoje + "T12:00:00");
        var m = $("hoje-marca"); if (m) { m.dataset.base = m.dataset.base || m.textContent; m.textContent = m.dataset.base + " · " + d.toLocaleDateString("pt-BR", { weekday: "long", day: "2-digit", month: "2-digit" }); }
        if (!arrumado) { arrumar(j); arrumado = true; }
        var pode = j.pode || {};
        pedido(j.pedido || {}); clientes(j.clientes || {}); ligar(j.ligar || {});
        var a = dinheiro(j.dinheiro || {}).concat(entregas(j.entregas || {}, pode));
        desenharFaltam(); atencao(a, j.vistos || {}, pode);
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
