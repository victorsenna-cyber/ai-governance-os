(function () {
  "use strict";
  const porId = id => document.getElementById(id);
  // 26/11/2026: aba com dado no banco (carga R6 do ERP) troca o "aguardando" pelos números, com a marca de fonte
  const COM_DADO = ["receber", "pagar", "faturado", "executivo"];
  const reais = v => v == null ? "—" : Number(v).toLocaleString("pt-BR", {style: "currency", currency: "BRL"});
  const dataBR = s => s ? s.slice(8, 10) + "/" + s.slice(5, 7) + "/" + s.slice(0, 4) : "—";
  function preencher(id, d, medidas) {
    if (id === "executivo") {
      mostrarExecutivo(d, medidas);
      return;
    }
    if (d.trocas && d.trocas.length) mostrarTrocas(d.trocas, medidas);
    window.gsMarcarFonte(porId("area-fonte"), "ERP", d.fonte, "aguardando a leitura");
    if (d.n === 0 && d.fonte?.quando && !d.excluidos_banco?.n) {
      medidas.querySelector("tbody td").textContent = "Nenhum lançamento nesse período.";
      porId("area-estado").querySelectorAll("h2, p").forEach(el => { el.hidden = true; });
    }
    if (!d.n && !d.excluidos_banco?.n) return;
    const tabela = medidas.querySelector("table"), corpo = tabela.tBodies[0];
    corpo.textContent = "";
    for (const linha of d.linhas) {
      const tr = corpo.insertRow();
      linha.forEach((v, i) => {
        const td = tr.insertCell(), tipo = d.tipos[i];
        td.textContent = tipo === "reais" ? reais(v) : tipo === "data" ? dataBR(v) :
          tipo === "dias" ? (v > 0 ? v + " dias" : "em dia") : (v == null || v === "" ? "—" : v);
        if (tipo === "reais" || tipo === "dias") td.className = "num";
      });
    }
    (tabela.caption || tabela.createCaption()).textContent = d.n + (d.n === 1 ? " título" : " linhas") +
      (d.n > d.linhas.length ? " (mostrando " + d.linhas.length + ")" : "") + " · total " + reais(d.total) +
      (id === "pagar" && d.trocas && d.trocas.length && d.total_erp != null ? " em dinheiro · no ERP " + reais(d.total_erp) + " com as trocas" : "") +
      (d.excluidos_banco?.n ? " · créditos bancários excluídos: " + d.excluidos_banco.n + " (" + reais(d.excluidos_banco.total) +
        ") · antes do filtro: " + reais(d.total_erp) : "");
    for (const el of porId("area-estado").querySelectorAll("h2, p")) el.hidden = true;
  }
  const mesesBR = new Intl.DateTimeFormat("pt-BR", {month: "short", year: "numeric", timeZone: "UTC"});
  const mesBR = mes => mesesBR.format(new Date(mes + "-01T00:00:00Z"));
  function linhaMeses(meses, temDado) {
    const lista = el("ul", "executivo-meses");
    for (const mes of meses) {
      const item = el("li");
      item.append(el("span", "t-nota", mesBR(mes.mes)), el("strong", "", temDado ? reais(mes.valor) : "—"));
      lista.append(item);
    }
    return lista;
  }

  function secaoExecutiva(id, titulo, dados, destino) {
    const secao = el("section", "executivo-secao");
    const rotulo = el("h2", "t-secao", titulo);
    rotulo.id = "executivo-" + id;
    secao.setAttribute("aria-labelledby", rotulo.id);
    const cab = el("div", "secao");
    const link = el("a", "botao", "Abrir " + titulo);
    link.href = destino;
    cab.append(rotulo, link);
    const fonte = el("span", "marcacao");
    window.gsMarcarFonte(fonte, "ERP", dados.fonte, "aguardando a data de leitura");
    secao.append(cab, fonte);
    return secao;
  }

  function janelaFaturamento(secao, dados) {
    const meses = dados.meses, janela = 7;
    const paginas = [Math.max(0, meses.length - janela)];
    while (paginas[0] > 0) paginas.unshift(Math.max(0, paginas[0] - janela));
    let pagina = paginas.length - 1;
    if (meses.length < 24) secao.append(el("p", "t-nota", meses.length
      ? "Histórico importado desde " + mesBR(meses[0].mes) + " · " + meses.length + " de 24 meses."
      : "Ainda não há vendas faturadas na janela de 24 meses."));
    if (!meses.length) return;
    const controles = el("div", "executivo-navegar");
    const voltar = el("button", "botao", "Meses anteriores");
    const avancar = el("button", "botao", "Meses seguintes");
    voltar.type = avancar.type = "button";
    const periodo = el("p", "t-nota");
    periodo.setAttribute("aria-live", "polite");
    const conteudo = el("div");
    function render() {
      const inicio = paginas[pagina], visiveis = meses.slice(inicio, inicio + janela);
      conteudo.replaceChildren(linhaMeses(visiveis, true));
      periodo.textContent = mesBR(visiveis[0].mes) + " – " + mesBR(visiveis.at(-1).mes);
      voltar.disabled = pagina === 0;
      avancar.disabled = pagina === paginas.length - 1;
    }
    voltar.onclick = () => { pagina--; render(); };
    avancar.onclick = () => { pagina++; render(); };
    if (meses.length > janela) {
      controles.append(voltar, avancar);
      secao.append(controles);
    }
    secao.append(periodo, conteudo);
    render();
  }

  function parcelasLongas(pagar, depois) {
    const detalhes = el("details", "painel-expandir executivo-expandir");
    const resumo = el("summary", "botao", "Ver mais");
    resumo.setAttribute("aria-label", "Ver mais · lançamentos acima de dois anos");
    detalhes.append(resumo, el("h3", "t-secao", "Lançamentos acima de dois anos"),
      el("p", "t-nota", "A partir de " + dataBR(depois)));
    if (!pagar.longo_prazo.length) {
      detalhes.append(el("p", "t-nota", pagar.n || pagar.fonte?.quando
        ? "Nenhum título em aberto nesse período." : "Aguardando títulos do ERP."));
      return detalhes;
    }
    const rolagem = el("div", "area-tabela");
    rolagem.tabIndex = 0;
    rolagem.setAttribute("role", "region");
    rolagem.setAttribute("aria-label", "Títulos a pagar acima de dois anos");
    const tabela = el("table"), cab = tabela.createTHead().insertRow();
    for (const coluna of ["Vencimento", "Contraparte", "Documento", "Saldo em aberto"]) {
      const th = el("th", coluna === "Saldo em aberto" ? "num" : "", coluna); th.scope = "col"; cab.append(th);
    }
    const corpo = tabela.createTBody();
    for (const titulo of pagar.longo_prazo) {
      const linha = corpo.insertRow();
      for (const v of [dataBR(titulo.vencimento), titulo.contraparte, titulo.documento || "—"]) linha.insertCell().textContent = v;
      const saldo = linha.insertCell(); saldo.className = "num"; saldo.textContent = reais(titulo.saldo);
    }
    rolagem.append(tabela); detalhes.append(rolagem);
    return detalhes;
  }

  function mostrarExecutivo(d, medidas) {
    const caixa = medidas.querySelector('a[href="/areas/fluxo"]');
    medidas.className = "executivo-periodos";
    const fat = secaoExecutiva("faturado", "Faturamento", d.faturado, "/areas/faturado");
    janelaFaturamento(fat, d.faturado);
    const rec = secaoExecutiva("receber", "A receber", d.receber, "/areas/receber");
    const excluidos = d.receber.excluidos_banco;
    rec.append(el("p", "t-nota", "Próximos seis meses · desde " + dataBR(d.inicio)),
      linhaMeses(d.receber.meses, d.receber.n || excluidos?.n || d.receber.fonte?.quando));
    if (excluidos?.n) rec.append(el("p", "t-nota", "Créditos bancários excluídos · " + excluidos.n +
      " (" + reais(excluidos.total) + ")"));
    const pag = secaoExecutiva("pagar", "A pagar", d.pagar, "/areas/pagar");
    const meses = d.pagar.meses, temDado = d.pagar.n || d.pagar.fonte?.quando;
    pag.append(el("p", "t-nota", "Próximos seis meses · desde " + dataBR(d.inicio)), linhaMeses(meses.slice(0, 6), temDado));
    const mais = el("details", "painel-expandir executivo-expandir");
    const resumo = el("summary", "botao", "Ver mais");
    resumo.setAttribute("aria-label", "Ver mais · até dois anos");
    mais.append(resumo, el("h3", "t-secao", "Até dois anos"));
    for (let i = 6; i < meses.length; i += 6) mais.append(linhaMeses(meses.slice(i, i + 6), temDado));
    mais.append(parcelasLongas(d.pagar, d.apos_dois_anos));
    pag.append(mais);
    medidas.replaceChildren(fat, rec, pag);
    if (caixa) {
      caixa.className = "botao";
      caixa.textContent = "Caixa projetado";
      medidas.append(caixa);
    }
    porId("area-estado").hidden = true;
  }

  // 27/11/2026 (migração 0010): acertos por troca. O que se paga em produto, combustível ou material sai da lista em
  // dinheiro e fica condensado aqui, um por acerto (Fretes Jorge, fornecedor 481). Clicar abre cada lançamento do
  // ERP, com observação, e o que já foi entregue em troca. Quem registra: dono, gestão e financeiro (eu.pode.troca).
  const FORMA = {produto: "em produto", combustivel: "em combustível", material: "em material", servico: "em serviço"};
  const SITUACAO = {aberto: "em aberto no ERP", parcial: "parcial no ERP", pago: "baixado no ERP", renegociado: "renegociado"};
  let podeTroca = false, aberto = new Set();
  const el = (tag, classe, texto) => { const e = document.createElement(tag); if (classe) e.className = classe; if (texto != null) e.textContent = texto; return e; };
  function recarregar() {
    const id = location.pathname.split("/").pop();
    window.gsPedir("GET", "/api/area/" + id).then(d => mostrarTrocas(d.trocas || [], porId("area-medidas"))).catch(() => {});
  }
  function campo(rotulo, nome, tipo, obrigatorio) {
    const c = el("div", "campo"), l = el("label", null, rotulo), i = el("input");
    i.name = nome; i.type = tipo || "text"; i.id = "troca-" + nome + "-" + Math.random().toString(36).slice(2, 7);
    l.htmlFor = i.id; if (obrigatorio) i.required = true;
    c.append(l, i); return c;
  }
  function tabelaDe(colunas, linhas, rotulo) {
    const caixa = el("div", "area-tabela"), t = el("table");
    caixa.tabIndex = 0; t.setAttribute("aria-label", rotulo);
    const cab = t.createTHead().insertRow();
    for (const c of colunas) { const th = el("th", null, c); th.scope = "col"; cab.append(th); }
    const corpo = t.createTBody();
    for (const l of linhas) {
      const tr = corpo.insertRow();
      for (const v of l) { const td = tr.insertCell(); if (v instanceof Node) td.append(v); else td.textContent = v == null || v === "" ? "—" : v; }
    }
    caixa.append(t); return caixa;
  }
  function observacao(l, dizer) {
    const caixa = el("div", "troca__obs");
    caixa.append(el("span", null, l.observacao || "—"));
    if (!podeTroca) return caixa;
    const b = el("button", "botao botao--fantasma", l.observacao ? "Editar" : "Anotar"); b.type = "button";
    b.addEventListener("click", () => {
      const f = el("form", "troca__obs-form"), i = el("input");
      i.value = l.observacao || ""; i.maxLength = 300; i.setAttribute("aria-label", "Observação do lançamento " + (l.documento || ""));
      const ok = el("button", "botao", "Salvar"); ok.type = "submit";
      f.append(i, ok); caixa.replaceChildren(f); i.focus();
      f.addEventListener("submit", ev => {
        ev.preventDefault(); ok.disabled = true;
        window.gsPedir("POST", "/api/troca/lancamento/" + l.id + "/observacao", {texto: i.value})
          .then(() => { dizer("Observação gravada.", "ok"); recarregar(); })
          .catch(j => { ok.disabled = false; dizer(j.erro || "não foi; tente de novo", "erro"); });
      });
    });
    caixa.append(b); return caixa;
  }
  function acerto(a) {
    const det = el("details", "troca");
    det.open = aberto.has(a.id);
    det.addEventListener("toggle", () => { if (det.open) aberto.add(a.id); else aberto.delete(a.id); });
    const sum = el("summary"), topo = el("span", "troca__nome", a.nome), forma = el("span", "marcacao", FORMA[a.forma] || a.forma);
    const onde = el("span", "troca__onde", (a.sentido === "receber" ? "cliente " : "fornecedor ") + a.codigo_erp + " no ERP · " +
      a.contraparte_erp + " · " + a.n + (a.n === 1 ? " lançamento" : " lançamentos") + (a.de ? " · " + dataBR(a.de) + " a " + dataBR(a.ate) : ""));
    const saldo = el("span", "troca__saldo"), sb = el("b", null, reais(a.saldo)), ss = el("small", null, a.sem_valor ? "saldo · " + a.sem_valor + " entrega sem valor" : "saldo a acertar");
    saldo.append(sb, ss);
    sum.append(topo, forma, onde, saldo);
    det.append(sum);
    const corpo = el("div", "troca__corpo"), aviso = el("p", "aviso");
    aviso.setAttribute("role", "status");
    const dizer = (t, sinal) => { aviso.textContent = t || ""; if (sinal) aviso.dataset.sinal = sinal; else delete aviso.dataset.sinal; };
    corpo.append(el("p", "t-nota", a.regra));
    const fichas = el("div", "fichas");
    for (const [nome, valor, estado, sinal] of [
      ["Lançado no ERP", reais(a.devido), "ERP · " + a.n + " lançamentos", "info"],
      ["Já acertado " + (FORMA[a.forma] || ""), reais(a.quitado), a.movimentos.length + " registro" + (a.movimentos.length === 1 ? "" : "s"), "ok"],
      ["Saldo", reais(a.saldo), a.saldo > 0 ? "falta acertar" : "acertado", a.saldo > 0 ? "atencao" : "ok"]]) {
      const f = el("div", "ficha"); f.dataset.sinal = sinal;
      f.append(el("span", "ficha__nome", nome), el("span", "ficha__valor", valor), el("span", "ficha__estado", estado));
      fichas.append(f);
    }
    corpo.append(fichas);
    corpo.append(el("h3", "t-secao", "Lançamentos"));
    corpo.append(a.lancamentos.length ? tabelaDe(["Emissão", "Vencimento", "Documento", "Tipo", "Valor", "No ERP", "Observação"],
      a.lancamentos.map(l => [dataBR(l.emissao), dataBR(l.vencimento), l.documento, l.tipo, reais(l.valor), SITUACAO[l.situacao] || l.situacao, observacao(l, dizer)]),
      "Lançamentos de " + a.nome) : el("p", "vazio", "Nenhum lançamento deste acerto no último relatório do ERP."));
    corpo.append(el("h3", "t-secao", "Entregue em troca"));
    corpo.append(a.movimentos.length ? tabelaDe(["Data", "O quê", "Valor", "Fonte", "Observação", ""],
      a.movimentos.map(m => {
        let apagar = "";
        if (podeTroca) {
          apagar = el("button", "botao botao--fantasma", "Apagar"); apagar.type = "button";
          apagar.addEventListener("click", () => {
            if (!confirm("Apagar o registro de " + dataBR(m.data) + " (" + m.o_que + ")?")) return;
            window.gsPedir("POST", "/api/troca/movimento/" + m.id + "/apagar").then(() => { dizer("Apagado.", "ok"); recarregar(); })
              .catch(j => dizer(j.erro || "não foi; tente de novo", "erro"));
          });
        }
        return [dataBR(m.data), m.o_que, m.valor == null ? "a confirmar" : reais(m.valor), m.fonte, m.observacao, apagar];
      }), "Entregue em troca em " + a.nome) : el("p", "vazio", "Nada registrado ainda do que já foi entregue em troca."));
    if (podeTroca) {
      const f = el("form", "troca__form");
      f.append(campo("Data da entrega", "data", "date", true), campo("O que foi entregue", "o_que", "text", true),
        campo("Valor equivalente (R$)", "valor", "text", false), campo("Fonte (quem disse, nota, comprovante)", "fonte", "text", true),
        campo("Observação", "observacao", "text", false));
      f.elements.valor.inputMode = "decimal"; f.elements.valor.placeholder = "vazio = a confirmar";
      const ok = el("button", "botao", "Registrar entrega"); ok.type = "submit";
      f.append(ok);
      f.addEventListener("submit", ev => {
        ev.preventDefault(); ok.disabled = true;
        const corpoPedido = {}; for (const n of ["data", "o_que", "valor", "fonte", "observacao"]) corpoPedido[n] = f.elements[n].value;
        window.gsPedir("POST", "/api/troca/" + a.id + "/movimento", corpoPedido)
          .then(() => { dizer("Registrado.", "ok"); recarregar(); })
          .catch(j => { ok.disabled = false; dizer(j.erro || "não foi; tente de novo", "erro"); });
      });
      corpo.append(f);
    }
    corpo.append(aviso);
    det.append(corpo);
    return det;
  }
  function mostrarTrocas(lista, medidas) {
    let caixa = porId("trocas");
    if (!caixa) {
      caixa = el("section", "trocas"); caixa.id = "trocas";
      caixa.setAttribute("aria-labelledby", "trocas-titulo");
      medidas.before(caixa);
    }
    const titulo = el("h2", "t-secao", "Acertos por troca"); titulo.id = "trocas-titulo";
    caixa.replaceChildren(titulo, el("p", "t-nota", "Pagos em produto, combustível ou material: não entram no caixa nem no total em dinheiro abaixo. Toque para ver cada lançamento."),
      ...lista.map(acerto));
  }
  function mostrarJuridico(dados, medidas) {
    const calendario = dados.calendario;
    const quadro = el("div", "area-tabela");
    quadro.tabIndex = 0;
    const tabela = el("table");
    tabela.createCaption().textContent = "Calendário de obrigações";
    const cab = tabela.createTHead().insertRow();
    for (const coluna of calendario.colunas) {
      const th = el("th", "", coluna);
      th.scope = "col";
      cab.append(th);
    }
    const corpo = tabela.createTBody();
    for (const linha of calendario.linhas) {
      const tr = corpo.insertRow();
      for (const valor of linha) tr.insertCell().textContent = valor;
    }
    quadro.append(tabela);
    if (calendario.nota) medidas.append(el("p", "t-nota", calendario.nota));
    medidas.append(quadro, el("h2", "t-secao", "Dossiês"));
    if (!dados.dossies.length) medidas.append(el("p", "t-nota", "Nenhum dossiê cadastrado."));
    for (const dossie of dados.dossies) {
      const item = el("details", "juridico-dossie");
      item.append(el("summary", "", dossie.titulo), el("pre", "", dossie.texto));
      medidas.append(item);
    }
  }
  window.gsEu.then(async eu => {
    podeTroca = !!(eu.pode && eu.pode.troca);
    const id = location.pathname.split("/").pop();
    const aba = eu.areas.find(a => a.id === id);
    if (!aba) throw new Error("Seu acesso não abre esta tela. Fale com o administrador do sistema.");
    document.title = aba.nome + " · Sistema Qxfaby";
    porId("area-grupo").textContent = aba.grupo;
    porId("area-titulo").textContent = aba.nome;
    if (id === "juridico") {
      const dados = await gsPedir("GET", "/api/area/juridico");
      const medidas = porId("area-medidas");
      medidas.className = "juridico";
      mostrarJuridico(dados, medidas);
      medidas.hidden = false;
      porId("area-aviso").textContent = "";
      return;
    }
    if (id === "clientes") {
      // 28/11/2026 (0014, mapa de clientes): a área mora em clientes.js (mapa, lista e ficha); aqui só o carregamento.
      await new Promise((ok, falha) => document.head.append(Object.assign(document.createElement("script"),
        {src: "/clientes.js", onload: ok, onerror: () => falha(new Error("A tela de clientes não carregou. Recarregue."))})));
      await window.gsClientes(eu, porId("area-medidas"));
      porId("area-aviso").textContent = "";
      return;
    }
    window.gsMarcarFonte(porId("area-fonte"), aba.fonte, null, "aguardando dados");
    porId("area-liberar").textContent = aba.liberar;
    porId("area-estado").hidden = false;
    const medidas = porId("area-medidas");
    if (id === "executivo") {
      for (const [chave, nome] of [["faturado", "Faturamento"], ["fluxo", "Caixa projetado"], ["receber", "A receber"], ["pagar", "A pagar"]]) {
        const destino = eu.areas.find(a => a.id === chave);
        if (!destino) continue;
        const item = document.createElement("a");
        item.href = "/areas/" + chave;
        const rotulo = document.createElement("span");
        rotulo.className = "t-rotulo";
        rotulo.textContent = nome;
        const valor = document.createElement("b");
        valor.textContent = "—";
        const fonte = document.createElement("small");
        fonte.textContent = "Aguardando dado de " + destino.fonte;
        item.append(rotulo, valor, fonte);
        medidas.append(item);
      }
    } else {
      medidas.className = "area-tabela";
      medidas.tabIndex = 0;
      const tabela = document.createElement("table");
      tabela.setAttribute("aria-label", aba.nome);
      const cab = tabela.createTHead().insertRow();
      for (const coluna of aba.colunas) {
        const th = document.createElement("th");
        th.scope = "col"; th.textContent = coluna; cab.append(th);
      }
      const corpo = tabela.createTBody();
      if (id === "fluxo" || id === "dre") {
        const fluxo = id === "fluxo";
        tabela.createCaption().textContent = fluxo ? "Projeção de 13 semanas · aguardando saldo inicial e títulos" : "Regime de caixa · PJ · aguardando corte e classificação";
        const linhas = fluxo ? Array.from({length: 13}, (_, n) => "Semana " + (n + 1)) :
          ["Receita bruta", "Deduções", "Custo de produção", "Despesas operacionais", "Despesas administrativas", "Despesas financeiras", "Receitas financeiras", "Imposto sobre o lucro"];
        for (const nome of linhas) {
          const linha = corpo.insertRow();
          aba.colunas.forEach((_, i) => { linha.insertCell().textContent = i === (fluxo ? 0 : 1) ? nome : "—"; });
        }
      } else {
        const celula = corpo.insertRow().insertCell();
        celula.colSpan = aba.colunas.length;
        celula.textContent = porId("area-fonte").textContent;
      }
      medidas.append(tabela);
      if (id === "saida-cargas" && eu.pode.entregas) {
        const entregas = document.createElement("a");
        entregas.className = "botao"; entregas.href = "/entregas"; entregas.textContent = "Entregas";
        medidas.after(entregas);
        const agenda = await gsPedir("GET", "/api/entregas?dias=7");
        const cargas = (agenda.dias || []).flatMap(dia => dia.itens);
        if (cargas.length) {
          corpo.replaceChildren();
          window.gsMarcarFonte(porId("area-fonte"), aba.fonte, agenda.fonte, "aguardando a data de leitura");
          for (const carga of cargas) {
            const itens = carga.itens?.length ? carga.itens : [carga];
            for (const item of itens) {
              const linha = corpo.insertRow();
              for (const valor of [item.quantidade, item.produto, carga.veiculo]) linha.insertCell().textContent = valor ?? "—";
            }
          }
        }
      }
    }
    medidas.hidden = false;
    if (COM_DADO.includes(id)) {
      try {
        const dados = await window.gsPedir("GET", "/api/area/" + id);
        preencher(id, dados, medidas);
      } catch (erro) {
        const aviso = porId("area-aviso");
        aviso.dataset.sinal = "erro";
        aviso.textContent = erro.erro || "A leitura desta área não carregou. Recarregue a tela.";
        window.gsMarcarFonte(porId("area-fonte"), "ERP", {status:"erro"}, "aguardando leitura");
        medidas.hidden = true;
        return;
      }
    }
    porId("area-aviso").textContent = "";
  }).catch(e => {
    const aviso = porId("area-aviso");
    aviso.dataset.sinal = "erro";
    aviso.textContent = e.erro || e.message || "Falha ao consultar";
  });
})();
