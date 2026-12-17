// Área Clientes (28/11/2026, mapa de clientes · migração 0014). Mapa em cima, lista embaixo, ficha ao lado. Sem script
// nem estilo inline (CSP de produção: script-src e img-src só 'self'); o areas.js chama window.gsClientes no ramo "clientes".
// Rotas do portal: GET /api/clientes/mapa · GET /api/clientes?pagina=&cidade_ibge=&q= · GET /api/clientes/<id> ·
// POST /api/clientes/<id>/endereco com a versão lida (409 = alguém gravou antes) · GET /api/mapa/tile/<z>/<x>/<y>.png.
// O fundo do mapa vem do OpenStreetMap pelo próprio portal; o navegador nunca fala com terceiro. Leaflet 1.9.4 mora em
// /vendor/leaflet e só carrega com bandeiras.mapa. Bolha e pino são L.circleMarker (SVG): nenhum ícone PNG, que sumiria sem erro.
// Quem edita: pode_editar, que o portal manda em cada resposta (bandeira edicao e pode(a, "clientes:endereco")); o POST confere
// de novo. O autor vem da sessão, nunca daqui. Contrato lido em vps/portal/clientes_mapa.py (M2, 28/11/2026).
(function () {
  "use strict";
  const el = (tag, classe, texto) => { const e = document.createElement(tag); if (classe) e.className = classe; if (texto != null) e.textContent = texto; return e; };
  const dataBR = s => s ? s.slice(8, 10) + "/" + s.slice(5, 7) + "/" + s.slice(0, 4) : "—";
  const num = n => Number(n || 0).toLocaleString("pt-BR");
  const BRASIL = [[-34, -74], [6, -28]], SEDE = [-15.2261, -59.3353];   // sede: Pontes e Lacerda (MT)
  // estado do endereço no banco (0014): o que a ficha diz e o sinal
  const ESTADO = {
    pendente: ["Aguardando o CRM", "atencao"], enviando: ["Aguardando o CRM", "atencao"],
    espelhado: ["Igual ao CRM", "ok"], local: ["Só no sistema: cliente sem cadastro no CRM", "info"], erro: ["O CRM não aceitou", "erro"]
  };
  const CAMPOS = [["linha1", "Linha 1 (rua, número)", 200], ["linha2", "Linha 2 (complemento · bairro)", 200],
    ["cidade", "Cidade", 120], ["uf", "UF", 2], ["cep", "CEP", 9], ["localizacao", "Localização (coordenada ou link do Google Maps ou Waze)", 600]];

  function carregar(tag, atributos) {
    return new Promise((ok, falha) => {
      const e = Object.assign(document.createElement(tag), atributos);
      e.onload = ok; e.onerror = () => falha(new Error("não carregou " + (atributos.src || atributos.href)));
      document.head.append(e);
    });
  }

  window.gsClientes = async function (eu, raiz) {
    const pedir = window.gsPedir;
    const estilo = carregar("link", {rel: "stylesheet", href: "/clientes.css"}).catch(() => {});
    raiz.className = "clientes";
    raiz.removeAttribute("tabindex");
    raiz.hidden = false;
    raiz.closest(".pagina")?.classList.add("pagina--larga");
    const aviso = document.getElementById("area-aviso");
    const dizer = (t, sinal) => { aviso.textContent = t || ""; if (sinal) aviso.dataset.sinal = sinal; else delete aviso.dataset.sinal; };

    let dados;
    try { dados = await pedir("GET", "/api/clientes/mapa"); }
    catch (e) { await estilo; dizer(e.erro || "Os clientes não carregaram. Recarregue a tela.", "erro"); return; }
    const bandeiras = dados.bandeiras || {};
    const comMapa = bandeiras.mapa === true;
    const podeEditar = bandeiras.edicao === true && dados.pode_editar === true;
    const estado = {pagina: 1, cidade: null, q: "", aberto: null, marcando: null};

    // ---- moldura: mapa, lista e ficha ----
    const blocoMapa = el("section", "clientes__mapa-bloco");
    blocoMapa.setAttribute("aria-label", "Mapa de clientes");
    const resumo = el("p", "t-nota clientes__resumo");
    resumo.id = "clientes-resumo";
    resumo.setAttribute("aria-live", "polite");
    const naoReconhecidas = el("details", "clientes__nao-reconhecidas");
    const lista = el("section", "clientes__lista");
    lista.setAttribute("aria-labelledby", "clientes-lista-titulo");
    const ficha = el("aside", "clientes__ficha");
    ficha.id = "clientes-ficha";
    ficha.setAttribute("aria-labelledby", "clientes-ficha-titulo");
    ficha.setAttribute("aria-live", "polite");
    const tituloFicha = el("h2", "t-secao", "Ficha do cliente");
    tituloFicha.id = "clientes-ficha-titulo";
    ficha.append(tituloFicha, el("p", "t-nota", "Escolha um cliente na lista" + (comMapa ? " ou um pino no mapa." : ".")));

    let caixaMapa = null, mapa = null, camadaBolhas = null, camadaPinos = null, pinoNovo = null;
    const avisoMarcar = el("p", "clientes__marcar", "Toque no mapa onde fica o cliente. Esc cancela.");
    avisoMarcar.hidden = true;
    if (comMapa) {
      caixaMapa = el("div", "clientes__mapa");
      caixaMapa.id = "clientes-mapa";
      blocoMapa.append(caixaMapa, avisoMarcar);
    }
    blocoMapa.append(resumo, naoReconhecidas);
    raiz.replaceChildren(blocoMapa, lista, ficha);

    // ---- lista ----
    const tituloLista = el("h2", "t-secao", "Clientes");
    tituloLista.id = "clientes-lista-titulo";
    const busca = el("form", "clientes__busca");
    busca.setAttribute("role", "search");
    const campoQ = el("div", "campo"), rotuloQ = el("label", null, "Buscar por nome"), q = el("input");
    q.id = "clientes-q"; q.name = "q"; q.type = "search"; q.maxLength = 80; rotuloQ.htmlFor = q.id;
    campoQ.append(rotuloQ, q);
    const campoCidade = el("div", "campo"), rotuloCidade = el("label", null, "Cidade"), seletor = el("select");
    seletor.id = "clientes-cidade"; rotuloCidade.htmlFor = seletor.id;
    campoCidade.append(rotuloCidade, seletor);
    const buscar = el("button", "botao", "Buscar");
    buscar.type = "submit";
    busca.append(campoQ, campoCidade, buscar);
    const tabelaCaixa = el("div", "area-tabela");
    tabelaCaixa.tabIndex = 0;
    tabelaCaixa.setAttribute("role", "region");
    tabelaCaixa.setAttribute("aria-label", "Lista de clientes");
    const tabela = el("table");
    const cab = tabela.createTHead().insertRow();
    for (const coluna of ["Cliente", "Cidade", "Origem", "Última compra"]) { const th = el("th", null, coluna); th.scope = "col"; cab.append(th); }
    const corpo = tabela.createTBody();
    tabelaCaixa.append(tabela);
    const paginas = el("div", "clientes__paginas");
    const anterior = el("button", "botao botao--fantasma", "Anteriores"), seguinte = el("button", "botao botao--fantasma", "Seguintes");
    anterior.type = seguinte.type = "button";
    const contagem = el("p", "t-nota");
    contagem.setAttribute("aria-live", "polite");
    paginas.append(anterior, contagem, seguinte);
    lista.append(tituloLista, busca, tabelaCaixa, paginas);

    function preencherCidades() {
      const atual = estado.cidade;
      seletor.replaceChildren(Object.assign(el("option", null, "Todas"), {value: ""}));
      for (const c of [...dados.cidades].sort((a, b) => a.nome.localeCompare(b.nome, "pt-BR"))) {
        seletor.append(Object.assign(el("option", null, c.nome + " · " + c.uf + " (" + num(c.n) + ")"), {value: String(c.codigo_ibge)}));
      }
      seletor.value = atual ? String(atual) : "";
    }

    async function carregarLista() {
      const parametros = new URLSearchParams({pagina: String(estado.pagina)});
      if (estado.cidade) parametros.set("cidade_ibge", String(estado.cidade));
      if (estado.q) parametros.set("q", estado.q);
      anterior.disabled = seguinte.disabled = true;
      tabelaCaixa.setAttribute("aria-busy", "true");
      try {
        const j = await pedir("GET", "/api/clientes?" + parametros);
        corpo.replaceChildren();
        for (const c of j.itens) {
          const tr = corpo.insertRow(), nome = tr.insertCell(), abrir = el("button", "clientes__abrir", c.nome);
          abrir.type = "button"; abrir.dataset.cliente = c.id;
          abrir.setAttribute("aria-controls", ficha.id);
          abrir.addEventListener("click", () => abrirFicha(c.id, true));
          nome.append(abrir);
          for (const v of [c.cidade, c.origem, dataBR(c.ultima_compra)]) tr.insertCell().textContent = v == null || v === "" ? "—" : v;
        }
        if (!j.itens.length) { const td = corpo.insertRow().insertCell(); td.colSpan = 4; td.textContent = "Nenhum cliente com esse filtro."; }
        const filtro = estado.cidade ? dados.cidades.find(c => c.codigo_ibge === estado.cidade) : null;
        const total = Math.max(1, Math.ceil(j.total / (j.por_pagina || j.itens.length || 1)));
        contagem.textContent = num(j.total) + (j.total === 1 ? " cliente" : " clientes") + (filtro ? " em " + filtro.nome : "") +
          (total > 1 ? " · página " + j.pagina + " de " + total : "");
        anterior.disabled = j.pagina <= 1; seguinte.disabled = !j.mais;
        paginas.hidden = j.pagina <= 1 && !j.mais;
      } catch (e) { dizer(e.erro || "A lista não carregou. Recarregue a tela.", "erro"); }
      finally { tabelaCaixa.removeAttribute("aria-busy"); }
    }
    function filtrarCidade(codigo) {
      estado.cidade = codigo || null; estado.pagina = 1;
      seletor.value = codigo ? String(codigo) : "";
      marcarBolhaAtiva();
      return carregarLista();
    }
    busca.addEventListener("submit", ev => { ev.preventDefault(); estado.q = q.value.trim(); estado.cidade = seletor.value ? Number(seletor.value) : null; estado.pagina = 1; marcarBolhaAtiva(); carregarLista(); });
    seletor.addEventListener("change", () => filtrarCidade(seletor.value ? Number(seletor.value) : null));
    anterior.addEventListener("click", () => { estado.pagina--; carregarLista(); });
    seguinte.addEventListener("click", () => { estado.pagina++; carregarLista(); });

    // ---- resumo do mapa ----
    function desenharResumo() {
      const comPosicao = dados.cidades.reduce((s, c) => s + c.n, 0);
      resumo.textContent = comMapa ? num(comPosicao) + (comPosicao === 1 ? " cliente" : " clientes") + " no mapa, em " + num(dados.cidades.length) +
        (dados.cidades.length === 1 ? " cidade" : " cidades") + " · " + num(dados.pontos.length) + " com ponto exato · " +
        num(dados.sem_cidade) + " sem cidade" : "Mapa desligado no momento: só a lista · " + num(dados.sem_cidade) + " sem cidade";
      campoCidade.hidden = !dados.cidades.length;
      resumo.dataset.posicao = comPosicao;
      const fora = dados.nao_reconhecidas || [];
      naoReconhecidas.hidden = !fora.length;
      const total = fora.reduce((s, c) => s + c.n, 0);
      const itens = el("ul", "clientes__fora");
      for (const c of fora) itens.append(el("li", null, c.cidade + " · " + num(c.n)));
      naoReconhecidas.replaceChildren(el("summary", null, "Cidade não reconhecida: " + num(total) + (total === 1 ? " cliente" : " clientes")),
        el("p", "t-nota", "Não viram ponto no mapa: o texto não é um município (ou é homônimo sem UF). Corrija a cidade na ficha."), itens);
    }

    // ---- mapa ----
    function marcarBolhaAtiva() {
      if (!camadaBolhas) return;
      camadaBolhas.eachLayer(b => b.getElement()?.classList.toggle("clientes-bolha--ativa", b.codigo === estado.cidade));
    }
    function desenharMapa(ajustar) {
      if (!mapa) return;
      camadaBolhas.clearLayers(); camadaPinos.clearLayers();
      const maior = Math.max(1, ...dados.cidades.map(c => c.n));
      for (const c of dados.cidades) {
        if (c.lat == null || c.lng == null) continue;
        const bolha = L.circleMarker([c.lat, c.lng], {radius: 7 + 19 * Math.sqrt(c.n / maior), className: "clientes-bolha", bubblingMouseEvents: false});
        bolha.codigo = c.codigo_ibge;
        const dica = el("span", null, c.nome + " · " + num(c.n) + (c.n === 1 ? " cliente" : " clientes"));
        bolha.bindTooltip(dica, {direction: "top"});
        bolha.on("click", () => filtrarCidade(estado.cidade === c.codigo_ibge ? null : c.codigo_ibge));
        camadaBolhas.addLayer(bolha);
        const caminho = bolha.getElement();
        caminho.dataset.n = c.n; caminho.dataset.cidade = c.codigo_ibge;
      }
      for (const p of dados.pontos) {
        const pino = L.circleMarker([p.lat, p.lng], {radius: 6, className: "clientes-pino", bubblingMouseEvents: false});
        pino.cliente = p.id;
        pino.bindTooltip(el("span", null, p.nome), {direction: "top"});
        pino.on("click", () => abrirFicha(p.id, false));
        camadaPinos.addLayer(pino);
        pino.getElement().dataset.cliente = p.id;
      }
      marcarBolhaAtiva(); marcarPinoAtivo();
      if (ajustar) {
        const todos = dados.cidades.filter(c => c.lat != null).map(c => [c.lat, c.lng]).concat(dados.pontos.map(p => [p.lat, p.lng]));
        if (todos.length) mapa.fitBounds(todos, {padding: [24, 24], maxZoom: 11, animate: false});

      }
    }
    function marcarPinoAtivo() {
      if (!camadaPinos) return;
      camadaPinos.eachLayer(p => p.getElement()?.classList.toggle("clientes-pino--ativo", p.cliente === estado.aberto));
    }
    function pararMarcar() {
      estado.marcando = null; avisoMarcar.hidden = true;
      caixaMapa?.classList.remove("clientes__mapa--marcando");
    }
    async function montarMapa() {
      await Promise.all([carregar("link", {rel: "stylesheet", href: "/vendor/leaflet/leaflet.css"}), carregar("script", {src: "/vendor/leaflet/leaflet.js"})]);
      mapa = L.map(caixaMapa, {minZoom: 4, maxZoom: 18, maxBounds: BRASIL, maxBoundsViscosity: 1, attributionControl: false})
        .setView(SEDE, 7, {animate: false});
      L.control.attribution({prefix: false})
        .addAttribution('© <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener noreferrer">OpenStreetMap</a>').addTo(mapa);
      L.tileLayer("/api/mapa/tile/{z}/{x}/{y}.png", {minZoom: 4, maxZoom: 18, bounds: BRASIL}).addTo(mapa);
      camadaBolhas = L.featureGroup().addTo(mapa);
      camadaPinos = L.featureGroup().addTo(mapa);
      mapa.on("click", e => {
        if (!estado.marcando) return;
        const {campo, retorno: retornoMarcar} = estado.marcando, lat = e.latlng.lat.toFixed(6), lng = e.latlng.lng.toFixed(6);
        campo.value = lat + ", " + lng;
        if (pinoNovo) pinoNovo.remove();
        pinoNovo = L.circleMarker(e.latlng, {radius: 8, className: "clientes-pino clientes-pino--novo", interactive: false}).addTo(mapa);
        pararMarcar();
        campo.focus();
        retornoMarcar.textContent = "Ponto marcado. Salve o endereço para gravar."; retornoMarcar.dataset.sinal = "ok";
      });
      document.addEventListener("keydown", e => { if (e.key === "Escape" && estado.marcando) { const c = estado.marcando.botao; pararMarcar(); c.focus(); } });
      desenharMapa(true);
    }

    // ---- ficha ----
    function linhaFicha(lista, rotulo, valor) { lista.append(el("dt", null, rotulo), el("dd", null, valor == null || valor === "" ? "—" : valor)); }
    async function abrirFicha(id, centrar) {
      estado.aberto = id; marcarPinoAtivo(); pararMarcar();
      if (pinoNovo) { pinoNovo.remove(); pinoNovo = null; }
      ficha.setAttribute("aria-busy", "true");
      try {
        const c = await pedir("GET", "/api/clientes/" + encodeURIComponent(id));
        if (estado.aberto !== id) return;
        mostrarFicha(c);
        history.replaceState(null, "", location.pathname + "?cliente=" + encodeURIComponent(id));
        if (centrar && mapa && c.lat != null && c.lng != null) mapa.setView([c.lat, c.lng], c.precisao === "exato" ? 15 : 11, {animate: false});
        if (centrar && matchMedia("(max-width: 1199px)").matches) ficha.scrollIntoView({block: "start"});
      } catch (e) {
        ficha.replaceChildren(tituloFicha, el("p", "aviso", e.erro || "A ficha não carregou. Tente de novo."));
        ficha.lastChild.dataset.sinal = "erro";
      } finally { ficha.removeAttribute("aria-busy"); }
    }
    function mostrarFicha(c) {
      const end = c.endereco || {};
      tituloFicha.textContent = c.nome;
      const info = el("dl", "clientes__dados");
      linhaFicha(info, "Cidade", c.municipio ? c.municipio.nome + " · " + c.municipio.uf : [end.cidade, end.uf].filter(Boolean).join(" · "));
      linhaFicha(info, "Origem", c.origem);
      linhaFicha(info, "Última compra", dataBR(c.ultima_compra));
      linhaFicha(info, "No mapa", c.precisao === "exato" ? "ponto exato" : c.precisao === "cidade" ? "centro da cidade" : "sem posição");
      const situacao = el("p", "status", "");
      situacao.id = "clientes-situacao";
      const [frase, sinal] = ESTADO[end.estado] || ["Sem endereço gravado", "info"];
      situacao.textContent = frase + (end.estado === "erro" && end.erro ? ": " + end.erro : "");
      situacao.className = "status status--" + sinal;
      const partes = [tituloFicha, info, situacao];
      if (!(c.pode_editar ?? podeEditar)) {
        const endereco = el("dl", "clientes__dados");
        linhaFicha(endereco, "Linha 1", end.linha1); linhaFicha(endereco, "Linha 2", end.linha2); linhaFicha(endereco, "CEP", end.cep);
        partes.push(el("h3", "t-rotulo", "Endereço"), endereco);
        ficha.replaceChildren(...partes);
        return;
      }
      const editar = el("button", "botao", "Editar endereço");
      editar.type = "button"; editar.id = "clientes-editar";
      partes.push(editar);
      ficha.replaceChildren(...partes);
      editar.addEventListener("click", () => { editar.replaceWith(formulario(c)); ficha.querySelector("input").focus(); });
    }
    function formulario(c) {
      const end = c.endereco || {};
      const f = el("form", "clientes__form");
      const campos = {};
      for (const [nome, rotulo, max] of CAMPOS) {
        const caixa = el("div", "campo" + (nome === "uf" || nome === "cep" ? " clientes__curto" : "")), l = el("label", null, rotulo), i = el("input");
        i.id = "clientes-" + nome; i.name = nome; i.maxLength = max; l.htmlFor = i.id;
        i.value = nome === "localizacao" ? (end.lat != null && end.lng != null ? end.lat + ", " + end.lng : "")
          : (end[nome] ?? "");
        if (nome === "uf") { i.autocapitalize = "characters"; i.pattern = "[A-Za-z]{2}"; }
        if (nome === "cep") { i.inputMode = "numeric"; i.pattern = "[0-9]{5}-?[0-9]{3}"; i.autocomplete = "postal-code"; }
        caixa.append(l, i); f.append(caixa); campos[nome] = i;
      }
      const acoes = el("div", "clientes__acoes");
      if (mapa) {
        const marcar = el("button", "botao botao--fantasma", "Marcar no mapa");
        marcar.type = "button"; marcar.id = "clientes-marcar";
        marcar.addEventListener("click", () => {
          estado.marcando = {campo: campos.localizacao, botao: marcar, retorno};
          avisoMarcar.hidden = false; caixaMapa.classList.add("clientes__mapa--marcando");
          caixaMapa.scrollIntoView({block: "center"});
        });
        acoes.append(marcar);
      }
      const salvar = el("button", "botao botao--acao", "Salvar endereço");
      salvar.type = "submit";
      acoes.append(salvar);
      const retorno = el("p", "aviso");
      retorno.setAttribute("role", "status");
      f.append(acoes, retorno);
      f.addEventListener("submit", async ev => {
        ev.preventDefault();
        if (!f.reportValidity()) return;
        const corpoPedido = {versao: c.versao};
        for (const [nome] of CAMPOS) corpoPedido[nome] = campos[nome].value.trim();
        corpoPedido.uf = corpoPedido.uf.toUpperCase();
        salvar.disabled = true; salvar.setAttribute("aria-busy", "true");
        retorno.textContent = "Gravando…"; delete retorno.dataset.sinal;
        try {
          const r = await pedir("POST", "/api/clientes/" + encodeURIComponent(c.id) + "/endereco", corpoPedido);
          if (pinoNovo) { pinoNovo.remove(); pinoNovo = null; }
          try { dados = await pedir("GET", "/api/clientes/mapa"); preencherCidades(); desenharResumo(); desenharMapa(false); } catch (_) { /* o mapa atualiza na próxima carga */ }
          await abrirFicha(c.id, false);
          const feito = el("p", "aviso", "Endereço gravado." + (r.aviso ? " " + r.aviso : ""));
          feito.dataset.sinal = r.aviso ? "atencao" : "ok"; feito.setAttribute("role", "status");
          ficha.append(feito);
          carregarLista();
        } catch (j) {
          salvar.disabled = false; salvar.removeAttribute("aria-busy");
          retorno.dataset.sinal = "erro";
          if (j._status === 409 || j.conflito) {
            retorno.textContent = "Alguém alterou este endereço; recarregue. ";
            const recarregar = el("button", "botao botao--fantasma", "Recarregar a ficha");
            recarregar.type = "button";
            recarregar.addEventListener("click", () => abrirFicha(c.id, false));
            retorno.append(recarregar);
          } else retorno.textContent = j.erro || "Não foi; tente de novo.";
        }
      });
      return f;
    }

    preencherCidades();
    desenharResumo();
    await estilo;
    const pedida = Number(new URLSearchParams(location.search).get("cliente")) || null;
    const passos = [carregarLista()];
    if (comMapa) passos.push(montarMapa().catch(() => { caixaMapa.hidden = true; dizer("O mapa não carregou; a lista segue abaixo.", "erro"); }));
    await Promise.all(passos);
    if (pedida) await abrirFicha(pedida, true);
  };
})();
