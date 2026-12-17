(function () {
  "use strict";
  const $ = id => document.getElementById(id);
  const api = "/api/entregas";
  const form = $("programar");
  let clienteId = null, busca = 0, temporizador, pode, campos = 0;
  // 04/12/2026 (P-JD-04): contato de quem recebe. usaContato vem do portal (banco com a 0016); contatoCliente é o
  // telefone do cadastro do cliente escolhido, o padrão de cada carga enquanto ninguém o troca.
  let usaContato = false, contatoCliente = "";
  const listasEntregas = fetch("entregas-listas.json").then(resposta => {
    if (!resposta.ok) return null;
    return resposta.json();
  }).catch(() => null);

  function elemento(tipo, classe, texto) {
    const el = document.createElement(tipo);
    if (classe) el.className = classe;
    if (texto != null) el.textContent = texto;
    return el;
  }

  function falhou(erro) {
    $("aviso").textContent = erro.erro || erro.message;
    const detalhe = form.querySelector("dialog[open]");
    if (detalhe) {
      let aviso = detalhe.querySelector('[role="alert"]');
      if (!aviso) { aviso = elemento("p", "aviso"); aviso.setAttribute("role", "alert"); detalhe.append(aviso); }
      aviso.textContent = $("aviso").textContent;
    }
  }

  function botao(texto, agir) {
    const b = elemento("button", "botao", texto);
    b.type = "button";
    b.onclick = async () => {
      b.disabled = true;
      try { await agir(); } catch (erro) { falhou(erro); }
      finally { b.disabled = false; }
    };
    return b;
  }

  // 06/12/2026 (B1): ato que não se desfaz na tela pede dois toques (design/README.md, botão de perigo). O primeiro arma
  // por 4 s e anuncia; o segundo, dentro do prazo, age. Volta sozinho; tocar fora ou levar o foco a outro controle desarma.
  let armado = null;
  function desarmar() {
    if (!armado) return;
    const b = armado;
    armado = null;
    clearTimeout(b.prazo);
    delete b.dataset.armado;
    b.textContent = b.dataset.repouso;
    b.setAttribute("aria-label", b.dataset.rotulo);
    $("anuncio-perigo").textContent = "";
  }
  document.addEventListener("pointerdown", ev => { if (armado && !armado.contains(ev.target)) desarmar(); }, true);
  document.addEventListener("focusin", ev => { if (armado && ev.target !== armado) desarmar(); });

  function botaoPerigo(texto, rotulo, armadoTexto, armadoRotulo, agir) {
    const b = elemento("button", "botao botao--perigo", texto);
    b.type = "button";
    Object.assign(b.dataset, {repouso: texto, rotulo});
    b.setAttribute("aria-label", rotulo);
    b.onclick = async () => {
      if (armado !== b) {
        desarmar();
        armado = b;
        b.dataset.armado = "";
        b.textContent = armadoTexto;
        b.setAttribute("aria-label", armadoRotulo);
        $("anuncio-perigo").textContent = "Toque de novo em " + armadoTexto + " para " + rotulo.charAt(0).toLowerCase() + rotulo.slice(1) + ".";
        b.prazo = setTimeout(desarmar, 4000);
        return;
      }
      desarmar();
      b.disabled = true;
      try { await agir(); } catch (erro) { falhou(erro); }
      finally { b.disabled = false; }
    };
    return b;
  }

  function campo(titulo, tipo, valor, limite) {
    const grupo = elemento("div", "campo");
    const rotulo = elemento("label", null, titulo);
    const input = elemento("input");
    input.id = "campo-" + (++campos);
    rotulo.htmlFor = input.id;
    grupo.append(rotulo);
    input.type = tipo;
    input.value = valor || "";
    if (limite) input.maxLength = limite;
    grupo.append(input);
    return grupo;
  }

  // Mais de um produto por entrega (23/11/2026, pedido do Qxdonó na call).
  function linhaItem(produto, quantidade) {
    const item = elemento("div", "entregas-item");
    const p = campo("Produto", "text", produto, 120);
    const produtoTexto = p.lastChild;
    produtoTexto.required = true;
    const catalogo = elemento("select");
    catalogo.id = produtoTexto.id + "-catalogo";
    const rotuloCatalogo = elemento("label", null, "Produto do catálogo");
    rotuloCatalogo.htmlFor = catalogo.id;
    const escolha = new Option("Carregando produtos…", "");
    catalogo.append(escolha);
    catalogo.disabled = true;
    listasEntregas.then(listas => {
      const produtos = listas?.produtos;
      if (!Array.isArray(produtos) || !produtos.length) {
        escolha.textContent = Array.isArray(produtos) ? "Sem produtos. Digite acima." : "Catálogo indisponível. Digite acima.";
        return;
      }
      escolha.textContent = "Escolher produto";
      catalogo.append(...produtos.map(nome => new Option(nome, nome)));
      catalogo.disabled = false;
    });
    catalogo.onchange = () => {
      if (catalogo.value) {
        produtoTexto.value = catalogo.value;
        produtoTexto.dispatchEvent(new Event("input", {bubbles: true}));
        catalogo.value = "";
      }
    };
    p.append(rotuloCatalogo, catalogo);
    const q = campo("Quantidade", "number", quantidade);
    Object.assign(q.lastChild, {min: "1", step: "1", inputMode: "numeric", required: true});
    const tirar = elemento("button", "botao", "Tirar");
    tirar.type = "button";
    tirar.onclick = () => {
      const caixa = item.parentNode;
      if (caixa.childElementCount > 1) { item.remove(); ajustarRemocao(caixa); }
    };
    item.append(p, q, tirar);
    return item;
  }

  function itensDe(caixa) {
    return [...caixa.querySelectorAll(".entregas-item")].map(i => {
      const [p, q] = i.querySelectorAll("input");
      return {produto: p.value, quantidade: q.value};
    });
  }

  function itensDaEntrega(e) {
    if (e.quantidade != null || !e.produto) return [{produto: e.produto || "", quantidade: e.quantidade}];
    return e.produto.split(" + ").map(t => {
      const m = t.match(/^([0-9]+(?:\.[0-9]+)?) (.+)$/);
      return m ? {produto: m[2], quantidade: m[1]} : {produto: t, quantidade: ""};
    });
  }

  function ajustarRemocao(caixa) {
    for (const btn of caixa.querySelectorAll(".entregas-item button")) btn.disabled = caixa.childElementCount === 1;
  }

  function preencherItens(caixa, itens) {
    caixa.replaceChildren(...itens.map(i => linhaItem(i.produto, i.quantidade)));
    ajustarRemocao(caixa);
  }

  function nomeModo(modo) {
    return modo === "retirada" ? "Retirada" : "Entrega";
  }

  function linha(e, dia) {
    const li = elemento("li", "entregas-linha");
    const local = e.cidade ? " · " + e.cidade : "";
    const cabecalho = elemento("div", "entregas-cabecalho");
    cabecalho.append(elemento("strong", "", e.cliente + local), elemento("span", "entregas-modo", nomeModo(e.modo)));
    li.append(cabecalho);
    const dados = [[e.quantidade, e.produto].filter(v => v != null).join(" "),
      e.modo !== "retirada" && e.veiculo, e.montagem && "monta com Munck"];
    li.append(elemento("span", "", dados.filter(Boolean).join(" · ")));
    const detalhes = elemento("details", "painel-expandir");
    const resumo = elemento("summary", "botao", "Mostrar mais");
    resumo.setAttribute("aria-label", "Mostrar mais de " + e.cliente + (e.cidade ? ", " + e.cidade : ""));   // B3 (06/12/2026): cada carga com nome próprio; o texto visível não muda
    const data = (e.data_prevista || dia || "").split("-").reverse().join("/");
    detalhes.append(resumo, elemento("p", "t-nota", [data, e.cliente, dados[0]].filter(Boolean).join(" · ")),
      gsLinkLocalizacao(e.localizacao) || elemento("span", "t-nota", "Localização indisponível"));
    if (e.contato) detalhes.append(elemento("p", "t-nota", (e.modo === "retirada" ? "Contato: " : "Recebe: ") + e.contato));
    li.append(detalhes);
    if (e.observacao_geral) li.append(elemento("span", "t-nota", "Observação geral · " + e.observacao_geral));
    if (e.observacao) li.append(elemento("span", "t-nota", e.observacao));
    mostrarDownloads(li, e.id, e.documentos);
    const finais = {entregue_montado: "Entregue e montado", descarregado: "Descarregado", retirado: "Retirado"};
    if (e.desfecho) li.append(elemento("span", "marcacao", finais[e.desfecho]));
    if (e.origem !== "tela" || e.status === "entregue") return li;

    const acoes = elemento("div", "entregas-acoes");
    async function alterar(acao, corpo) {
      await gsPedir("POST", api + "/" + e.id + "/" + acao, corpo);
      await carregar();
    }
    if (pode.programar) acoes.append(botao("Editar", () => editar(e.id)));
    if (pode.desfecho) {
      const nota = campo("Como foi", "text", "", 280);
      acoes.append(nota);
      for (const [valor, titulo] of Object.entries(finais)) {
        if (valor === "retirado" && e.modo !== "retirada" || valor === "entregue_montado" && !e.montagem) continue;
        acoes.append(botao(titulo, () => alterar("desfecho", {desfecho: valor, observacao: nota.lastChild.value})));
      }
    }
    if (pode.programar) {   // Cancelar por último, longe do Editar (B1, 06/12/2026)
      const quem = e.cliente + " em " + (e.data_prevista || dia || "").split("-").reverse().slice(0, 2).join("/");
      const perigo = elemento("span", "entregas-perigo");
      perigo.append(botaoPerigo("Cancelar", "Cancelar a entrega de " + quem, "Confirmar cancelamento",
        "Confirmar o cancelamento da entrega de " + quem, () => alterar("cancelar", {})));
      acoes.append(perigo);
    }
    if (acoes.childElementCount) li.append(acoes);
    return li;
  }

  function compartilhar(mensagem, titulo = "Compartilhar a programação") {
    const area = elemento("div", "entregas-partilha");
    const caixa = elemento("textarea");
    caixa.readOnly = true;
    caixa.value = mensagem;
    caixa.rows = mensagem.split("\n").length;
    requestAnimationFrame(() => { caixa.style.height = (caixa.scrollHeight + 2) + "px"; });
    caixa.setAttribute("aria-label", "Compartilhar a programação");
    const link = elemento("a", "botao", "Abrir no WhatsApp");
    link.href = "https://wa.me/?text=" + encodeURIComponent(mensagem);
    link.target = "_blank";
    link.rel = "noopener noreferrer";
    const acoes = elemento("div", "entregas-acoes");
    acoes.append(botao("Copiar", async () => {
      caixa.select();
      if (navigator.clipboard) await navigator.clipboard.writeText(mensagem);
      else document.execCommand("copy");
    }), link);
    area.append(elemento("h3", "t-secao", titulo), caixa, acoes);
    return area;
  }

  function bloco(titulo, itens, dia, mensagem, avisos = []) {
    const secao = elemento("section", "cartao");
    const cab = elemento("div", "secao");
    const lado = elemento("span", "entregas-conta");
    if (!itens.length) lado.append(elemento("span", "t-nota", "nada programado"));
    lado.append(elemento("span", "marcacao", String(itens.length)));
    cab.append(elemento("h2", "t-secao", titulo), lado);
    secao.append(cab);
    if (itens.length) {
      const lista = elemento("ul", "lista");
      itens.forEach(e => lista.append(linha(e, dia)));
      secao.append(lista);
      if (mensagem && pode.programar) secao.append(compartilhar(mensagem));
    }
    if (pode.programar) for (const aviso of avisos) {
      const area = compartilhar(aviso.mensagem, "Aviso da carga para este dia");
      mostrarDownloads(area, aviso.id, aviso.documentos);
      if (aviso.documentos?.length && navigator.canShare && navigator.share) {
        const preparar = botao("Preparar arquivos para compartilhar", async () => {
          const files = [];
          for (const doc of aviso.documentos) {
            const resposta = await fetch(urlDocumento(aviso.id, doc.id));
            if (!resposta.ok) throw new Error("Falha ao preparar " + doc.nome);
            const cabecalho = resposta.headers.get("Content-Disposition") || "";
            const nome = cabecalho.match(/filename\*=UTF-8''([^;]+)/i);
            if (!nome) throw new Error("Use o download do documento para compartilhar.");
            const blob = await resposta.blob();
            files.push(new File([blob], decodeURIComponent(nome[1]), {type: blob.type}));
          }
          if (!navigator.canShare({files})) throw new Error("Use os downloads e abra o WhatsApp para anexar os documentos.");
          const enviar = botao("Compartilhar aviso com arquivos", async () => {
            try { await navigator.share({files, text: aviso.mensagem}); }
            catch (erro) { if (erro.name !== "AbortError") throw erro; }
          });
          preparar.replaceWith(enviar);
          enviar.focus();
        });
        area.append(preparar);
      }
      secao.append(area);
    }
    return secao;
  }

  async function carregar() {
    const pedido = ++ultimaAgenda;
    const inicio = $("inicio-semana").value;
    const agenda = await gsPedir("GET", api + "?dias=7" + (inicio ? "&de=" + encodeURIComponent(inicio) : ""));
    if (pedido !== ultimaAgenda) return;
    $("inicio-semana").value = agenda.dias[0].dia;
    pode = agenda.pode;
    usaContato = agenda.contato === true;
    $("programacao").hidden = !pode.programar;
    $("abrir-programacao").hidden = !pode.programar;
    $("permissao").hidden = pode.programar;
    const amanha = new Date(agenda.hoje + "T12:00:00Z");
    amanha.setUTCDate(amanha.getUTCDate() + 1);
    dataPadrao = amanha.toISOString().slice(0, 10);
    if (!$("cargas").childElementCount) adicionarCarga({});
    $("atrasadas").hidden = !agenda.atrasadas.length;
    $("atrasadas").replaceChildren(bloco("Atrasadas", agenda.atrasadas));
    // 12/12/2026 (P-JD-05): de sexta a domingo, o aviso da semana seguinte para colar no grupo.
    const proxima = agenda.semana_que_vem;
    $("semana-que-vem").hidden = !(proxima && pode.programar);
    $("semana-que-vem").replaceChildren(...(proxima && pode.programar
      ? [compartilhar(proxima.mensagem, "Aviso de sexta: entregas da semana que vem")] : []));
    const dias = agenda.dias;
    const anterior = $("dias").querySelector('[aria-pressed="true"]')?.dataset.dia;
    const selecionado = dias.findIndex(d => d.dia === anterior);
    const botoes = dias.map((d, i) => {
      const b = elemento("button", "dia");
      b.type = "button";
      b.dataset.dia = d.dia;
      b.setAttribute("aria-label", d.rotulo);
      const data = new Date(d.dia + "T12:00:00Z");
      b.append(elemento("small", "", data.toLocaleDateString("pt-BR", {weekday:"short", timeZone:"UTC"})),
        elemento("strong", "", d.dia.slice(-2)));
      b.onclick = () => escolher(i);
      return b;
    });
    const secoes = new Map();
    $("semana").replaceChildren();
    function escolher(i) {
      const d = dias[i];
      botoes.forEach((b, n) => b.setAttribute("aria-pressed", String(n === i)));
      if (!secoes.has(i)) {
        const secao = bloco(d.rotulo, d.itens, d.dia, d.mensagem, d.avisos);
        secoes.set(i, secao);
        $("semana").append(secao);
      }
      secoes.forEach((secao, n) => { secao.hidden = n !== i; });
    }
    $("dias").replaceChildren(...botoes);
    escolher(selecionado < 0 ? 0 : selecionado);
    $("vazio").hidden = agenda.dias.some(d => d.itens.length || (d.avisos || []).length);
    $("aviso").textContent = "";
  }

  function buscar() {
    const atual = ++busca;
    clearTimeout(temporizador);
    clienteId = null;
    contatoCliente = "";
    $("clientes").replaceChildren();
    $("cliente").setCustomValidity("");
    const q = $("cliente").value.trim();
    if ($("livre").checked || q.length < 2) return;
    temporizador = setTimeout(async () => {
      try {
        const clientes = await gsPedir("GET", api + "/clientes?q=" + encodeURIComponent(q));
        if (atual !== busca) return;
        clientes.forEach(c => $("clientes").append(botao([c.nome, c.cidade].filter(Boolean).join(" · "), () => {
          clienteId = c.id;
          contatoCliente = c.contato || "";
          for (const input of $("cargas").querySelectorAll("input.contato-recebe"))
            if (!input.value.trim() || input.dataset.auto) { input.value = contatoCliente; input.dataset.auto = "1"; }
          $("cliente").value = c.nome;
          $("cliente").setCustomValidity("");
          $("clientes").replaceChildren();
        })));
      } catch (erro) { if (atual === busca) falhou(erro); }
    }, 180);
  }

  let dataPadrao = "", edicao = null, uploads = 0, salvando = false, ultimaAgenda = 0;
  const modelos = new WeakMap();
  let pedidoId = crypto.randomUUID();
  let salvarPeloEditor = false;

  function atualizarBotoesSalvar() {
    for (const botao of form.querySelectorAll('#salvar, .salvar-carga'))
      botao.disabled = !!uploads || salvando;
  }

  function urlDocumento(carga, documento) {
    return api + "/" + encodeURIComponent(carga) + "/documentos/" + encodeURIComponent(documento);
  }

  function mostrarDownloads(area, id, docs = []) {
    for (const doc of docs || []) {
      if (!doc.id) {
        area.append(elemento("span", "t-nota", [doc.numero, doc.chave, doc.valor].filter(Boolean).join(" · ")));
        continue;
      }
      const link = elemento("a", "botao", [doc.tipo, doc.numero, doc.nome].filter(Boolean).join(" · "));
      link.href = urlDocumento(id, doc.id);
      link.download = "";
      area.append(link);
    }
  }

  function atualizarCargas() {
    const cargas = [...$("cargas").querySelectorAll(".entregas-carga")];
    cargas.forEach((el, i) => {
      const nome = "Carga " + (i + 1);
      const linha = el.closest(".linha-carga");
      el.querySelector("legend").textContent = nome;
      linha.querySelector(".resumo-carga strong").textContent = nome;
      linha.querySelector("dialog h2").textContent = nome;
      const remover = el.querySelector(".remover-carga");
      if (remover) remover.disabled = cargas.filter(c => !c.disabled).length === 1;
    });
  }

  function adicionarCarga(c) {
    const caixa = elemento("fieldset", "entregas-carga");
    caixa.append(elemento("legend"));
    const linha = elemento("div", "linha-carga");
    const abrir = elemento("button", "resumo-carga");
    abrir.type = "button";
    const resumo = elemento("span");
    const cabecalho = elemento("span", "entregas-cabecalho");
    const etiqueta = elemento("span", "entregas-modo");
    cabecalho.append(elemento("strong"), etiqueta);
    abrir.append(cabecalho, resumo);
    linha.append(abrir);
    $("cargas").append(linha);
    const painel = gsDetalhe(abrir, "Carga", caixa);
    const encerrada = ["entregue", "cancelada", "cancelado"].includes(c.status);
    caixa.disabled = encerrada;
    const itens = elemento("div", "entregas-itens");
    preencherItens(itens, c.itens?.length ? c.itens : itensDaEntrega(c));
    const mais = botao("+ outro produto", () => { itens.append(linhaItem()); ajustarRemocao(itens); });
    const data = campo("Data da carga", "date", c.data_prevista || dataPadrao);
    data.lastChild.required = true;
    if (c.sugerida) {
      // 04/12/2026 (P-JD-01): a carga seguinte nasce com a data da anterior; continua editável.
      const nota = elemento("span", "t-nota", "Sugerida pela carga anterior. Pode mudar.");
      data.insertBefore(nota, data.lastChild);
      data.lastChild.addEventListener("input", () => nota.remove(), {once: true});
    }
    const aviso = campo("Data do aviso (em branco, na véspera)", "date", c.aviso_manual);
    const padrao = elemento("span", "t-nota");
    const diaAviso = aviso.lastChild;
    const atualizarVespera = () => {
      const anterior = new Date(data.lastChild.value + "T12:00:00Z");
      anterior.setUTCDate(anterior.getUTCDate() - 1);
      padrao.textContent = !diaAviso.value && Number.isFinite(anterior.valueOf())
        ? "Véspera: " + anterior.toLocaleDateString("pt-BR", {timeZone: "UTC"}) : "";
    };
    data.lastChild.oninput = diaAviso.oninput = atualizarVespera;
    aviso.append(padrao);
    atualizarVespera();
    const veiculo = campo("Veículo", "text", c.veiculo, 60);
    veiculo.lastChild.setAttribute("list", "veiculos");
    const modo = elemento("select");
    modo.id = "modo-" + (++campos);
    modo.append(new Option("Entrega", "entrega"), new Option("Retirada", "retirada"));
    modo.value = c.modo || "entrega";
    const rotulo = elemento("label", "campo", "Modo");
    rotulo.append(modo);
    const munck = elemento("label", "entregas-opcao");
    const montagem = elemento("input");
    montagem.type = "checkbox";
    montagem.checked = !!c.montagem;
    munck.append(montagem, " Monta com Munck");
    const ajustar = () => {
      veiculo.lastChild.disabled = montagem.disabled = modo.value === "retirada";
    };
    const resumir = () => {
      const produtos = itensDe(itens).map(i => [i.quantidade, i.produto].filter(Boolean).join(" ")).filter(Boolean);
      const dia = data.lastChild.value.split("-").reverse().join("/");
      etiqueta.textContent = nomeModo(modo.value);
      resumo.textContent = [...produtos, dia, modo.value !== "retirada" && veiculo.lastChild.value, c.status]
        .filter(Boolean).join(" · ");
    };
    caixa.addEventListener("input", resumir);
    caixa.addEventListener("change", resumir);
    painel.addEventListener("close", resumir);
    resumir();
    modo.onchange = ajustar;
    ajustar();
    const obs = campo("Observação da carga", "text", c.observacao, 280);
    const localizacao = campo("Localização (endereço ou link do mapa)", "text", c.localizacao, 500);
    let contato = null;
    if (usaContato) {
      const padrao = c.id ? c.contato : (c.contato ?? contatoCliente);
      contato = campo("Contato de quem recebe (nome e telefone)", "text", padrao, 120);
      const input = contato.lastChild;
      input.classList.add("contato-recebe");
      input.autocomplete = "off";
      if (!c.id && padrao) input.dataset.auto = "1";
      input.addEventListener("input", () => { delete input.dataset.auto; });
    }
    const docs = elemento("div", "entregas-documentos");
    const documentos = [];
    function anexar(doc) {
      const linha = elemento("div", "entregas-acoes");
      if (c.id && (c.documentos || []).some(d => d.id === doc.id)) mostrarDownloads(linha, c.id, [doc]);
      else linha.append(elemento("span", "", doc.nome));
      const numero = campo("Número " + doc.tipo, "text", doc.numero, 20);
      numero.lastChild.readOnly = !!doc.numero && /\.xml$/i.test(doc.nome);
      numero.lastChild.pattern = "[0-9]{1,20}";
      numero.lastChild.required = true;
      numero.lastChild.inputMode = "numeric";
      numero.lastChild.oninput = () => { doc.numero = numero.lastChild.value.trim(); };
      documentos.push(doc);
      linha.append(numero);
      const detalhes = [doc.chave && "Chave: " + doc.chave, doc.valor && "Valor: " + doc.valor,
        doc.peso && "Peso bruto (kg): " + doc.peso].filter(Boolean);
      if (detalhes.length) linha.append(elemento("span", "t-nota", detalhes.join(" · ")));
      if (!encerrada) linha.append(botao("Remover documento", () => {
        documentos.splice(documentos.indexOf(doc), 1);
        linha.remove();
      }));
      docs.append(linha);
    }
    caixa.append(itens, mais, data, aviso, rotulo, veiculo, munck, obs, localizacao, ...(contato ? [contato] : []), docs);
    (c.documentos || []).forEach(anexar);
    if (encerrada) caixa.append(elemento("span", "marcacao", c.status));
    else {
      for (const tipo of ["NF", "CT-e"]) {
        const arquivo = campo("Adicionar " + tipo + " (XML ou PDF)", "file");
        const input = arquivo.lastChild;
        input.accept = ".xml,.pdf";
        input.onchange = async () => {
          const file = input.files[0];
          if (!file) return;
          uploads++;
          input.disabled = true;
          atualizarBotoesSalvar();
          try {
            const params = new URLSearchParams({tipo});
            const r = await fetch(api + "/documentos?" + params, {method: "POST", body: file,
              headers: {"Content-Type": "application/octet-stream", "X-Arquivo": encodeURIComponent(file.name)}});
            const doc = await r.json();
            if (!r.ok) throw doc;
            if (!caixa.isConnected) return;
            const normal = s => s.trim().replace(/\s+/g, " ").toLocaleLowerCase("pt-BR");
            const cliente = $("cliente").value;
            if (doc.cliente && cliente.trim() && normal(doc.cliente) !== normal(cliente))
              throw {erro: "Confira o destinatário da nota e o cliente da carga."};
            if (documentos.some(d => (doc.chave && d.chave === doc.chave) || (doc.sha256 && d.sha256 === doc.sha256))) return;
            anexar(doc);
            if (tipo === "NF" && doc.cliente && !$("cliente").disabled && !$("cliente").value.trim()) {
              $("cliente").value = doc.cliente;
              buscar();
            }
            if (tipo === "NF" && doc.itens?.length) {
              const preenchidos = itensDe(itens).filter(i => i.produto || i.quantidade);
              preencherItens(itens, preenchidos.concat(doc.itens));
              resumir();
            }
            $("aviso").textContent = "";
          } catch (erro) { falhou(erro); }
          finally { input.disabled = false; input.value = ""; uploads--; atualizarBotoesSalvar(); }
        };
        caixa.append(arquivo);
      }
      const remover = botao("Remover carga", () => {
        painel.close();
        linha.remove();
        atualizarCargas();
        $("mais-carga").focus();
      });
      remover.classList.add("remover-carga");
      caixa.append(remover);
      const salvarCarga = elemento("button", "botao botao--acao salvar-carga", "Salvar");
      salvarCarga.type = "button";
      salvarCarga.onclick = () => {
        salvarPeloEditor = true;
        try { form.requestSubmit($("salvar")); }
        finally { salvarPeloEditor = false; }
      };
      const fechar = painel.querySelector(".fechar");
      fechar.before(salvarCarga);
      fechar.autofocus = true;
      modelos.set(caixa, () => ({
        ...(c.id ? {id: c.id} : {}), itens: itensDe(itens), data_prevista: data.lastChild.value,
        aviso_manual: diaAviso.value || null, modo: modo.value,
        veiculo: modo.value === "retirada" ? "" : veiculo.lastChild.value,
        montagem: modo.value !== "retirada" && montagem.checked, observacao: obs.lastChild.value, localizacao: localizacao.lastChild.value, documentos,
        ...(contato ? {contato: contato.lastChild.value} : {})
      }));
    }
    atualizarCargas();
    atualizarBotoesSalvar();
  }

  function limpar() {
    edicao = null;
    pedidoId = crypto.randomUUID();
    busca++;
    clienteId = null;
    contatoCliente = "";
    form.reset();
    $("clientes").replaceChildren();
    $("cliente").disabled = $("livre").disabled = false;
    $("cliente").setCustomValidity("");
    $("titulo-form").textContent = "Programar entrega";
    $("salvar").textContent = "Programar";
    $("sair-edicao").hidden = true;
    $("cargas").replaceChildren();
    adicionarCarga({});
  }

  async function editar(id) {
    const grupo = await gsPedir("GET", api + "/" + id + "/cargas");
    limpar();
    edicao = {id, versoes: grupo.versoes};
    clienteId = grupo.cliente_id;
    $("cliente").value = grupo.cliente;
    $("livre").checked = !clienteId;
    $("obs-geral").value = grupo.observacao_geral || "";
    $("cargas").replaceChildren();
    grupo.cargas.forEach(adicionarCarga);
    $("cliente").disabled = $("livre").disabled = !!$("cargas").querySelector("fieldset:disabled");
    $("titulo-form").textContent = "Editar entrega";
    $("salvar").textContent = "Salvar alterações";
    $("sair-edicao").hidden = false;
    $("titulo-form").focus();
  }

  $("selecionar-semana").onsubmit = ev => { ev.preventDefault(); carregar().catch(falhou); };
  $("mais-carga").onclick = () => {
    // 04/12/2026 (P-JD-01, pedido do Qxdonó): data e contato da carga seguinte vêm da última carga preenchida.
    const anteriores = [...$("cargas").querySelectorAll(".entregas-carga")];
    const ultima = anteriores[anteriores.length - 1];
    const dia = ultima?.querySelector('input[type="date"]')?.value;
    const recebe = ultima?.querySelector("input.contato-recebe")?.value.trim();
    adicionarCarga({...(dia ? {data_prevista: dia, sugerida: true} : {}), ...(recebe ? {contato: recebe} : {})});
  };
  $("sair-edicao").onclick = limpar;
  $("cliente").oninput = $("livre").onchange = buscar;
  form.addEventListener("invalid", ev => {
    if ([...form.elements].find(el => el.willValidate && !el.validity.valid) !== ev.target) return;
    const painel = ev.target.closest("dialog");
    const atual = form.querySelector("dialog[open]");
    if (painel === atual) return;
    if (atual) atual.close();
    if (painel) painel.showModal();
    ev.target.focus();
  }, true);
  form.onsubmit = async ev => {
    ev.preventDefault();
    if (uploads || salvando) return;
    if (!clienteId && !$("livre").checked) {
      form.querySelector("dialog[open]")?.close();
      $("cliente").setCustomValidity("Selecione o cliente da base ou marque “não está na base”.");
      $("cliente").reportValidity();
      return;
    }
    const cargas = [...$("cargas").querySelectorAll(".entregas-carga")].filter(el => modelos.has(el)).map(el => modelos.get(el)());
    const corpo = {cliente_id: clienteId, cliente: $("cliente").value, observacao_geral: $("obs-geral").value, cargas};
    if (edicao) corpo.versoes = edicao.versoes;
    else corpo.pedido_id = pedidoId;
    const peloEditor = salvarPeloEditor;
    const idEmEdicao = edicao?.id;
    const confirmacao = $("confirmacao-entrega");
    confirmacao.textContent = "";
    $("aviso").textContent = "";
    const painel = form.querySelector("dialog[open]");
    painel?.querySelector('[role="alert"]')?.remove();
    salvando = true;
    atualizarBotoesSalvar();
    try {
      const nova = !edicao, contatoAntes = contatoCliente;
      const salvo = await gsPedir("POST", idEmEdicao ? api + "/" + idEmEdicao + "/editar" : api, corpo);
      painel?.close();
      limpar();
      confirmacao.textContent = "Programação salva.";
      if (peloEditor) {
        try { await editar(idEmEdicao ?? salvo.id); }
        catch (_) { $("aviso").textContent = "Não foi possível reabrir a programação salva para editar."; }
        confirmacao.focus();
      } else if (nova) {
        clienteId = corpo.cliente_id;
        contatoCliente = contatoAntes;
        const recebe = $("cargas").querySelector("input.contato-recebe");
        if (recebe && contatoAntes) { recebe.value = contatoAntes; recebe.dataset.auto = "1"; }
        $("cliente").value = corpo.cliente;
        $("livre").checked = !clienteId;
        const data = $("cargas").querySelector('input[type="date"]');
        data.value = cargas[0].data_prevista;
        data.dispatchEvent(new Event("input", {bubbles: true}));
      }
      await carregar();
    } catch (erro) { falhou(erro); }
    finally { salvando = false; atualizarBotoesSalvar(); }
  };
  carregar().catch(falhou);
  listasEntregas.then(listas => {
    if (Array.isArray(listas?.veiculos)) $("veiculos").append(...listas.veiculos.map(v => new Option(v, v)));
  });
})();
