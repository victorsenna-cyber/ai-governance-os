// Tela Mais (16/11/2026, noite): o botão "Instalar" do aplicativo e o atalho de Acessos só para quem administra.
// Sem script inline.
(function () {
  "use strict";
  var $ = function (id) { return document.getElementById(id); };
  var pedido = null;
  var instalado = window.matchMedia && window.matchMedia("(display-mode: standalone)").matches || window.navigator.standalone;
  if (instalado) {
    $("app-titulo").textContent = "Aberto como aplicativo";
    $("app-como").textContent = "O Qxfaby já está na tela inicial deste aparelho.";
  }
  window.addEventListener("beforeinstallprompt", function (e) {
    e.preventDefault(); pedido = e; $("instalar").hidden = false;
  });
  $("instalar").addEventListener("click", function () {
    if (!pedido) return;
    pedido.prompt();
    pedido.userChoice.then(function () { pedido = null; $("instalar").hidden = true; });
  });
  window.addEventListener("appinstalled", function () { $("instalar").hidden = true; $("app-como").textContent = "Instalado. Abra pelo ícone Qxfaby na tela inicial."; });
  async function consultar(metodo) {
    var resposta = await fetch("/api/conectar", {method: metodo, cache: "no-store"});
    if (resposta.status === 403 || resposta.status === 401) $("bloco-conectar").hidden = true;
    if (!resposta.ok) throw new Error();
    return resposta.json();
  }
  let proxima;
  async function atualizar(somenteEstado = false) {
    var botao = $("conexao-atualizar"), qr = $("conexao-qr"), estado = $("conexao-estado");
    if (botao.disabled) return;
    botao.disabled = true;
    clearTimeout(proxima);
    if (somenteEstado !== true) { qr.hidden = true; qr.removeAttribute("src"); }
    estado.textContent = "Consultando…";
    try {
      var dados = await consultar("GET");
      if (dados.estado !== "open" && (somenteEstado !== true || qr.hidden)) dados = await consultar("POST");
      if (dados.estado === "open") { qr.hidden = true; qr.removeAttribute("src"); }
      else proxima = setTimeout(() => atualizar(true), 10000);
      estado.textContent = dados.estado === "open" ? "Conectado" : "Desconectado";
      if (dados.qr) {
        qr.src = dados.qr;
        qr.hidden = false;
      }
    } catch (_) {
      qr.hidden = true; qr.removeAttribute("src");
      estado.textContent = "Conexão indisponível. Tente novamente.";
    } finally {
      botao.disabled = false;
    }
  }
  gsDetalhe($("abrir-conexao"), "Conectar o WhatsApp", $("conexao-detalhe"));
  $("conexao-atualizar").addEventListener("click", atualizar);
  if (window.gsEu) window.gsEu.then(function (eu) {
    $("bloco-acessos").hidden = !(eu.pode || {}).acessos;
    if (!(eu.pode || {}).conectar) return;
    $("bloco-conectar").hidden = false;
    atualizar();
  }).catch(function () {});
})();
