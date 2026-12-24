(function () {
  "use strict";
  const $ = id => document.getElementById(id);
  const api = "/api/entregas";
  const form = $("programar");
  let clienteId = null, busca = 0, temporizador, pode;

  function elemento(tipo, classe, texto) {
    const el = document.createElement(tipo);
    if (classe) el.className = classe;
    if (texto != null) el.textContent = texto;
    return el;
  }

  function falhou(erro) {
    $("aviso").textContent = erro.erro || erro.message;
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

  function campo(titulo, tipo, valor, limite) {
    const grupo = elemento("label", "campo", titulo);
    const input = elemento("input");
    input.type = tipo;
    input.value = valor || "";
    if (limite) input.maxLength = limite;
    grupo.append(input);
    return grupo;
  }

  function linha(e, dia) {
    const li = elemento("li", "entregas-linha");
    const local = e.cidade ? " · " + e.cidade : "";
    li.append(elemento("strong", "", e.cliente + local));
    const dados = [[e.quantidade, e.produto].filter(v => v != null).join(" "),
      e.modo === "retirada" ? "cliente retira" : e.veiculo, e.montagem && "monta com Munck"];
    li.append(elemento("span", "", dados.filter(Boolean).join(" · ")));
    if (e.observacao) li.append(elemento("span", "t-nota", e.observacao));
    const finais = {entregue_montado: "Entregue e montado", descarregado: "Descarregado", retirado: "Retirado"};
    if (e.desfecho) li.append(elemento("span", "marcacao", finais[e.desfecho]));
    if (e.origem !== "tela" || e.status === "entregue") return li;

    const acoes = elemento("div", "entregas-acoes");
    async function alterar(acao, corpo) {
      await gsPedir("POST", api + "/" + e.id + "/" + acao, corpo);
      await carregar();
    }
    if (pode.programar) {
      const edicao = elemento("div", "entregas-acoes");
      edicao.hidden = true;
      const data = campo("Data", "date", dia);
      const veiculo = campo("Veículo", "text", e.veiculo, 60);
      veiculo.hidden = e.modo === "retirada";
      veiculo.lastChild.setAttribute("list", "veiculos");
      edicao.append(data, veiculo, botao("Remarcar", () => alterar("remarcar", {
        data_prevista: data.lastChild.value, veiculo: veiculo.lastChild.value
      })));
      acoes.append(botao("Remarcar", () => {
        edicao.hidden = !edicao.hidden;
        if (!edicao.hidden) data.lastChild.focus();
      }), botao("Cancelar", () => alterar("cancelar", {})), edicao);
    }
    if (pode.desfecho) {
      const nota = campo("Como foi", "text", "", 280);
      acoes.append(nota);
      for (const [valor, titulo] of Object.entries(finais)) {
        if (valor === "retirado" && e.modo !== "retirada" || valor === "entregue_montado" && !e.montagem) continue;
        acoes.append(botao(titulo, () => alterar("desfecho", {desfecho: valor, observacao: nota.lastChild.value})));
      }
    }
    if (acoes.childElementCount) li.append(acoes);
    return li;
  }

  function compartilhar(mensagem) {
    const area = elemento("div", "entregas-partilha");
    const caixa = elemento("textarea");
    caixa.readOnly = true;
    caixa.value = mensagem;
    caixa.rows = mensagem.split("\n").length;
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
    area.append(elemento("h3", "t-secao", "Compartilhar a programação"), caixa, acoes);
    return area;
  }

  function bloco(titulo, itens, dia, mensagem) {
    const secao = elemento("section", "cartao");
    const cab = elemento("div", "secao");
    cab.append(elemento("h2", "t-secao", titulo), elemento("span", "marcacao", String(itens.length)));
    secao.append(cab);
    if (!itens.length) cab.append(elemento("span", "t-nota", "nada programado"));
    else {
      const lista = elemento("ul", "lista");
      itens.forEach(e => lista.append(linha(e, dia)));
      secao.append(lista);
      if (mensagem && pode.programar) secao.append(compartilhar(mensagem));
    }
    return secao;
  }

  async function carregar() {
    const agenda = await gsPedir("GET", api + "?dias=7");
    pode = agenda.pode;
    $("programacao").hidden = !pode.programar;
    $("permissao").hidden = pode.programar;
    if (!$("data").value) $("data").value = agenda.dias[1].dia;
    $("atrasadas").hidden = !agenda.atrasadas.length;
    $("atrasadas").replaceChildren(bloco("Atrasadas", agenda.atrasadas));
    $("semana").replaceChildren(...agenda.dias.map(d => bloco(d.rotulo, d.itens, d.dia, d.mensagem)));
    $("vazio").hidden = agenda.dias.some(d => d.itens.length);
    $("aviso").textContent = "";
  }

  function buscar() {
    const atual = ++busca;
    clearTimeout(temporizador);
    clienteId = null;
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
          $("cliente").value = c.nome;
          $("cliente").setCustomValidity("");
          $("clientes").replaceChildren();
        })));
      } catch (erro) { if (atual === busca) falhou(erro); }
    }, 180);
  }

  function modo() {
    const retirada = $("modo").value === "retirada";
    $("veiculo").disabled = $("montagem").disabled = retirada;
    if (retirada) { $("veiculo").value = ""; $("montagem").checked = false; }
  }
  $("modo").onchange = modo;
  $("cliente").oninput = $("livre").onchange = buscar;
  form.onsubmit = async ev => {
    ev.preventDefault();
    if (!clienteId && !$("livre").checked) {
      $("cliente").setCustomValidity("Cliente · não está na base");
      $("cliente").reportValidity();
      return;
    }
    const salvar = form.querySelector("[type=submit]");
    if (salvar.disabled) return;
    salvar.disabled = true;
    const corpo = {cliente_id: clienteId, cliente: $("cliente").value, data_prevista: $("data").value,
      produto: $("produto").value, quantidade: $("quantidade").value, modo: $("modo").value,
      montagem: $("montagem").checked, observacao: $("observacao").value, veiculo: $("veiculo").value};
    try {
      await gsPedir("POST", api, corpo);
      const livre = $("livre").checked;
      form.reset();
      $("cliente").value = corpo.cliente;
      $("data").value = corpo.data_prevista;
      $("livre").checked = livre;
      modo();
      await carregar();
    } catch (erro) { falhou(erro); }
    finally { salvar.disabled = false; }
  };

  carregar().catch(falhou);
  fetch("entregas-listas.json").then(r => r.json()).then(listas => {
    for (const id of ["produtos", "veiculos"]) {
      listas[id].forEach(v => $(id).append(new Option(v, v)));
    }
  }).catch(falhou);
})();
