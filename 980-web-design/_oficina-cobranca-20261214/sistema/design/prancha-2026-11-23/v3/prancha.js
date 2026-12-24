(() => {
  "use strict";
  const $=id=>document.getElementById(id);
  const nivel=$("perfil-v3"),largura=$("viewport-v3"),modo=$("modo-v3"),quadro=$("quadro-v3");
  const moldura=$("visor-v3");
  let aba="executivo",perfil;
  const cenarios={
    dono:["dono",[]],administrador:["administrador",[]],gestao:["gestao",Object.keys(G.setores)],
    financeiro:["operador",["financeiro"]],vendas:["operador",["vendas"]],
    producao:["operador",["producao","logistica"]],leitura:["leitura",["producao"]]
  };
  for(const [codigo,nome] of Object.entries(G.setores)){
    const l=document.createElement("label"),c=document.createElement("input");
    c.type="checkbox";c.value=codigo;c.onchange=aplicar;l.append(c," "+nome);$("setores-v3").append(l);
  }
  const caixas=[...$("setores-v3").querySelectorAll("input")];
  function definirCenario(){
    const [n,ss]=cenarios[nivel.value],geral=n==="dono"||n==="administrador";
    caixas.forEach(c=>{c.checked=geral||ss.includes(c.value);c.disabled=geral});
    $("lista-conectar").checked=geral;$("lista-conectar").disabled=geral;
    aba=n==="dono"?"executivo":ss.includes("producao") && !ss.includes("financeiro")?"prioridade":ss.includes("financeiro")?"receber":"hoje";
    aplicar();
  }
  function atualizarCabecalho(){
    const t=G.disponiveis(perfil).find(t=>t.id===aba);
    $("papel-atual").textContent=G.niveis[perfil.nivel]+" · "+(perfil.nivel==="dono"||perfil.nivel==="administrador"?"Todos os setores":perfil.setores.map(s=>G.setores[s]).join(", ")||"Sem setor")+"   /   "+t.nome;
    $("ampliar-v3").href="v3/"+G.url(t.id,perfil,modo.value);
    quadro.title="Prancha v3 · "+t.nome+" · "+G.niveis[perfil.nivel];
  }
  function aplicar(){
    perfil=G.contexto(new URLSearchParams({nivel:cenarios[nivel.value][0],setores:caixas.filter(c=>c.checked).map(c=>c.value).join(","),conexao:$("lista-conectar").checked?"sim":"nao"}));
    const permitidas=G.disponiveis(perfil);
    if(!permitidas.some(t=>t.id===aba)) aba="hoje";
    atualizarCabecalho();quadro.src=$("ampliar-v3").href;
    ajustar();
  }
  function ajustar(){
    const w=Number(largura.value),h=w===390?844:940;
    moldura.style.width=w+"px";
    const escala=Math.min(1,moldura.clientWidth/w);
    moldura.style.height=Math.ceil(h*escala)+"px";
    quadro.style.width=w+"px";quadro.style.height=h+"px";quadro.style.transform="scale("+escala+")";
  }
  function vista(par){
    $("workspace").hidden=par;$("comparar").hidden=!par;
    $("ver-sistema").setAttribute("aria-pressed",String(!par));$("ver-par").setAttribute("aria-pressed",String(par));
    if(!par) ajustar();
  }
  $("ver-sistema").onclick=()=>vista(false);$("ver-par").onclick=()=>vista(true);
  if(window.innerWidth<960) largura.value="390";
  nivel.onchange=definirCenario;modo.onchange=aplicar;largura.onchange=ajustar;$("lista-conectar").onchange=aplicar;
  window.addEventListener("message",e=>{
    if(e.source!==quadro.contentWindow || !G.disponiveis(perfil).some(t=>t.id===e.data?.qxfabeAba)) return;
    if(["claro","escuro"].includes(e.data.qxfabeModo)) modo.value=e.data.qxfabeModo;
    aba=e.data.qxfabeAba;atualizarCabecalho();
  });
  new ResizeObserver(ajustar).observe($("workspace"));
  definirCenario();
})();

