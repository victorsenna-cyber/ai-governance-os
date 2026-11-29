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
  function hora(iso) { var d = new Date(iso); return isNaN(d) ? "" : d.toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" }); }
  function quando(iso) { var d = new Date(iso); return isNaN(d) ? "" : d.toLocaleDateString("pt-BR", { day: "2-digit", month: "2-digit" }) + " " + hora(iso); }
  function ico(caminho) {
    var s = document.createElementNS("http://www.w3.org/2000/svg", "svg"); s.setAttribute("class", "ico"); s.setAttribute("viewBox", "0 0 24 24"); s.setAttribute("aria-hidden", "true");
    var p = document.createElementNS("http://www.w3.org/2000/svg", "path"); p.setAttribute("d", caminho); s.appendChild(p); return s;
  }
  var FONE = "M21 16.4v2.9a1.9 1.9 0 0 1-2.1 1.9 18.8 18.8 0 0 1-8.2-2.9 18.5 18.5 0 0 1-5.7-5.7A18.8 18.8 0 0 1 2.1 4.4 1.9 1.9 0 0 1 4 2.3h2.9a1.9 1.9 0 0 1 1.9 1.6c.1.9.4 1.8.7 2.7a1.9 1.9 0 0 1-.4 2L7.9 9.8a15.2 15.2 0 0 0 5.7 5.7l1.2-1.2a1.9 1.9 0 0 1 2-.4c.9.3 1.8.6 2.7.7a1.9 1.9 0 0 1 1.6 1.9z";
  var BALAO = "M20.5 11.6a8.4 8.4 0 0 1-12.4 7.4L3.5 20.5l1.5-4.4a8.4 8.4 0 1 1 15.5-4.5z";

  function enviar(corpo, botao, frase, link) {
    botao.disabled = true; botao.setAttribute("aria-busy", "true");
    pedir("POST", "/api/ligar", corpo)
      .then(function () { dizer(frase, "ok", link); carregar(); })
      .catch(function (j) { dizer((j && j.erro) || "Não foi; tente de novo.", "erro"); botao.disabled = false; botao.removeAttribute("aria-busy"); });
  }

  function onde(c) {
    var partes = [];
    if (c.cidade) partes.push(c.cidade);
    partes.push("parado há " + c.parado);
    if (c.compras) partes.push(c.compras + (c.compras > 1 ? " compras" : " compra") + (c.ultima ? ", a última em " + c.ultima : ""));
    return partes.join(" · ");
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
    li.appendChild(contato);
    if (estado.podeRegistrar) {
      var grupo = el("div", "ligar__resultado"); grupo.setAttribute("role", "group"); grupo.setAttribute("aria-label", "Como foi com " + c.nome);
      grupo.appendChild(el("span", "t-rotulo ligar__como", "Como foi"));
      ORDEM.forEach(function (k) {
        var b = el("button", "botao ligar__opcao", estado.resultados[k] || k); b.type = "button"; b.dataset.resultado = k;
        b.addEventListener("click", function () {
          enviar({ cliente_id: c.id, resultado: k }, b,
            k === "orcamento" ? c.nome + ": orçamento aberto. Abra no CRM e crie o cartão no funil." : c.nome + ": " + (estado.resultados[k] || k).toLowerCase() + ".",
            k === "orcamento" && c.crm ? ["Abrir no CRM", c.crm] : null);
        });
        grupo.appendChild(b);
      });
      li.appendChild(grupo);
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
    if (c.resultado === "orcamento" && c.crm) {
      var crm = el("a", "botao", "Abrir no CRM"); crm.href = c.crm; crm.target = "_blank"; crm.rel = "noopener"; lado.appendChild(crm);
    }
    if (estado.podeRegistrar) {
      var d = el("button", "botao botao--fantasma", "Desfazer"); d.type = "button"; d.setAttribute("aria-label", "Desfazer o registro de " + c.nome);
      d.addEventListener("click", function () { enviar({ cliente_id: c.id, desfazer: true }, d, "Desfeito: " + c.nome + " voltou para a lista."); });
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
    var f = $("fonte"); delete f.dataset.idade;
    if (j.fonte && j.fonte.quando) f.textContent = "base do ERP no CRM · lido " + quando(j.fonte.quando);
    else { f.textContent = "base do ERP no CRM · aguardando leitura"; f.dataset.idade = "exemplo"; }
    var ul = $("pendentes"); ul.textContent = "";
    pend.forEach(function (c) { ul.appendChild(pendente(c)); });
    if (!pend.length) ul.appendChild(el("li", "vazio", itens.length ? "Lista de hoje feita. Amanhã entram os próximos." :
      "Ninguém para procurar hoje: a base do CRM ainda não trouxe a última compra e o telefone dos clientes."));
    $("pend-nota").textContent = pend.length ? pend.length + " por fazer" : "";
    var uf = $("feitos-lista"); uf.textContent = "";
    feitos.forEach(function (c) { uf.appendChild(feito(c)); });
    $("feitos-caixa").hidden = !feitos.length;
  }

  function carregar() {
    return pedir("GET", "/api/ligar").then(desenhar).catch(function (j) {
      var ul = $("pendentes"); ul.textContent = "";
      ul.appendChild(el("li", "vazio", (j && j.erro) || "A lista não carregou; recarregue a tela."));
    });
  }
  carregar();
  document.addEventListener("visibilitychange", function () { if (!document.hidden) carregar(); });
})();
