// Tela de acessos (só administrador e dono): libera, muda e tira o acesso de cada pessoa,
// por e-mail, com nível de permissão e setores. Quem grava é o portal (/api/acessos), com a
// chave de serviço que fica só no servidor. Sem biblioteca, sem script inline.
(function () {
  "use strict";
  var $ = function (id) { return document.getElementById(id); };
  var EXPLICA = {
    administrador: "Libera e tira acessos e vê a empresa toda. Não vê o pessoal do Qxdonó.",
    gestao: "Vê e acompanha tudo dos setores marcados, inclusive as tarefas de todos deles.",
    operador: "Usa o sistema nos setores marcados: vê, envia relatórios e recebe as próprias tarefas.",
    leitura: "Só vê o que é dos setores marcados. Não envia nada."
  };
  var ESTADO = { ativo: ["ok", "ok"], convidado: ["atencao", "atencao"], "sem acesso": ["erro", "erro"] };
  var catalogo = { niveis: {}, setores: {} }, editando = null, eu = null;

  function el(tag, classe, texto) { var e = document.createElement(tag); if (classe) e.className = classe; if (texto != null) e.textContent = texto; return e; }
  function dizer(texto, sinal) { var a = $("aviso"); a.textContent = texto; if (sinal) a.dataset.sinal = sinal; else delete a.dataset.sinal; }
  function quando(iso) { if (!iso) return ""; var d = new Date(iso); return isNaN(d) ? "" : d.toLocaleDateString("pt-BR", { day: "2-digit", month: "2-digit" }); }
  function pedir(metodo, rota, corpo) {
    if (window.gsPedir) return window.gsPedir(metodo, rota, corpo);
    return fetch(rota, { method: metodo, credentials: "same-origin", headers: corpo ? { "Content-Type": "application/json" } : {}, body: corpo ? JSON.stringify(corpo) : undefined })
      .then(function (r) {
        if (r.status === 401) { location.href = "/entrar?volta=/acessos"; return Promise.reject(); }
        return r.json().catch(function () { return {}; }).then(function (j) { return r.ok ? j : Promise.reject(j); });
      });
  }

  function montarCatalogo() {
    var nivel = $("nivel");
    Object.keys(catalogo.niveis).forEach(function (k) {
      if (nivel.querySelector('option[value="' + k + '"]')) return;
      var o = el("option", null, catalogo.niveis[k]); o.value = k; nivel.appendChild(o);
    });
    var caixa = $("setores-opcoes");
    if (caixa.childElementCount) return;
    Object.keys(catalogo.setores).forEach(function (k) {
      var rotulo = el("label", "setores__opcao"), c = document.createElement("input");
      c.type = "checkbox"; c.value = k; c.name = "setor";
      rotulo.appendChild(c); rotulo.appendChild(document.createTextNode(" " + catalogo.setores[k]));
      caixa.appendChild(rotulo);
    });
  }
  function caixas() { return Array.prototype.slice.call(document.querySelectorAll('input[name="setor"]')); }
  function aoMudarNivel() {
    var n = $("nivel").value, admin = n === "administrador";
    $("explica-nivel").textContent = EXPLICA[n] || "";
    caixas().forEach(function (c) { c.disabled = admin; if (admin) c.checked = true; });
    $("explica-setores").textContent = admin ? "Administrador vê todos os setores." : "Ela só vê e usa o que é dos setores marcados.";
  }
  $("nivel").addEventListener("change", aoMudarNivel);

  function limpar() {
    editando = null; $("form-acesso").reset(); $("email").disabled = false;
    $("acesso-operacao").textContent = "Liberar acesso";
    $("salvar").textContent = "Liberar acesso"; $("limpar").hidden = true; aoMudarNivel();
  }
  $("limpar").addEventListener("click", function () { limpar(); dizer(""); $("acessos-lista-titulo").focus(); });

  function editar(a) {
    editando = a; $("email").value = a.email; $("email").disabled = true; $("nome").value = a.nome || "";
    $("nivel").value = a.nivel === "nenhum" ? "" : a.nivel;
    caixas().forEach(function (c) { c.checked = a.setores.indexOf(c.value) >= 0; });
    aoMudarNivel();
    $("acesso-operacao").textContent = "Editar acesso";
    $("salvar").textContent = a.nivel === "nenhum" ? "Devolver o acesso" : "Salvar mudança";
    $("limpar").hidden = false; dizer("");
    $("acesso-operacao").focus();
  }

  $("form-acesso").addEventListener("submit", function (e) {
    e.preventDefault();
    var corpo = {
      email: $("email").value.trim(), nome: $("nome").value.trim(), nivel: $("nivel").value,
      setores: caixas().filter(function (c) { return c.checked; }).map(function (c) { return c.value; })
    };
    if (!corpo.email) { dizer("Digite o e-mail da pessoa.", "erro"); $("email").focus(); return; }
    if (!corpo.nivel) { dizer("Escolha o nível de permissão.", "erro"); $("nivel").focus(); return; }
    if (corpo.nivel !== "administrador" && !corpo.setores.length) { dizer("Marque ao menos um setor.", "erro"); return; }
    var botao = $("salvar"); botao.disabled = true; botao.setAttribute("aria-busy", "true"); dizer("Salvando…");
    pedir("POST", "/api/acessos", corpo)
      .then(function (f) {
        dizer(editando ? "Acesso de " + f.email + " atualizado." : "Acesso liberado. " + f.email + " recebe agora um e-mail para criar a senha.", "ok");
        limpar(); carregar(); $("acessos-lista-titulo").focus();
      })
      .catch(function (j) { if (j) dizer((j && j.erro) || "Não deu para salvar.", "erro"); })
      .then(function () { botao.disabled = false; botao.removeAttribute("aria-busy"); });
  });

  function acao(a, rota, frase) {
    pedir("POST", "/api/acessos/" + encodeURIComponent(a.id) + "/" + rota)
      .then(function () { dizer(frase, "ok"); carregar(); })
      .catch(function (j) { if (j) dizer((j && j.erro) || "Não deu.", "erro"); });
  }

  function desenhar(lista) {
    var ul = $("lista"); ul.textContent = "";
    if (!lista.length) { ul.appendChild(el("li", "vazio", "Ninguém além de você ainda.")); return; }
    lista.forEach(function (a) {
      var s = ESTADO[a.estado] || ESTADO.convidado;
      var li = el("li", "item"), led = el("i", "led"), meio = el("div");
      led.dataset.sinal = s[0];
      meio.appendChild(el("div", "item__o-que", (a.nome ? a.nome + " · " : "") + a.email));
      var setores = a.nivel === "dono" || a.nivel === "administrador" ? "todos os setores"
        : a.setores.map(function (k) { return catalogo.setores[k] || k; }).join(", ");
      var nivel = a.nivel === "dono" ? "Dono" : (catalogo.niveis[a.nivel] || "Sem acesso");
      meio.appendChild(el("div", "item__onde", nivel + (a.nivel === "nenhum" ? "" : " · " + setores) +
        (a.ultimo_login ? " · entrou em " + quando(a.ultimo_login) : "")));
      // adoção (16/11/2026): em quantos dos últimos 7 usou o sistema e quantas ações fez (ligar, visto, entregue, importar, folha)
      if (a.uso && a.nivel !== "nenhum") {
        var u = a.uso;
        meio.appendChild(el("div", "item__onde acessos__uso", u.dias
          ? "Usou em " + u.dias + " de 7 dias · " + u.acoes + (u.acoes === 1 ? " ação" : " ações") + " na semana"
          : "Não usou nos últimos 7 dias"));
      }
      li.appendChild(led); li.appendChild(meio);
      li.appendChild(el("span", "status status--" + s[1], a.estado));
      if (a.nivel !== "dono" && !(eu && eu.usuario === a.email)) {
        var botoes = el("div", "acessos__botoes");
        var b1 = el("button", "botao botao--fantasma", a.nivel === "nenhum" ? "Devolver" : "Mudar");
        b1.type = "button"; b1.addEventListener("click", function () { editar(a); }); botoes.appendChild(b1);
        if (a.nivel !== "nenhum") {
          if (a.estado === "convidado") {
            var b2 = el("button", "botao botao--fantasma", "Reenviar e-mail"); b2.type = "button";
            b2.addEventListener("click", function () { acao(a, "reenviar", "E-mail reenviado para " + a.email + "."); });
            botoes.appendChild(b2);
          }
          var b3 = el("button", "botao botao--fantasma", "Tirar acesso"); b3.type = "button";
          b3.addEventListener("click", function () {
            if (b3.dataset.confirma) { acao(a, "tirar", "Acesso de " + a.email + " tirado. Ele sai do sistema em até 30 segundos."); return; }
            b3.dataset.confirma = "1"; b3.textContent = "Toque de novo para tirar";
            setTimeout(function () { delete b3.dataset.confirma; b3.textContent = "Tirar acesso"; }, 4000);
          });
          botoes.appendChild(b3);
        }
        li.appendChild(botoes);
      }
      ul.appendChild(li);
    });
  }

  function carregar() {
    pedir("GET", "/api/acessos")
      .then(function (j) { catalogo = { niveis: j.niveis, setores: j.setores }; montarCatalogo(); aoMudarNivel(); desenhar(j.acessos); })
      .catch(function (j) {
        var ul = $("lista"); ul.textContent = "";
        ul.appendChild(el("li", "vazio", (j && j.erro) || "Não deu para carregar os acessos agora."));
      });
  }
  pedir("GET", "/api/eu").then(function (j) { eu = j; $("quem").textContent = "você: " + j.usuario + " · " + j.nivel_nome; }).catch(function () {});
  carregar();
})();
