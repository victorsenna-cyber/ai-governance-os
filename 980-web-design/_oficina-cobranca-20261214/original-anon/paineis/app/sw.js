// Service worker do aplicativo "Qxfaby" (16/11/2026). Faz duas coisas e só elas:
//  1. deixa o sistema ser instalado na tela inicial do celular (o navegador exige um);
//  2. sem internet, mostra a página "Sem conexão" no lugar da tela em branco.
// Não guarda tela, número nem resposta do portal: dado da empresa nunca fica no aparelho.
var CACHE = "qxfabe-ui-uiux-20261209";
var GUARDA = ["/offline.html", "/design/tokens.css", "/design/componentes.css", "/pagina.css",
              "/design/tema.js", "/design/marca-gpr.png", "/design/logo-qxfabe.png"];

self.addEventListener("install", function (e) {
  e.waitUntil(caches.open(CACHE).then(function (c) { return c.addAll(GUARDA); }).then(function () { return self.skipWaiting(); }));
});

self.addEventListener("activate", function (e) {
  e.waitUntil(caches.keys().then(function (nomes) {
    return Promise.all(nomes.filter(function (n) { return n !== CACHE && /^qxfabe-(v[0-9]+|ui-[0-9]+)$/.test(n); }).map(function (n) { return caches.delete(n); }));
  }).then(function () { return self.clients.claim(); }));
});

self.addEventListener("fetch", function (e) {
  if (e.request.mode !== "navigate") {
    const url = new URL(e.request.url);
    if (e.request.method === "GET" && url.origin === self.location.origin && GUARDA.includes(url.pathname)) {
      e.respondWith(fetch(e.request).catch(() => caches.match(url.pathname)));
    }
    return;
  }
  // 23/11/2026: "no-cache" = sempre confere com o servidor. Sem isso o navegador reaproveitava a tela antiga
  // de Entregas (sem "+ produto") guardada antes da publicação.
  e.respondWith(fetch(e.request, {cache: "no-cache"}).catch(function () { return caches.match("/offline.html"); }));
});
