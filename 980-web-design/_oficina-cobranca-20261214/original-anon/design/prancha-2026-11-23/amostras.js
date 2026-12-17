"use strict";
// Mesmas amostras nos dois tratamentos. Nenhum manipulador de produção é carregado.
const id = nome => document.getElementById(nome);
const um = seletor => document.querySelector(seletor);
const todos = seletor => [...document.querySelectorAll(seletor)];
const tela = location.pathname.split("/").pop().replace(".html", "");
const parametros = new URLSearchParams(location.search);
const depois = parametros.get("versao") === "depois";
const modo = parametros.get("modo") === "escuro" ? "escuro" : "claro";
const fonte = "planilha · lido 23/11 07:40";
const crm = "base do ERP no CRM · lido 23/11 07:40";
const clientes = ["Obra Ipê do Vale", "Galpão Pedra Alta", "Depósito Três Colinas"];
const produtos = ["Pilar pré-qxmold", "Viga de cobertura", "Placa de fechamento"];
const quantidades = [8, 12, 16];
const botao = texto => '<button type="button" class="botao">' + texto + '</button>';
const marca = texto => '<span class="marcacao">' + texto + '</span>';
const situacao = (texto, sinal) => '<span class="status status--' + sinal + '">' + texto + '</span>';
const campo = (nome, tipo, valor = "") => '<label class="campo">' + nome + '<input type="' + tipo + '" value="' + valor + '"' + (tipo === "file" ? " disabled" : "") + '></label>';
const preencher = (nome, texto) => { id(nome).textContent = texto; };
document.documentElement.dataset.modo = modo;
document.body.dataset.versao = depois ? "depois" : "antes";
document.body.dataset.tela = tela;
todos(".nav-baixo [data-so]").forEach(a => { a.hidden = tela === "hoje" && a.dataset.so !== "entregas"; });

function hoje() {
  preencher("hoje-marca", "Hoje · segunda-feira, 23/11");
  preencher("hoje-titulo", "Seu dia na operação");
  preencher("hoje-frase", 'As entregas de hoje e as atrasadas. Toque em "Entregue" quando a carga sair.');
  id("hoje-acao").hidden = true;
  const blocos = id("blocos");
  for (const nome of ["entregas", "atencao"]) {
    const bloco = um('[data-bloco="' + nome + '"]');
    bloco.hidden = false;
    blocos.append(bloco);
  }
  preencher("kpi-entregar", "3");
  preencher("kpi-atrasadas", "0");
  for (const nome of ["entregar", "atrasadas"]) preencher("kpi-" + nome + "-marca", fonte);
  id("entregas-dia").innerHTML = clientes.map((c, i) => '<li class="item"><i class="led" data-sinal="info"></i><div><div class="item__o-que">' + c + '</div><div class="item__onde">' + produtos[i] + ' · ' + quantidades[i] + '</div></div><div class="item__acoes">' + situacao("hoje", "info") + botao("Entregue") + '</div></li>').join("");
  id("atencao").innerHTML = '<li class="vazio">Nada vencido ou atrasado.</li>';
}

function carga(i) {
  const item = '<div class="entregas-item">' + campo("Produto", "text", produtos[i]) + campo("Quantidade", "number", quantidades[i]) + botao("Tirar") + '</div>';
  return '<fieldset class="entregas-carga"><legend>Carga ' + (i + 1) + '</legend><div class="entregas-itens">' + item + '</div>' + botao("+ outro produto") + campo("Data da carga", "date", "2026-11-" + (24 + i)) + campo("Data do aviso (em branco, na véspera)", "date") + '<span class="t-nota">Véspera: ' + (23 + i) + '/11/2026</span><label class="campo">Modo<select><option>Entrega</option><option>Retirada</option></select></label>' + campo("Veículo", "text", "Caminhão " + (i + 1)) + '<label class="entregas-opcao"><input type="checkbox"> Monta com Munck</label>' + campo("Observação da carga", "text") + campo("Adicionar NF (XML ou PDF)", "file") + campo("Adicionar CT-e (XML ou PDF)", "file") + botao("Remover carga") + '</fieldset>';
}

function entregas() {
  id("programacao").hidden = false;
  id("cliente").value = clientes[0];
  id("cargas").innerHTML = carga(0) + carga(1);
  id("inicio-semana").value = "2026-11-23";
  id("semana").innerHTML = Array.from({length:7}, (_, i) => {
    const dia = ["segunda-feira","terça-feira","quarta-feira","quinta-feira","sexta-feira","sábado","domingo"][i] + ", " + (23 + i) + "/11";
    const lista = i < 3 ? '<ul class="lista"><li class="entregas-linha"><strong>' + clientes[i] + ' · Vale Claro</strong><span>' + quantidades[i] + ' ' + produtos[i] + ' · Caminhão ' + (i + 1) + '</span><div class="entregas-acoes">' + botao("Editar") + botao("Cancelar") + '</div></li></ul>' : "";
    return '<section class="cartao"><div class="secao"><h2 class="t-secao">' + dia + '</h2><span class="entregas-conta">' + (lista ? "" : '<span class="t-nota">nada programado</span>') + marca(lista ? "1" : "0") + '</span></div>' + lista + '</section>';
  }).join("");
}

function ligar() {
  preencher("ligar-dia","Ligar hoje · segunda-feira, 23/11");
  preencher("feitos","0");
  preencher("total","3");
  preencher("pend-nota","3 por fazer");
  preencher("fonte",crm);
  um("#retornos div").textContent = "Sem registros";
  id("pendentes").innerHTML = clientes.map((c,i) => '<li class="item ligar__item"><div class="ligar__cabeca"><div class="item__o-que">' + c + '</div><div class="item__onde">Vale Claro · parado há ' + (9-i) + ' meses · ' + (5-i) + ' compras</div></div><div class="ligar__contato">' + botao("Ligar") + botao("WhatsApp") + '</div><details class="ligar__detalhe"><summary>Histórico e orçamentos</summary>Sem registros</details><div class="ligar__resultado"><span class="t-rotulo ligar__como">Como foi</span>' + campo("Próximo passo","text") + campo("Data do retorno","date") + campo("Motivo do não","text") + ["Ligou","Sem resposta","Orçamento aberto","Não quer"].map(botao).join("") + '</div></li>').join("");
}

function mais() {
  id("bloco-acessos").hidden = id("bloco-conectar").hidden = false;
  preencher("conexao-estado","Conectado");
}
({hoje, entregas, ligar, mais})[tela]();
document.addEventListener("submit", evento => evento.preventDefault());
document.addEventListener("click", evento => {
  if (evento.target.closest('a[href="#"]')) evento.preventDefault();
});


