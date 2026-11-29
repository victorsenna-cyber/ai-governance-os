// Tela Mais (16/11/2026, noite): o botão "Instalar" do aplicativo e o atalho de Acessos só para quem administra.
// Sem script inline.
(function () {
  "use strict";
  var $ = function (id) { return document.getElementById(id); };
  var pedido = null;
  var instalado = window.matchMedia && window.matchMedia("(display-mode: standalone)").matches || window.navigator.standalone;
  if (instalado) {
    $("app-titulo").textContent = "Aberto como aplicativo";
    $("app-como").textContent = "O Fabricaxé já está na tela inicial deste aparelho.";
  }
  window.addEventListener("beforeinstallprompt", function (e) {
    e.preventDefault(); pedido = e; $("instalar").hidden = false;
  });
  $("instalar").addEventListener("click", function () {
    if (!pedido) return;
    pedido.prompt();
    pedido.userChoice.then(function () { pedido = null; $("instalar").hidden = true; });
  });
  window.addEventListener("appinstalled", function () { $("instalar").hidden = true; $("app-como").textContent = "Instalado. Abra pelo ícone Fabricaxé na tela inicial."; });
  if (window.gsEu) window.gsEu.then(function (eu) { if (!(eu.pode || {}).acessos) $("ir-acessos").hidden = true; }).catch(function () {});
})();
