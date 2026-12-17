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

  const leituraEmCuiaba = new Intl.DateTimeFormat("pt-BR", {
    timeZone: "America/Cuiaba", day: "2-digit", month: "2-digit",
    hour: "2-digit", minute: "2-digit", hourCycle: "h23"
  });

  window.gsMarcarFonte = function (elemento, nome, fonte, semLeitura = "aguardando") {
    if (!elemento) return;
    const lidoEm = new Date(fonte?.quando || "");
    const leu = Number.isFinite(lidoEm.getTime());
    const erro = fonte?.status === "erro";
    const limiteHoras = nome.includes("CRM") ? 0.5 : 26;
    const velha = leu && Date.now() - lidoEm.getTime() > limiteHoras * 36e5;
    const leitura = leu ? "lido " + leituraEmCuiaba.format(lidoEm).replace(/,\s*/, "\u00a0") : (semLeitura || "aguardando");
    elemento.classList.add("marcacao");
    elemento.textContent = nome + " · " + leitura + (erro ? " · última leitura falhou" : "");
    delete elemento.dataset.idade;
    if (erro || velha) elemento.dataset.idade = "velho";
    else if (!leu) elemento.dataset.idade = "exemplo";
  };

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

  // A agenda e Hoje compartilham o link. Trate também localizações antigas vindas da planilha.
  window.gsLinkLocalizacao = function (valor) {
    const local = String(valor || "").trim();
    if (!local) return null;
    let href;
    if (/^[a-z][a-z0-9+.-]*:|^[/\\]|^(?:www\.|(?:maps\.)?google\.|waze\.|maps\.app\.goo\.gl)/i.test(local)) {
      try {
        const url = new URL(local);
        const hosts = ["maps.google.com", "maps.google.com.br", "maps.app.goo.gl", "goo.gl", "google.com",
          "www.google.com", "google.com.br", "www.google.com.br", "waze.com", "www.waze.com"];
        const mapa = ["waze.com", "www.waze.com"].includes(url.hostname)
          ? /^\/ul(\/|$)/.test(url.pathname)
          : /^\/maps(\/|$)/.test(url.pathname)
            || (["maps.google.com", "maps.google.com.br"].includes(url.hostname) && url.pathname === "/")
            || (url.hostname === "maps.app.goo.gl" && url.pathname.length > 1);
        if (!/^https:\/\//i.test(local) || /[\s\\]/.test(local) || url.port || url.username || url.password ||
            !hosts.includes(url.hostname) || !mapa) return null;
        href = url.href;
      } catch (_) { return null; }
    } else {
      href = "https://www.google.com/maps/search/?api=1&query=" + encodeURIComponent(local);
    }
    const link = document.createElement("a");
    link.href = href;
    link.target = "_blank";
    link.rel = "noopener noreferrer";
    link.textContent = "Abrir localização no mapa";
    link.className = "link-mapa";
    return link;
  };

  // O diálogo permanece no formulário de origem. Esc, foco contido e fundo inerte são nativos.
  let sequencia = 0;
  window.gsDetalhe = function (acionador, titulo, conteudo) {
    const painel = document.createElement("dialog");
    painel.className = "detalhe";
    const cab = document.createElement("header");
    const nome = document.createElement("h2");
    nome.id = "detalhe-" + (++sequencia);
    nome.className = "t-secao";
    nome.textContent = titulo;
    painel.setAttribute("aria-labelledby", nome.id);
    const fechar = document.createElement("button");
    fechar.type = "button";
    fechar.className = "fechar";
    fechar.setAttribute("aria-label", "Fechar");
    fechar.onclick = () => painel.close();
    cab.append(nome, fechar);
    painel.append(cab, conteudo);
    acionador.after(painel);
    acionador.setAttribute("aria-haspopup", "dialog");
    acionador.addEventListener("click", () => painel.showModal());
    painel.addEventListener("close", () => {
      if (acionador.isConnected && !document.querySelector("dialog[open]")) acionador.focus();
    });
    return painel;
  };

  function montarMenu(nav, eu) {
    const criar = (tag, texto) => Object.assign(document.createElement(tag), {textContent: texto});
    const links = [...nav.querySelectorAll("a")].filter(a => !a.hidden);
    if (location.pathname !== "/mais") links.find(a => a.pathname === "/mais")?.removeAttribute("aria-current");
    const atalhos = [];
    const incluir = href => {
      const a = links.find(link => link.pathname === href);
      if (a) atalhos.push(a);
    };
    incluir("/");
    for (const [grupo, rotulo] of [["Financeiro", "Financeiro"], ["Pátio / Produção", "Pátio"]]) {
      const primeira = (eu.areas || []).find(area => area.grupo === grupo);
      if (!primeira) continue;
      const a = criar("a", rotulo);
      a.href = "/areas/" + primeira.id;
      if (eu.areas.some(area => area.grupo === grupo && location.pathname === "/areas/" + area.id))
        a.setAttribute("aria-current", "location");
      atalhos.push(a);
    }
    incluir("/entregas"); incluir("/ligar"); incluir("/mais");
    const grupos = new Map();
    function destino(grupo, nome, href) {
      if (!grupos.has(grupo)) grupos.set(grupo, []);
      const a = criar("a", nome);
      a.href = href;
      if (a.pathname === location.pathname.replace(/\.html$/, "") && a.hash === location.hash)
        a.setAttribute("aria-current", "page");
      grupos.get(grupo).push(a);
    }
    links.filter(a => !["/mais", "/importar", "/acessos"].includes(a.pathname))
      .forEach(a => destino("Trabalho do dia", a.textContent.trim(), a.pathname));
    // 06/12/2026: a tela Comercial não está no rodapé de nenhuma tela; entra no índice para quem lê o funil
    if (eu.pode.cobranca) destino("Áreas", "Cobrança", "/cobranca");
    if (eu.pode.comercial && !links.some(a => a.pathname === "/comercial")) destino("Trabalho do dia", "Comercial", "/comercial");
    // 14/12/2026 (call de 14/12, F-13): a lista das 20 maiores ficava a dois toques (Comercial, depois a aba); entra direto
    if (eu.pode.comercial) {
      destino("Trabalho do dia", "20 maiores · Jan/27", "/comercial?carteira=janeiro");
      const naCarteira = location.search === "?carteira=janeiro";
      for (const a of grupos.get("Trabalho do dia"))
        if (a.pathname === "/comercial" && (a.search === "?carteira=janeiro") !== naCarteira) a.removeAttribute("aria-current");
    }
    for (const area of eu.areas || []) destino(area.grupo, area.nome, "/areas/" + area.id);
    if (eu.pode.folha) destino("Áreas", "Folha do mês", "/#folha");
    links.filter(a => ["/mais", "/importar"].includes(a.pathname))
      .forEach(a => destino("Sistema", a.textContent.trim(), a.pathname));
    if (eu.pode.acessos) destino("Sistema", "Acessos", "/acessos");
    if (eu.pode.conectar) destino("Sistema", "Conectar o WhatsApp", "/conectar");

    const indice = criar("div", "");
    indice.className = "indice-abas";
    for (const [nome, itens] of grupos) {
      const grupo = document.createElement("details");
      grupo.append(criar("summary", nome), ...itens);
      grupo.open = itens.some(a => a.hasAttribute("aria-current")) || nome === "Trabalho do dia";
      indice.append(grupo);
    }
    const abrir = criar("button", "Abas");
    abrir.type = "button"; abrir.className = "abrir-abas";
    const visiveis = atalhos.slice(0, 4);
    if (!visiveis.some(a => a.hasAttribute("aria-current"))) abrir.setAttribute("aria-current", "location");
    nav.replaceChildren(...visiveis, abrir, indice);
    const listaMovel = indice.cloneNode(true);
    const painel = window.gsDetalhe(abrir, "Todas as abas", listaMovel);
    // Fora do nav: o estilo dos links do rodapé não se aplica à lista completa.
    document.body.append(painel);
    const media = window.matchMedia("(min-width: 960px)");
    media.addEventListener("change", () => { if (media.matches && painel.open) painel.close(); });
    nav.classList.add("nav-completa");
  }

  var nav = document.querySelector(".nav-baixo");
  if (nav) {
    window.gsEu = window.gsPedir("GET", "/api/eu").then(function (eu) {
      var pode = eu.pode || {};
      // As capacidades do menu vêm da mesma matriz usada por forward_auth.
      Array.prototype.forEach.call(nav.querySelectorAll("[data-so]"), function (a) { a.hidden = !pode[a.dataset.so]; });
      montarMenu(nav, eu);
      return eu;
    });
    window.gsEu.catch(function () {});
  }

  if ("serviceWorker" in navigator && location.protocol === "https:") {
    window.addEventListener("load", function () { navigator.serviceWorker.register("/sw.js").catch(function () {}); });
  }
})();
