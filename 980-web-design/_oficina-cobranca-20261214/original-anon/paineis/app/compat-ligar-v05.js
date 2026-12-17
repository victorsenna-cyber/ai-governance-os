// Adaptador de transporte da cópia congelada. A API continua validando o UUID e a versão.
(function (w) {
  "use strict";
  if (!/^\/v0\.5\/ligar(?:\.html)?$/.test(w.location.pathname)) return;
  const buscar = w.fetch.bind(w), observadas = new Map(), tentativas = new Map();
  function escolher(abertos) {
    return new Promise(resolve => {
      const doc = w.document, caixa = doc.createElement("dialog"), form = doc.createElement("form");
      const campo = doc.createElement("select"), label = doc.createElement("label");
      form.method = "dialog";
      label.textContent = "Selecione o orçamento";
      campo.required = true;
      campo.add(new w.Option("Selecione o orçamento", ""));
      for (const o of abertos) campo.add(new w.Option([o.titulo,o.estagio,o.previsao].filter(Boolean).join(" · "),o.id_crm));
      label.append(campo);
      const confirmar = doc.createElement("button"), voltar = doc.createElement("button");
      confirmar.textContent = "Registrar"; confirmar.value = "registrar";
      voltar.textContent = "Voltar"; voltar.type = "button"; voltar.onclick = () => caixa.close();
      form.append(label,confirmar,voltar); caixa.append(form); doc.body.append(caixa);
      caixa.addEventListener("close", () => {
        caixa.remove();
        resolve(caixa.returnValue === "registrar" ? campo.value : null);
      }, {once:true});
      caixa.showModal(); campo.focus();
    });
  }
  w.fetch = async function (url, op = {}) {
    const destino = new URL(typeof url === "string" ? url : url.url, w.location.href);
    if (destino.origin !== w.location.origin || destino.pathname !== "/api/ligar") return buscar(url, op);
    if ((op.method || "GET").toUpperCase() === "GET") {
      const r = await buscar(url, op);
      if (r.ok) {
        const lista = await r.clone().json();
        for (const c of lista.itens || []) {
          if (observadas.get(c.id) !== c.acao) tentativas.delete(c.id);
          observadas.set(c.id, c.acao ?? null);
        }
      }
      return r;
    }
    const j = JSON.parse(op.body || "{}");
    if (j.acao || Object.hasOwn(j, "anterior") || !observadas.has(j.cliente_id)) return buscar(url, op);
    j.anterior = observadas.get(j.cliente_id);
    if (!j.desfazer) {
      const chave = JSON.stringify(j);
      let pedido = tentativas.get(j.cliente_id);
      if (pedido?.chave !== chave) {
        let indicado = j.indicado;
        if (j.resultado === "orcamento" && !indicado) {
          const ficha = await buscar("/api/ligar?cliente=" + encodeURIComponent(j.cliente_id), {cache:"no-store"});
          if (!ficha.ok) return ficha;
          const {abertos} = await ficha.json();
          if (abertos.length) {
            indicado = await escolher(abertos);
            if (!indicado) return w.Response.json({erro:"Selecione o orçamento."},{status:409});
          }
        }
        pedido = {chave, id:w.crypto.randomUUID(), indicado};
        tentativas.set(j.cliente_id,pedido);
      }
      j.acao = pedido.id;
      if (pedido.indicado) j.indicado = pedido.indicado;
    }
    return buscar(url, {...op, body:JSON.stringify(j)});
  };
})(window);
