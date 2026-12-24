(() => {
  "use strict";
  const query = new URLSearchParams(location.search);
  const perfil = G.contexto(query);
  const modo = query.get("modo") === "escuro" ? "escuro" : "claro";
  const opcoes = G.disponiveis(perfil);
  const pedido = query.get("aba") || (perfil.nivel === "dono" ? "executivo" : "hoje");
  const atual = opcoes.find(t => t.id === pedido);
  const main = document.querySelector(".pagina");
  const porId = id => document.getElementById(id);
  const obter = id => opcoes.find(t => t.id === id);
  const url = id => G.url(id,perfil,document.documentElement.dataset.modo);
  document.documentElement.dataset.modo = modo;

  function el(tag,classe,texto) {
    const n=document.createElement(tag);
    if(classe) n.className=classe;
    if(texto) n.textContent=texto;
    return n;
  }
  function link(t) {
    const a=el("a","destino",t.nome);
    a.href=url(t.id);a.dataset.aba=t.id;
    if(t===atual) a.setAttribute("aria-current","page");
    return a;
  }
  function grupoDeLinks(grupo,rotulo) {
    const sec=el("section","lista-abas");
    sec.append(el("h2","t-secao",rotulo));
    const links=el("div","atalhos");
    opcoes.filter(t=>t.grupo===grupo).forEach(t=>links.append(link(t)));
    sec.append(links);
    return sec;
  }
  function menu() {
    document.querySelector(".nav-baixo")?.remove();
    const nav=el("nav","menu-v3");
    nav.setAttribute("aria-label","Áreas do sistema");
    const logo=el("img");
    logo.src="../../logo-qxfabe.png";logo.alt="Qxfaby";
    nav.append(logo);
    for(const [id,nome] of Object.entries(G.grupos)){
      const paginas=opcoes.filter(t=>t.grupo===id);
      if(!paginas.length) continue;
      const grupo=el("details","grupo-menu");
      grupo.open=atual?.grupo===id;
      grupo.append(el("summary","",nome));
      paginas.forEach(t=>grupo.append(link(t)));
      nav.append(grupo);
    }
    document.body.append(nav);
    const dialog=el("dialog","todos-destinos");
    const cab=el("header");
    const titulo=el("h2","t-secao","Todas as abas");
    titulo.id="titulo-menu";dialog.setAttribute("aria-labelledby",titulo.id);
    const fechar=el("button","fechar","×");
    fechar.type="button";fechar.setAttribute("aria-label","Fechar menu");
    fechar.onclick=()=>dialog.close();
    cab.append(titulo,fechar);dialog.append(cab);
    for(const [id,nome] of Object.entries(G.grupos)){
      if(opcoes.some(t=>t.grupo===id)) dialog.append(grupoDeLinks(id,nome));
    }
    const rodape=el("nav","rodape-v3");rodape.setAttribute("aria-label","Navegação no celular");
    const atalhos=[obter("hoje"),opcoes.find(t=>t.grupo==="fin"),opcoes.find(t=>t.grupo==="pat"),obter("entregas"),obter("ligar"),obter("mais")].filter(Boolean).slice(0,4);
    for(const t of atalhos){
      const a=link(t);
      if(["fin","pat"].includes(t.grupo)){
        a.textContent=t.grupo==="fin"?"Financeiro":"Pátio";
        if(atual?.grupo===t.grupo) a.setAttribute("aria-current","location");
      }
      rodape.append(a);
    }
    const todas=el("button","","Abas");todas.type="button";todas.setAttribute("aria-haspopup","dialog");todas.onclick=()=>{dialog.showModal();fechar.focus()};
    if(atual && !rodape.querySelector("[aria-current]")) todas.setAttribute("aria-current","location");
    dialog.addEventListener("close",()=>todas.focus());
    rodape.append(todas);document.body.append(rodape,dialog);
  }
  function cabecalho(titulo,grupo,frase) {
    const h=el("header","destaque cab-tela");
    h.append(el("span","t-rotulo",grupo),el("h1","t-titulo",titulo));
    if(frase) h.append(el("p","destaque__frase",frase));
    main.append(h);
  }
  function fonte(t) {
    const sec=el("section","fonte-v3");
    sec.append(el("span","status status--atencao","Aguardando dado de "+t.fonte),el("h2","t-secao","O que libera esta leitura"),el("p","",t.liberar));
    return sec;
  }
  function tabela(t) {
    const caixa=el("div","tabela-v3");
    const tab=el("table");
    tab.setAttribute("aria-label",t.nome);
    const tr=tab.createTHead().insertRow();
    t.colunas.forEach(c=>{const th=el("th","",c);th.scope="col";tr.append(th)});
    const corpo=tab.createTBody();
    if(t.id==="fluxo" || t.id==="dre"){
      const modelo=t.id==="fluxo"
        ? Array.from({length:13},(_,i)=>["Semana "+(i+1),"—","—","—","—"])
        : ["Receita bruta","Deduções","Custo de produção","Despesas operacionais","Despesas administrativas","Despesas financeiras","Receitas financeiras","Imposto sobre o lucro"].map(g=>["—",g,"—"]);
      for(const valores of modelo){
        const linha=corpo.insertRow();valores.forEach(v=>linha.insertCell().textContent=v);
      }
      const legenda=tab.createCaption();
      legenda.textContent=t.id==="fluxo"?"Projeção de 13 semanas · aguardando saldo inicial e títulos":"Regime de caixa · PJ · aguardando corte e classificação";
    }else{
      const cel=corpo.insertRow().insertCell();cel.colSpan=t.colunas.length;cel.textContent="Aguardando dado de "+t.fonte;
    }
    caixa.tabIndex=0;caixa.append(tab);return caixa;
  }
  function financeiro(t) {
    cabecalho(t.nome,"Financeiro","Leitura da empresa · PJ");
    if(t.id==="executivo"){
      const ind=el("div","indicadores");
      for(const [id,nome] of [["faturado","Faturamento"],["fluxo","Caixa projetado"],["receber","A receber"],["pagar","A pagar"]]){
        const d=obter(id);if(!d) continue;
        const a=link(d);a.replaceChildren(el("span","t-rotulo",nome),el("b","","—"),el("small","","Aguardando dado de "+d.fonte));ind.append(a);
      }
      main.append(ind);
    }
    main.append(fonte(t));
    if(t.id!=="executivo") main.append(tabela(t));
    main.append(grupoDeLinks("fin","Leituras financeiras"));
  }
  function operacao(t) {
    cabecalho(t.nome,"Pátio / Produção");
    main.append(fonte(t));
    if(t.id==="prioridade" || t.id==="sabado"){
      const exemplo=el("details","exemplo-patio");
      exemplo.append(el("summary","","Exemplo fictício · uma linha por peça"),el("p","linha-peca","8 · Pilar pré-qxmold"),el("p","linha-peca","12 · Viga de cobertura"));
      main.append(exemplo);
    } else if(t.id==="saida-cargas" && obter("entregas")){
      main.append(link(obter("entregas")));
    } else main.append(tabela(t));
    main.append(grupoDeLinks("pat","Pátio / Produção"));
  }
  function usarModelo(t) {
    main.append(porId("modelo-"+t.id).content.cloneNode(true));
    if(t.id==="processos"){
      main.querySelectorAll(".etapa__qtd").forEach(n=>n.textContent="—");
      if(!["dono","gestao","vendas"].includes(G.papel(perfil))) {
        const etapas=porId("et-orcamento").closest(".etapas");
        etapas.previousElementSibling.hidden=true;etapas.hidden=true;porId("pedido-marca").parentElement.hidden=true;
      }
      if(!["dono","gestao","financeiro"].includes(G.papel(perfil))){
        const etapas=porId("et-receber").closest(".etapas");
        etapas.hidden=true;etapas.previousElementSibling.hidden=true;
      }
    } else if(t.id==="importar"){
      const regras={"erp-receber":["financeiro"],"erp-pagar":["financeiro"],"extrato":["financeiro"],"erp-vendas":["vendas","financeiro","faturamento"],"erp-produtos":["vendas","producao","compras"],"ponto":["pessoas"],"entregas":["logistica","producao"]};
      [...porId("tipo").options].filter(o=>regras[o.value] && !regras[o.value].some(s=>perfil.setores.includes(s))).forEach(o=>o.remove());
      porId("arquivo").disabled=true;porId("enviar").disabled=true;
      porId("lista").firstElementChild.textContent="Nenhum arquivo nesta demonstração.";
    } else {
      porId("form-acesso").querySelectorAll("input,select,button").forEach(n=>n.disabled=true);
      porId("lista").firstElementChild.textContent="Nenhum cadastro nesta demonstração.";
    }
  }
  function existente(t) {
    if(porId("modelo-"+t.id)){usarModelo(t);return}
    if(t.id==="hoje"){
      cabecalho("O dia da Qxfaby","Hoje");
      const ordem={dono:["tarefas","fluxo","ligar","pedidos","entregas"],gestao:["tarefas","entregas","fluxo","ligar","pedidos"],financeiro:["receber","pagar","tarefas","entregas"],vendas:["ligar","pedidos","tarefas","entregas"]};
      const nav=el("div","atalhos");
      (ordem[G.papel(perfil)] || ["tarefas","entregas"]).map(obter).filter(Boolean).forEach(p=>nav.append(link(p)));main.append(nav);
    } else if(t.id==="folha"){
      cabecalho(t.nome,"Pessoas","Observações de pagamento · exemplo local");
      main.append(el("p","vazio","Nenhuma anotação nesta amostra."));
    } else if(t.id==="conectar"){
      cabecalho(t.nome,"Mais");main.append(el("p","vazio","Estado da conexão indisponível na prancha."));
    }
  }
  function filtrarModeloV2(t) {
    const leitura=perfil.nivel==="leitura";
    if(t.id==="entregas"){
      const programar=!leitura && ["dono","gestao","vendas"].includes(G.papel(perfil));
      if(!programar){
        porId("programacao").closest(".pilha").remove();
        document.querySelector(".colunas").classList.add("uma-coluna");
        main.querySelectorAll(".entregas-acoes").forEach(a=>{
          a.replaceChildren();
          if(leitura || !perfil.setores.some(s=>["producao","logistica"].includes(s))) return;
          const fim=el("button","botao","Descarregado");fim.type="button";
          fim.onclick=()=>a.replaceChildren(el("span","status status--ok","Descarregado"));
          a.append(fim);
        });
      }
    }
    if(t.id==="ligar" && leitura) main.querySelectorAll(".acoes-fila .linha-detalhe:last-child").forEach(n=>n.remove());
    if(t.id==="hoje" && (leitura || !perfil.setores.some(s=>["logistica","producao"].includes(s)))) main.querySelectorAll("#entregas-dia button").forEach(n=>n.remove());
    if(t.id==="mais"){
      for(const [id,prefixo] of [["acessos","Acessos"],["conectar","Conectar o WhatsApp"]]){
        const bt=[...main.querySelectorAll("button.linha-detalhe")].find(n=>n.textContent.startsWith(prefixo));
        if(bt && !obter(id)) bt.remove();
        else if(bt) bt.onclick=()=>location.assign(url(id));
      }
    }
  }
  // A tela independente também confere o contexto quando aberta por endereço direto.
  if(!atual){
    main.replaceChildren();cabecalho("Área fora deste perfil","Acesso");main.append(link(obter("hoje")));
  } else if(location.pathname.split("/").pop()!==url(atual.id).split("?")[0]) {
    location.replace(url(atual.id));return;
  } else if(document.querySelector('script[src="../amostras.js"]')){
    filtrarModeloV2(atual);
  } else if(atual.grupo==="fin") financeiro(atual);
  else if(atual.grupo==="pat") operacao(atual);
  else if(atual.fonte){
    cabecalho(atual.nome,G.grupos[atual.grupo]);main.append(tabela(atual),fonte(atual));
  } else existente(atual);
  menu();
  document.addEventListener("click",e=>{
    if(!e.target.closest("[data-escolhe-modo]")) return;
    document.querySelectorAll("a[data-aba]").forEach(a=>a.href=url(a.dataset.aba));
    if(window.parent!==window) window.parent.postMessage({qxfabeAba:atual.id,qxfabeModo:document.documentElement.dataset.modo},"*");
  });
  document.title=(atual?.nome || "Área fora deste perfil")+" · Qxfaby";
  if(window.parent!==window) window.parent.postMessage({qxfabeAba:atual?.id || "hoje"},"*");
})();




