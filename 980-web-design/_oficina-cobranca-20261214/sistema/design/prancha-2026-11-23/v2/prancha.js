"use strict";

const orientacoes = {
  entregas: "No depois, abra Carga 1, altere a quantidade e feche pelo X ou por Esc. O resumo reflete a edição. Toque em um dia para consultar a programação.",
  hoje: "Compare as três entregas do pátio. Marque Entregue e use Desfazer. O seletor Estado da lista mostra a mesma fila vazia, carregando ou com falha.",
  ligar: "Na fila comercial, abra Histórico e orçamentos ou Como foi. Os filtros e o retorno continuam acessíveis junto à fila.",
  mais: "Aparência inicia aberta. Compare os modos e abra Conectar o WhatsApp para consultar o estado no detalhe."
};
const controleLargura = document.querySelector("#largura");
const controleModo = document.querySelector("#modo");
const controleEstado = document.querySelector("#estado");
const par = document.querySelector(".par");
const quadros = [...par.querySelectorAll("article")];
const telas = [...document.querySelectorAll("button[data-tela]")];
let atual = "entregas";
if (window.innerWidth <= 640) document.querySelector(".principios").open = false;

function ajustarVisores() {
  const base = Number(controleLargura.value);
  const altura = base === 390 ? 844 : 980;
  for (const artigo of quadros) {
    const visor = artigo.querySelector(".visor");
    const iframe = artigo.querySelector("iframe");
    visor.style.width = base + "px";
    const escala = Math.min(1, visor.clientWidth / base);
    visor.style.height = Math.ceil(altura * escala) + "px";
    iframe.style.width = base + "px";
    iframe.style.height = altura + "px";
    iframe.style.transform = "scale(" + escala + ")";
    iframe.title = artigo.querySelector("header span").textContent + " · " + atual + " · " + base + " px";
  }
}

function comparar() {
  document.querySelector("#rotulo-estado").hidden = atual !== "hoje";
  document.querySelector("#nota").textContent = orientacoes[atual];
  for (const botao of telas) botao.setAttribute("aria-pressed", String(botao.dataset.tela === atual));
  quadros.forEach((artigo, i) => {
    const params = new URLSearchParams({
      versao: i ? "depois" : "antes",
      modo: controleModo.value,
      estado: atual === "hoje" ? controleEstado.value : "dados"
    });
    const url = (i ? "v2/" : "") + atual + ".html?" + params;
    artigo.querySelector("a").href = url;
    artigo.querySelector("iframe").src = url;
  });
  ajustarVisores();
}

for (const botao of telas) botao.onclick = () => {
  atual = botao.dataset.tela;
  comparar();
};
controleLargura.onchange = ajustarVisores;
controleModo.onchange = comparar;
controleEstado.onchange = comparar;
new ResizeObserver(ajustarVisores).observe(par);
window.addEventListener("message", evento => {
  if (!quadros.some(q => q.querySelector("iframe").contentWindow === evento.source)) return;
  const destino = evento.data?.telaPrancha;
  if (!Object.hasOwn(orientacoes,destino)) return;
  atual = destino;
  comparar();
});
comparar();


