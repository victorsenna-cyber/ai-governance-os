"use strict";
(() => {
 const $=id=>document.getElementById(id);
 const artigos=[...document.querySelectorAll(".par article")],principais=[...document.querySelectorAll("button[data-tela]")];
 const basicas=principais.map(b=>b.dataset.tela);
 const extra=$("outra-aba");
 for(const [grupo,nome] of Object.entries(G.grupos)){
   const g=document.createElement("optgroup");g.label=nome;
   for(const t of G.paginas.filter(t=>t.grupo===grupo && !basicas.includes(t.id))) g.append(new Option(t.nome,t.id));
   if(g.children.length)extra.append(g);
 }
 let aba="entregas",perfil;
 function tamanho(){
   const w=Number($("largura").value),h=w===390?844:980;
   for(const a of artigos){
     const v=a.querySelector(".visor"),f=a.querySelector("iframe");v.style.width=w+"px";
     const k=Math.min(1,v.clientWidth/w);v.style.height=Math.ceil(k*h)+"px";
     f.style.width=w+"px";f.style.height=h+"px";f.style.transform="scale("+k+")";
   }
 }
 function mostrar(){
   const estado=aba==="hoje"?$("estado").value:"dados",modo=$("modo").value;
   const q=new URLSearchParams({aba,modo,estado,versao:"antes"});
   perfil=G.contexto(aba==="hoje"?new URLSearchParams({nivel:"operador",setores:"producao,logistica"}):new URLSearchParams({nivel:"dono"}));
   const t=G.paginas.find(t=>t.id===aba);
   const urls=[basicas.includes(aba)?aba+".html?"+q:"v3/antes.html?"+q,"v3/"+G.url(aba,perfil,modo)+"&estado="+estado];
   artigos.forEach((a,i)=>{
     const f=a.querySelector("iframe");f.src=urls[i];f.title=(i?"Depois":"Antes")+" · "+t.nome;
     a.querySelector("a").href=urls[i];
   });
   $("rotulo-estado").hidden=aba!=="hoje";
   for(const b of principais)b.setAttribute("aria-pressed",String(b.dataset.tela===aba));
   extra.value=basicas.includes(aba)?"":aba;
   const gestos={
     entregas:"Abra Carga 1 no depois, edite a quantidade e feche pelo X.",
     hoje:"Recorte da operação. Experimente Entregue, Desfazer e os estados da lista.",
     ligar:"Abra o histórico ou o resultado de um contato no depois.",
     mais:"Explore as preferências, os acessos e a conexão."
   };
   $("nota").textContent=gestos[aba] || (["importar","processos","acessos"].includes(aba)?"Compare a tela existente com a navegação da v3.":"À esquerda, o registro do que já existe. À direita, a aba proposta para o dono.");
   tamanho();
 }
 for(const b of principais)b.onclick=()=>{aba=b.dataset.tela;mostrar()};
 extra.onchange=()=>{if(extra.value){aba=extra.value;mostrar()}};
 $("largura").onchange=tamanho;$("modo").onchange=mostrar;$("estado").onchange=mostrar;
 window.addEventListener("message",e=>{
   const lado=artigos.findIndex(a=>a.querySelector("iframe").contentWindow===e.source);
   if(lado<0)return;
   const nova=lado===0?e.data?.telaPrancha:e.data?.qxfabeAba;
   if(!nova || nova===aba || !G.paginas.some(t=>t.id===nova))return;
   aba=nova;mostrar();
 });
 new ResizeObserver(tamanho).observe(document.querySelector(".par"));mostrar();
})();
