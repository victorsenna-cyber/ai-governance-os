(() => {
  const q=new URLSearchParams(location.search);
  const t=G.paginas.find(x=>x.id===q.get("aba"));
  if(!t) return;
  document.documentElement.dataset.modo=q.get("modo")==="escuro"?"escuro":"claro";
  const modelo=document.getElementById("antes-"+t.id);
  const main=document.getElementById("referencia-atual");
  if(modelo){
    main.replaceWith(modelo.content.cloneNode(true));
    document.querySelectorAll(".nav-baixo [hidden]").forEach(n=>n.hidden=false);
    document.querySelectorAll("form button,input[type=file]").forEach(n=>n.disabled=true);
    document.querySelectorAll(".etapa__qtd").forEach(n=>n.textContent="—");
    const lista=document.querySelector("#lista .vazio");if(lista) lista.textContent="Nenhum registro nesta amostra.";
    document.addEventListener("click",e=>{if(e.target.closest("a"))e.preventDefault()});
    return;
  }
  // Nos destinos ausentes, a coluna documenta o ponto de partida em vez de simular uma tela implantada.
  const porAba={
    executivo:["O painel do dono foi desenhado em cinco visões. O menu do app do time termina em Mais.","Governança · DEC-JD-40, linhas 809 e 859"],
    dre:["Há uma visão mensal de caixa por categoria para a PJ. Hoje e Processos não apresentam a DRE.","0001_base.sql:317"],
    fluxo:["O banco prevê 13 semanas a partir de saldo e títulos. Hoje mostra apenas contas da semana.","0001_base.sql:267 · app/index.html:68"],
    pagar:["Hoje mostra o valor a pagar em sete dias. Processos apresenta o total em até 30 dias.","app/index.html:72 · app/processos.html:53"],
    receber:["Hoje mostra os próximos sete dias. Em Processos já aparecem o total e os vencidos.","app/index.html:71 · app/processos.html:51"],
    faturado:["O indicador Faturado conta registros de venda quando há leitura do ERP. Falta detalhar notas e somar valores na tela.","portal.py:1106 · app/processos.html:42"],
    conciliacao:["A tela Processos mostra Sem baixa e lista a conciliação entre as rotinas a ligar.","app/processos.html:54 e 65"],
    prioridade:["O setor operação começa pelas entregas. A prioridade de produção ainda é passada ao chefe de pátio.","app/painel.js:14 · PRODUCAO-DA-SEMANA.md:24"],
    sabado:["Produção da semana aparece como rotina a ligar em Processos. A contagem é enviada no grupo.","app/processos.html:64 · PRODUCAO-DA-SEMANA.md:16"],
    estoque:["A contagem alimenta ERP e planilha. Falta um extrato de movimentos por peça no app.","20-areas/PRODUCAO.md:31"],
    "saida-cargas":["A tela Entregas já tem as cargas e os desfechos. A entrada Pátio reúne os atalhos de quem confere a saída.","portal.py:204 · 0007_cargas.sql:5"],
    folha:["Folha do mês já é um quadro em Hoje, com observação de pagamento e autorização própria.","app/index.html · portal.py:1373"],
    conectar:["Conectar o WhatsApp já existe dentro de Mais, para quem o portal autoriza.","app/mais.html · portal.py:222"],
    compras:["Compra avulsa aparece como rotina a ligar em Processos.","app/processos.html:66"],
    ponto:["Ponto e EPI aparece como rotina a ligar em Processos. Importar já aceita o relatório de ponto.","app/processos.html:67 · portal.py:106"],
    clientes:["Processos já exibe a base de clientes importada do ERP via Twenty.","app/processos.html:46 · portal.py:1112"],
    pedidos:["Processos já exibe as etapas consolidadas. A Qxvend trabalha as oportunidades no Twenty.","app/processos.html:37 · DEC-JD-37"],
    tarefas:["A migração prevê tarefas atribuídas e a R3 descreve a rotina. Falta uma fila individual no menu.","0001_base.sql:190 · rotinas/R3-TAREFAS-EQUIPE.md"],
  };
  const [explicacao,origem]=porAba[t.id] || (t.grupo==="fin"?["A estrutura financeira e seus modelos constam do repositório. Esta consulta não tem destino próprio no menu atual.","40-financeiro/ · app/index.html:112"]:["O repositório descreve esta área ou visão. Falta uma aba dedicada no menu do app do time.","CLAUDE.md §4 · DEC-JD-40 · app/index.html:112"]);
  main.innerHTML='<section class="destaque"><span class="marcacao">Levantamento do repositório</span><h1 class="t-titulo"></h1></section><section class="cartao"><h2 class="t-secao">Como aparece hoje</h2><p></p><small class="t-nota"></small></section>';
  main.querySelector("h1").textContent=t.nome;main.querySelector("p").textContent=explicacao;main.querySelector("small").textContent=origem;
})();
