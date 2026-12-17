"use strict";
const pagina = um(".pagina");
const destaque = um(".destaque");

function elemento(tag, classe, texto) {
  const no = document.createElement(tag);
  if (classe) no.className = classe;
  if (texto) no.textContent = texto;
  return no;
}
function painel(titulo, texto) {
  const detalhes = elemento("details", "painel");
  const resumo = elemento("summary");
  resumo.append(elemento("strong", "", titulo));
  if (texto) resumo.append(elemento("span", "resumo-dado", texto));
  detalhes.append(resumo);
  return detalhes;
}
function envolver(no, titulo, texto) {
  const caixa = painel(titulo, texto);
  no.before(caixa);
  caixa.append(no);
  return caixa;
}
function colunas() {
  const grade = elemento("div","colunas");
  const trabalho = elemento("div","pilha");
  const apoio = elemento("div","pilha");
  grade.append(trabalho, apoio);
  destaque.after(grade);
  return [trabalho, apoio];
}
function metrica(rotulo, valor, origem) {
  const bloco = elemento("div","medida");
  bloco.append(elemento("span","t-rotulo",rotulo),elemento("b","",valor),elemento("small","",origem));
  destaque.append(bloco);
}
function reorganizarHoje() {
  metrica("A entregar","3",fonte);
  um('[data-bloco="entregas"] .kpi').remove();
  const [fila, apoio] = colunas();
  fila.append(um('[data-bloco="entregas"]'));
  apoio.append(um('[data-bloco="entregas"] .kpis'),um('[data-bloco="atencao"]'));
  fila.append(elemento("span","marcacao",fonte));
  todos("#entregas-dia button").forEach(b => b.onclick = () => {
    const marcado = b.textContent === "Entregue";
    b.textContent = marcado ? "Desfazer" : "Entregue";
    const status = b.previousElementSibling;
    status.className = "status status--" + (marcado ? "ok" : "info");
    status.textContent = marcado ? "entregue · Operação 08:15" : "hoje";
    b.closest("li").querySelector(".led").dataset.sinal = marcado ? "ok" : "info";
    um(".medida b").textContent = String(todos("#entregas-dia .status--info").length);
  });
}
function reorganizarEntregas() {
  const [formulario, agenda] = colunas();
  formulario.append(id("programacao"));
  agenda.append(id("selecionar-semana"),id("semana"),elemento("span","marcacao","programação · 23/11 07:40"));
  for (const [i, carga] of todos(".entregas-carga").entries()) {
    const detalhe = envolver(carga,carga.querySelector("legend").textContent,quantidades[i] + " · " + produtos[i]);
    detalhe.classList.add("painel-carga");
    carga.querySelector("legend").className = "somente-leitor";
    detalhe.querySelector("summary").append(elemento("small","","Caminhão " + (i + 1) + " · " + (24 + i) + "/11"));
    const modoCarga = carga.querySelector("select");
    modoCarga.onchange = () => {
      for (const input of [carga.querySelector('input[value^="Caminhão"]'),carga.querySelector('[type=checkbox]')]) input.disabled = modoCarga.value === "Retirada";
    };
  }
  id("programar").append(elemento("span","marcacao","programação · 23/11 07:40"));
}
function reorganizarLigar() {
  metrica("Procurados hoje","0 de 3",crm);
  um(".ligar-resumo").remove();
  const [fila, apoio] = colunas();
  fila.append(id("pendentes").closest("section"));
  for (const nome of ["filtros","consulta"]) {
    const form = id(nome);
    const aba = envolver(form,form.querySelector("button").textContent);
    apoio.append(aba);
  }
  apoio.append(id("retornos"));
  const regra = um(".ligar-regra").parentElement;
  apoio.append(envolver(regra,"Como a lista é feita"));
  regra.querySelector(".secao").remove();
  todos(".ligar__resultado").forEach(grupo => {
    envolver(grupo,"Como foi");
    grupo.querySelector(".ligar__como").remove();
  });
}
function reorganizarMais() {
  const [opcoes, situacoes] = colunas();
  const secoes = [...pagina.children].filter(el => el.classList.contains("secao"));
  for (const cab of secoes) {
    const conteudo = cab.nextElementSibling;
    const titulo = cab.querySelector("h2").textContent;
    const caixa = painel(titulo);
    caixa.append(conteudo);
    if (titulo === "Aparência") caixa.open = true;
    (titulo === "Montagem" ? situacoes : opcoes).append(caixa);
    cab.remove();
  }
  for (const nome of ["bloco-acessos","bloco-conectar"]) {
    const bloco = id(nome);
    const estado = nome === "bloco-conectar" ? id("conexao-estado").textContent : "";
    const caixa = painel(bloco.querySelector("h2").textContent,estado);
    caixa.append(bloco.querySelector(".cartao"));
    situacoes.prepend(caixa);
    bloco.remove();
  }
}
if (depois) {
  ({hoje:reorganizarHoje,entregas:reorganizarEntregas,ligar:reorganizarLigar,mais:reorganizarMais})[tela]();
}
function escolherModo(valor) {
  document.documentElement.dataset.modo = valor;
  todos("[data-escolhe-modo]").forEach(b => b.setAttribute("aria-pressed",String(b.dataset.escolheModo === valor)));
}
todos("[data-escolhe-modo]").forEach(b => b.onclick = () => escolherModo(b.dataset.escolheModo));
escolherModo(modo);



