"use strict";
// Catálogo da prancha. Regras de leitura para exemplos locais, sem associação a contas.
const G = (() => {
  const setores = {financeiro:"Financeiro",faturamento:"Faturamento",producao:"Produção",logistica:"Logística",vendas:"Vendas",compras:"Compras",pessoas:"Pessoas",juridico:"Jurídico"};
  const niveis = {dono:"Dono",administrador:"Administrador",gestao:"Gestão",operador:"Operador",leitura:"Só leitura"};
  const grupos = {fin:"Financeiro",pat:"Pátio / Produção",dia:"Trabalho do dia",areas:"Áreas",sys:"Sistema"};
  // id, grupo, nome na interface, regra, fonte, condição para liberar a leitura, colunas da tela
  const linhas = [
    ["executivo","fin","Painel executivo","dono","ERP e extratos OFX","Receber os relatórios de vendas e títulos, identificar as contas PJ e conferir os saldos com Qxfinz.","Faturamento|Saldo das contas|A receber|A pagar"],
    ["dre","fin","DRE gerencial","financeiro","extrato OFX e categorias","Vincular conta e entidade, classificar lançamentos operacionais PJ e confirmar com Qxfinz a data de corte.","Mês|Grupo da DRE|Valor realizado"],
    ["fluxo","fin","Fluxo de caixa","financeiro","extrato OFX e títulos do ERP","Conferir o saldo inicial e o corte. Ler pagar e receber por vencimento para projetar 13 semanas.","Semana|Saldo inicial|Entradas previstas|Saídas previstas|Saldo projetado"],
    ["contas","fin","Contas e saldos","financeiro","cadastro de contas e extratos OFX","Qxdonó confirma a entidade titular. Qxfinz confere a data-base e o saldo de cada conta PJ.","Conta|Entidade|Último movimento|Saldo"],
    ["entradas","fin","Entradas","financeiro","extrato OFX","Qxfinz envia o OFX da conta vinculada. Identificar os créditos e separar transferências de recebimentos.","Data|Conta|Natureza|Crédito"],
    ["saidas","fin","Saídas","financeiro","extrato OFX","Qxfinz envia o OFX. Confirmar a entidade e a natureza de cada débito.","Data|Conta|Natureza|Débito"],
    ["pagar","fin","Contas a pagar","financeiro","relatório a pagar do ERP","Max ou Qxfinz exporta títulos e baixas. Validar o primeiro arquivo e conferir vencimentos e saldos em aberto.","Vencimento|Fornecedor|Em aberto|Situação"],
    ["receber","fin","Contas a receber","financeiro","relatório a receber do ERP","Max ou Qxfinz envia a exportação. Conferir baixas parciais e faixas de atraso.","Vencimento|Cliente|Saldo a receber|Atraso"],
    ["faturado","fin","Faturamento","fiscal","notas emitidas no ERP","Enviar o relatório de vendas com documento, data e valor. Conferir notas canceladas e vinculadas antes de totalizar.","Emissão|Documento|Cliente|Valor faturado"],
    ["conciliacao","fin","Conciliação","financeiro","extrato OFX e baixas do ERP","Qxfinz compara extrato e baixas, identifica Pix e antecipações e confere o corte. Remessa e retorno apoiam a conferência.","Movimento no banco|Baixa no ERP|Diferença|Situação"],
    ["custos","fin","Margem e estoque em reais","financeiro","ERP, folha e contagem de peças","Conferir custos por produto, frete absorvido e saldo físico. Separar o custo unitário de cada peça.","Produto|Custo unitário|Margem|Valor em estoque"],
    ["dividas","fin","Dívidas e crédito","financeiro","contratos e extratos PJ","Identificar a entidade de cada compromisso e conferir saldo, parcelas e vencimentos com Qxdonó.","Credor|Saldo|Parcela|Vencimento"],
    ["parceiros","fin","Acertos com parceiros","financeiro","tickets, notas e comprovantes","Conferir cada entrada de material, viagem, abastecimento e abatimento antes de apurar saldo PJ.","Data|Movimento|Documento|Saldo"],
    ["prioridade","pat","Prioridade do dia","producao","programação aprovada por Qxdonó","Qxdonó define as peças do dia. Max confere a capacidade por fôrma.","Quantidade|Peça"],
    ["sabado","pat","Produção da semana","producao","tabela de sábado do pátio","Max prepara a tabela. Reginaldo manda a foto com a contagem.","Quantidade|Peça"],
    ["estoque","pat","Estoque de peças","producao","contagem física e estoque do ERP","Conferir a contagem com a planilha. Registrar as diferenças por peça.","Peça|Contado|Registrado"],
    ["saida-cargas","pat","Saída de cargas","carga","programação de entregas","Conferir a peça e a quantidade com a nota da carga.","Quantidade|Peça|Veículo"],
    ["hoje","dia","Hoje","todos"],["processos","dia","Processos","todos"],["entregas","dia","Entregas","entregas"],["ligar","dia","Ligar","ligar"],
    ["pedidos","areas","Pedidos","comercial","Twenty e pedido final do ERP","Relacionar o orçamento à versão final do pedido e à forma de faturar. Conferir os cartões da leitura do Twenty.","Pedido|Etapa|Forma de faturar|Entrega"],
    ["clientes","areas","Clientes","clientes","vendas do ERP para o histórico","A leitura do cadastro pelo Twenty está documentada. O histórico por cliente depende das vendas conferidas do ERP.","Cliente|Origem|Última compra"],
    ["catalogo","areas","Catálogo","comercial","relatório de produtos do ERP","Receber o cadastro com código, linha, peso e medida. Conferir com o cadastro comercial.","Código|Produto|Linha|Medida"],
    ["relatorios","areas","Relatórios do dono","dono","relatórios conferidos do ERP e do banco","Consolidar períodos com fonte e data de leitura. O painel do dono tem cinco visões previstas na DEC-JD-40.","Período|Relatório|Fonte|Leitura"],
    ["compras","areas","Compras e manutenção","compras","pedido de compra e comprovante","Max identifica material e finalidade. Qxfinz confere o comprovante e vincula ao lançamento do ERP.","Pedido|Finalidade|Comprovante|Lançamento"],
    ["frota","areas","Custo por caminhão","logistica","viagens, diesel, oficina e ERP","Conferir veículo, quilometragem e despesas PJ por mês. O modelo por caminhão ainda depende de medição.","Veículo|Viagem|Despesa|Período"],
    ["abastecimento","areas","Abastecimentos","logistica","foto do abastecimento e confirmação","Identificar veículo, tipo e quantidade. Quem enviou a foto confirma o resumo. A automação depende do aceite de escopo.","Veículo|Tipo|Quantidade|Conferência"],
    ["ponto","areas","Ponto e EPI","pessoas","exportação do ponto e fichas de EPI","Qxfinz testa o formato de ponto. Registrar entrega, CA e prova de EPI conforme o processo validado.","Data|Registro|Conferência"],
    ["folha","areas","Folha do mês","folha"],["juridico","areas","Jurídico e conformidade","juridico","calendário de obrigações e documentos","Conferir responsável, vencimento e prova no arquivo da empresa.","Obrigação|Vencimento|Responsável|Prova"],
    ["tarefas","areas","Tarefas do dia","todos","lançamentos de tarefas da rotina R3","Confirmar a geração da rotina e a atribuição a quem executa. Cada pessoa consulta o que lhe foi atribuído.","Tarefa|Prazo|Situação"],
    ["importar","sys","Importar","importar"],["mais","sys","Mais","todos"],["acessos","sys","Acessos","admin"],["conectar","sys","Conectar o WhatsApp","conectar"]
  ];
  const paginas=linhas.map(([id,grupo,nome,regra,fonte,liberar,colunas])=>({id,grupo,nome,regra,fonte,liberar,colunas:colunas?.split("|")||[]}));
  function contexto(params) {
    const nivel=Object.hasOwn(niveis,params.get("nivel"))?params.get("nivel"):"dono";
    const marcados=nivel==="dono" || nivel==="administrador"?Object.keys(setores):(params.get("setores")||"").split(",").filter(s=>Object.hasOwn(setores,s));
    return {nivel,setores:marcados,conexao:params.get("conexao")==="sim"};
  }
  function papel(p) {
    if (p.nivel==="dono") return "dono";
    if (["administrador","gestao"].includes(p.nivel)) return "gestao";
    return ["financeiro","vendas"].find(s=>p.setores.includes(s)) || (p.setores.length?"operacao":"nenhum");
  }
  function pode(t,p) {
    const geral=["dono","administrador"].includes(p.nivel), banco=papel(p);
    const tem=(...ss)=>geral || ss.some(s=>p.setores.includes(s));
    switch(t.regra){
      case "todos": return true;
      case "dono": return p.nivel==="dono";
      case "admin": return geral;
      case "conectar": return geral || p.conexao;
      case "importar": return geral || (p.nivel!=="leitura" && p.setores.length>0);
      case "ligar": return ["dono","gestao","vendas"].includes(banco);
      case "entregas": return banco!=="nenhum";
      case "folha": return ["dono","gestao","financeiro"].includes(banco);
      case "financeiro": return tem("financeiro") && ["dono","gestao","financeiro"].includes(banco);
      case "fiscal": return tem("financeiro","faturamento");
      case "carga": return tem("producao","logistica");
      case "comercial": return tem("vendas");
      case "clientes": return tem("vendas","financeiro");
      default: return tem(t.regra);
    }
  }
  const disponiveis=p=>paginas.filter(t=>pode(t,p));
  const arquivo=(id,p)=>["entregas","ligar","mais"].includes(id) || (id==="hoje" && papel(p)==="operacao") ? id+".html" : "sistema.html";
  function url(id,p,modo) {
    const params=new URLSearchParams({aba:id,nivel:p.nivel,setores:p.setores.join(","),modo,versao:"depois"});
    if(p.conexao) params.set("conexao","sim");
    return arquivo(id,p)+"?"+params;
  }
  return {setores,niveis,grupos,paginas,contexto,papel,pode,disponiveis,url};
})();


