"use strict";
const notas = {
  hoje:"Operação · A mesma fila abre o dia do pátio. No depois, experimente Entregue e Desfazer ou troque o estado da lista.",
  entregas:"Programação · Compare duas cargas em preenchimento e a agenda da semana. No depois, abra Carga 1 ou Carga 2 e alterne entre Entrega e Retirada.",
  ligar:"Comercial · A fila e o progresso ganham a primeira leitura. No depois, abra Filtrar, Histórico e orçamentos ou Como foi.",
  mais:"Administração · Aparência, acesso e conexão passam a ter linhas próprias. Abra as seções e experimente Claro e Escuro."
};
let selecionada = "hoje";
const largura = document.querySelector("#largura");
const modo = document.querySelector("#modo");
const estado = document.querySelector("#estado");
const artigos = [...document.querySelectorAll(".par article")];
function dimensionar(){
  const base = Number(largura.value);
  const altura = base === 390 ? 844 : 980;
  for(const artigo of artigos){
    const visor = artigo.querySelector(".visor");
    const quadro = visor.querySelector("iframe");
    visor.style.width = base + "px";
    const escala = Math.min(1,visor.clientWidth/base);
    visor.style.height = Math.ceil(altura * escala) + "px";
    quadro.style.width = base + "px";
    quadro.style.height = altura + "px";
    quadro.style.transform = "scale(" + escala + ")";
  }
}
function mostrar(){
  document.querySelector("#rotulo-estado").hidden = selecionada !== "hoje";
  document.querySelector("#nota").textContent = notas[selecionada];
  for(const botao of document.querySelectorAll("[data-tela]")) botao.setAttribute("aria-pressed",String(selecionada === botao.dataset.tela));
  artigos.forEach((artigo,i) => {
    const versao = i ? "depois" : "antes";
    const busca = new URLSearchParams({versao,modo:modo.value,estado:selecionada === "hoje" ? estado.value : "dados"});
    const url = selecionada + ".html?" + busca;
    artigo.querySelector("iframe").src = url;
    artigo.querySelector("iframe").title = selecionada + " · " + versao + " · " + largura.selectedOptions[0].text;
    artigo.querySelector("a").href = url;
  });
  dimensionar();
}
for(const botao of document.querySelectorAll("[data-tela]")) botao.onclick = () => {selecionada = botao.dataset.tela; mostrar();};
for(const seletor of [largura,modo,estado]) seletor.onchange = mostrar;
new ResizeObserver(dimensionar).observe(document.querySelector(".par"));
mostrar();

window.addEventListener("message",evento => {
  if (!artigos.some(a => a.querySelector("iframe").contentWindow === evento.source)) return;
  const destino = evento.data?.telaPrancha;
  if (!Object.hasOwn(notas,destino)) return;
  selecionada = destino;
  mostrar();
});
