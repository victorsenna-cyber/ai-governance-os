// Tela de entrar. Três casos:
//  1. chegou pelo link do e-mail (convite ou "esqueci a senha"): o token vem no #hash → cria a senha;
//  2. tem sessão para renovar: renova em silêncio e volta para a tela de onde veio;
//  3. senão: e-mail e senha.
// A senha vai só para o portal do servidor, que fala com o login (Supabase). Sem biblioteca, sem script inline.
(function () {
  "use strict";
  var $ = function (id) { return document.getElementById(id); };
  var params = new URLSearchParams(location.search);
  var volta = params.get("volta") || "/";
  const destino = new URL("/", location.origin);
  try { destino.href = new URL(volta, location.origin).href; } catch (_) { volta = "/"; }
  if (destino.origin !== location.origin) volta = "/";
  if (volta.charAt(0) !== "/" || volta.charAt(1) === "/" || volta.indexOf("/entrar") === 0) volta = "/";

  function dizer(alvo, texto, sinal) { var a = $(alvo); a.textContent = texto; if (sinal) a.dataset.sinal = sinal; else delete a.dataset.sinal; }
  function postar(rota, corpo) {
    return fetch(rota, { method: "POST", credentials: "same-origin", headers: { "Content-Type": "application/json" }, body: JSON.stringify(corpo || {}) })
      .then(function (r) { return r.json().catch(function () { return {}; }).then(function (j) { return { ok: r.ok, j: j }; }); });
  }
  function ocupado(botao, sim) { botao.disabled = sim; if (sim) botao.setAttribute("aria-busy", "true"); else botao.removeAttribute("aria-busy"); }
  function irEmbora() { location.replace(volta); }

  // 1. link do e-mail
  var hash = new URLSearchParams(location.hash.replace(/^#/, ""));
  if (hash.get("access_token") && /^(invite|recovery|signup|magiclink)$/.test(hash.get("type") || "")) {
    var token = { access_token: hash.get("access_token"), refresh_token: hash.get("refresh_token"), expires_in: Number(hash.get("expires_in")) || 3600 };
    history.replaceState(null, "", location.pathname + location.search);   // o token sai da barra de endereço
    $("marcacao").textContent = hash.get("type") === "invite" ? "Primeiro acesso" : "Nova senha";
    $("titulo").textContent = "Crie sua senha";
    $("frase").textContent = "Depois disso você entra com o seu e-mail e esta senha.";
    $("form-senha").hidden = false;
    $("nova").focus();
    $("form-senha").addEventListener("submit", function (e) {
      e.preventDefault();
      var nova = $("nova").value, repete = $("repete").value;
      if (nova.length < 12) { dizer("aviso-senha", "A senha precisa de 12 caracteres ou mais.", "erro"); return; }
      if (nova !== repete) { dizer("aviso-senha", "As duas não são iguais.", "erro"); return; }
      ocupado($("salvar"), true); dizer("aviso-senha", "Salvando…");
      postar("/api/definir-senha", { access_token: token.access_token, refresh_token: token.refresh_token, expires_in: token.expires_in, senha: nova })
        .then(function (r) { if (r.ok) irEmbora(); else dizer("aviso-senha", r.j.erro || "Não deu para salvar.", "erro"); })
        .catch(function () { dizer("aviso-senha", "Sem conexão com o sistema. Tente de novo.", "erro"); })
        .then(function () { ocupado($("salvar"), false); });
    });
    return;
  }
  if (hash.get("error_description")) {
    dizer("aviso-entrar", "O link expirou ou já foi usado. Peça outro em \"Esqueci a senha\".", "erro");
    history.replaceState(null, "", location.pathname + location.search);
  }

  // 3. e-mail e senha
  function mostrarEntrar() {
    $("form-entrar").hidden = false;
    $("email").focus();
  }
  $("form-entrar").addEventListener("submit", function (e) {
    e.preventDefault();
    var email = $("email").value.trim(), senha = $("senha").value;
    if (!email || !senha) { dizer("aviso-entrar", "Digite o e-mail e a senha.", "erro"); return; }
    ocupado($("entrar"), true); dizer("aviso-entrar", "Entrando…");
    // "lembrar este aparelho" (padrão): fica entrado por 30 dias desde o último uso. Desmarcado: sai ao fechar o navegador.
    postar("/api/entrar", { email: email, senha: senha, lembrar: $("lembrar").checked })
      .then(function (r) { if (r.ok) irEmbora(); else dizer("aviso-entrar", r.j.erro || "Não deu para entrar.", "erro"); })
      .catch(function () { dizer("aviso-entrar", "Sem conexão com o sistema. Tente de novo.", "erro"); })
      .then(function () { ocupado($("entrar"), false); });
  });
  $("esqueci").addEventListener("click", function () {
    var email = $("email").value.trim();
    if (!email) { dizer("aviso-entrar", "Digite o seu e-mail acima e toque de novo em \"Esqueci a senha\".", "erro"); $("email").focus(); return; }
    postar("/api/esqueci", { email: email }).then(function () {
      dizer("aviso-entrar", "Se este e-mail tem acesso, chega nele um link para criar uma senha nova.", "ok");
    });
  });

  // 2. renovar em silêncio
  if (params.has("saiu")) { postar("/api/sair").catch(function () {}).then(mostrarEntrar); return; }
  postar("/api/renovar").then(function (r) { if (r.ok) irEmbora(); else mostrarEntrar(); }).catch(mostrarEntrar);
})();