function mostrarEstadoHoje(estado) {
  if (!["vazio","erro","carregando"].includes(estado)) return;
  const lista = id("entregas-dia");
  const vazio = estado === "vazio";
  const erro = estado === "erro";
  const valor = vazio ? "0" : "…";
  for (const alvo of [id("kpi-entregar"),id("kpi-atrasadas"),um(".medida b")]) {
    if (alvo) alvo.textContent = valor;
  }
  const mensagem = vazio ? "Nenhuma entrega marcada para hoje na planilha." :
    erro ? "os números não carregaram; recarregue a tela" : "Carregando…";
  lista.replaceChildren(elemento("li","vazio",mensagem));
  lista.setAttribute("aria-live","polite");
  lista.setAttribute("aria-busy",String(estado === "carregando"));
  lista.dataset.estado = estado;
  if (!vazio) {
    for (const no of todos(".medida small, [data-bloco=entregas] .marcacao, .pilha > .marcacao, .kpi .marcacao")) no.textContent = "planilha";
    id("atencao").replaceChildren(elemento("li","vazio",mensagem));
  }
}
if (tela === "hoje") mostrarEstadoHoje(parametros.get("estado"));
const destinos = {Hoje:"hoje",Entregas:"entregas",Ligar:"ligar",Mais:"mais"};
for (const link of todos(".nav-baixo a")) {
  const destino = destinos[link.textContent.trim()];
  if (!destino) continue;
  link.href = destino + ".html?" + parametros.toString();
  link.addEventListener("click",evento => {
    if (window.parent !== window) {
      evento.preventDefault();
      window.parent.postMessage({telaPrancha:destino},"*");
    }
  });
}
for (const detalhe of todos(".painel-carga")) {
  const form = detalhe.querySelector("fieldset");
  const resumo = detalhe.querySelector("summary");
  function resumir() {
    const produto = form.querySelector(".entregas-item input");
    const quantidade = form.querySelector("input[type=number]");
    const data = form.querySelector("input[type=date]").value.split("-");
    const veiculo = form.querySelector('input[value^="Caminhão"]');
    resumo.querySelector("span").textContent = quantidade.value + " · " + produto.value;
    resumo.querySelector("small").textContent = [veiculo.disabled ? "Retirada" : veiculo.value,data.length === 3 ? data[2] + "/" + data[1] : ""].filter(Boolean).join(" · ");
  }
  form.addEventListener("input",resumir);
  form.addEventListener("change",resumir);
}
