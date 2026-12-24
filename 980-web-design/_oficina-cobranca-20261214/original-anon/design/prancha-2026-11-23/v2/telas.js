"use strict";

// O conteúdo de cada detalhe permanece no mesmo nó durante toda a demonstração.
const detalhesDaTela = document.createElement("dialog");
detalhesDaTela.className = "inspetor";
detalhesDaTela.setAttribute("aria-labelledby", "nome-do-detalhe");
detalhesDaTela.innerHTML = '<header><h2 id="nome-do-detalhe" class="t-secao"></h2><button type="button" class="fechar" aria-label="Fechar" title="Fechar"><svg class="ico" viewBox="0 0 24 24" aria-hidden="true"><path d="m6 6 12 12M18 6 6 18"/></svg></button></header><div class="conteudo-detalhe"></div>';
document.body.append(detalhesDaTela);
const miolo = detalhesDaTela.querySelector(".conteudo-detalhe");
const fechar = detalhesDaTela.querySelector(".fechar");
let acionador;


function abrirDetalhe(botao, titulo, conteudo) {
  acionador = botao;

  miolo.replaceChildren(...conteudo);
  detalhesDaTela.querySelector("h2").textContent = titulo;
  detalhesDaTela.showModal();
  miolo.scrollTop = 0;
  fechar.focus();
}
fechar.addEventListener("click", () => detalhesDaTela.close());
detalhesDaTela.addEventListener("close", () => {
  miolo.replaceChildren();
  acionador.setAttribute("aria-expanded", "false");
  acionador.focus();
});

function linhaDeDetalhe(detalhes, contexto = "") {
  const resumo = detalhes.querySelector("summary");
  const titulo = resumo.querySelector("strong")?.textContent || resumo.textContent.trim();
  const entrada = elemento("button", "linha-detalhe");
  entrada.type = "button";
  entrada.setAttribute("aria-haspopup","dialog");
  entrada.setAttribute("aria-expanded","false");
  // O resumo de carga também é o destino das atualizações do formulário.
  // A mesma referência recebe as edições das cargas e alimenta a linha ao fechar.
  const atualizar = () => {
    entrada.replaceChildren(...[...resumo.childNodes].map(no => no.cloneNode(true)));
    if (detalhes.classList.contains("painel-carga")) entrada.classList.add("linha-carga");
  };
  atualizar();
  const conteudo = [...detalhes.childNodes].filter(no => no !== resumo);
  const nome = [titulo, contexto].filter(Boolean).join(" · ");
  if (contexto) entrada.setAttribute("aria-label", nome);
  entrada.onclick = () => {
    entrada.setAttribute("aria-expanded","true");
    abrirDetalhe(entrada,nome,conteudo);
    if (detalhes.classList.contains("painel-carga")) miolo.append(elemento("small","marcacao","programação · 23/11 07:40"));
  };
  detalhes.replaceWith(entrada);
  detalhesDaTela.addEventListener("close",atualizar);
  return entrada;
}

function prepararEntregas() {
  const form = id("programar");
  const dadosCliente = painel("Cliente",id("cliente").value);
  const inicio = form.firstElementChild;
  inicio.before(dadosCliente);
  dadosCliente.append(inicio,id("clientes"),um("#programar > .entregas-opcao"),id("obs-geral").parentElement);
  id("cliente").oninput = () => { dadosCliente.querySelector(".resumo-dado").textContent = id("cliente").value; };

  todos(".painel-carga").forEach(caixa => linhaDeDetalhe(caixa));
  const dias = [...id("semana").children];
  const seletor = elemento("div","dias");
  seletor.setAttribute("role","group");
  seletor.setAttribute("aria-label","Semana");
  id("semana").before(seletor);
  const botoes = dias.map((dia,i) => {
    const titulo = dia.querySelector("h2").textContent;
    const [semana,data] = titulo.split(", ");
    const botaoDia = elemento("button","dia");
    botaoDia.type = "button";
    botaoDia.setAttribute("aria-label",titulo);
    botaoDia.setAttribute("aria-controls","programacao-dia-" + i);
    dia.id = "programacao-dia-" + i;
    botaoDia.append(elemento("small","",semana.slice(0,3)),elemento("b","",data.slice(0,2)));
    seletor.append(botaoDia);
    botaoDia.onclick = () => selecionar(i);
    return botaoDia;
  });
  function selecionar(indice) {
    dias.forEach((dia,i) => {
      dia.hidden = indice !== i;
      botoes[i].setAttribute("aria-pressed",String(i === indice));
    });
  }
  selecionar(0);
  const semana = id("selecionar-semana");
  const escolha = envolver(semana,"Semana a partir de","23–29/11");
  escolha.classList.add("escolha-semana");
  const faixa = elemento("div","referencia");
  faixa.append(elemento("span","t-rotulo","Semana a partir de"),elemento("strong","","23/11"),elemento("small","","programação · 23/11 07:40"));
  destaque.append(faixa);
}

function prepararHoje() {
  const lista = id("entregas-dia");
  const grade = elemento("div","cabecalho-fila");
  grade.append(elemento("span","","Cliente"),elemento("span","","Produto"),elemento("span","","Quantidade"));
  lista.before(grade);
  if (lista.dataset.estado) grade.hidden = true;
  if (lista.dataset.estado === "erro") {
    um(".medida b").textContent = "—";
    id("kpi-atrasadas").textContent = "—";
    lista.setAttribute("aria-busy","false");
  }
  if (lista.dataset.estado === "carregando") {
    const esqueleto = elemento("div","leitura-pendente");
    esqueleto.setAttribute("aria-hidden","true");
    for (let i = 0; i < 3; i++) esqueleto.append(elemento("i"));
    lista.firstElementChild.append(esqueleto);
  }
  um(".medida").setAttribute("aria-live","polite");
  for (const linha of lista.querySelectorAll("li.item")) {
    const nome = linha.querySelector(".item__o-que");
    const texto = linha.querySelector(".item__onde").textContent.split(" · ");
    const ficha = elemento("div","ficha-item");
    const qtd = elemento("span","qtd",texto.pop());
    qtd.setAttribute("aria-label","Quantidade " + qtd.textContent);
    nome.parentElement.replaceWith(ficha);
    ficha.append(nome,elemento("span","produto",texto.join(" · ")),qtd);
  }
}

function prepararLigar() {
  for (const linha of todos("#pendentes .ligar__item")) {
    const cliente = linha.querySelector(".item__o-que").textContent;
    const comandos = elemento("div","acoes-fila");
    const resultado = linhaDeDetalhe(linha.querySelector(".painel"), cliente);
    const historico = linhaDeDetalhe(linha.querySelector(".ligar__detalhe"), cliente);
    comandos.append(historico,resultado);
    linha.append(comandos);
  }
  for (const painel of todos(".pilha + .pilha > details")) linhaDeDetalhe(painel);
}

function prepararMais() {
  const pilhas = todos(".colunas > .pilha");
  for (const pilha of pilhas) {
    for (const painel of [...pilha.children]) {
      if (painel.open) {
        painel.classList.add("preferencia");
      } else {
        const linha = linhaDeDetalhe(painel);
        if (linha.textContent.includes("Conectado")) linha.classList.add("ligado");
      }
    }
  }
}
({hoje:prepararHoje,entregas:prepararEntregas,ligar:prepararLigar,mais:prepararMais})[tela]();



