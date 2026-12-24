// Service worker do aplicativo "Fabricaxé" (16/11/2026). Faz duas coisas e só elas:
//  1. deixa o sistema ser instalado na tela inicial do celular (o navegador exige um);
//  2. sem internet, mostra a página "Sem conexão" no lugar da tela em branco.
// Não guarda tela, número nem resposta do portal: dado da empresa nunca fica no aparelho.
var CACHE = "fabricax-v1";
var GUARDA = ["/offline.html", "/design/tokens.css", "/design/componentes.css", "/pagina.css",
              "/design/marca-gpr.png", "/design/logo-fabricax.png"];

self.addEventListener("install", function (e) {
  e.waitUntil(caches.open(CACHE).then(function (c) { return c.addAll(GUARDA); }).then(function () { return self.skipWaiting(); }));
});

self.addEventListener("activate", function (e) {
  e.waitUntil(caches.keys().then(function (nomes) {
    return Promise.all(nomes.filter(function (n) { return n !== CACHE; }).map(function (n) { return caches.delete(n); }));
  }).then(function () { return self.clients.claim(); }));
});

self.addEventListener("fetch", function (e) {
  if (e.request.mode !== "navigate") return;            // o resto vai direto para a rede, como sempre
  e.respondWith(fetch(e.request).catch(function () { return caches.match("/offline.html"); }));
});
