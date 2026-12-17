// ---------- vetos da direção E e medidas próprias deste produto (rodam na página) ----------
function medirE() {
  const vis = el => { const s = getComputedStyle(el), r = el.getBoundingClientRect(); return s.visibility !== "hidden" && s.display !== "none" && r.width > 0 && r.height > 0 && !el.closest("[hidden]"); };
  const nome = el => el.tagName.toLowerCase() + (el.id ? "#" + el.id : "") + (typeof el.className === "string" && el.className.trim() ? "." + el.className.trim().split(/\s+/).slice(0, 3).join(".") : "");
  const curto = el => (el.getAttribute("aria-label") || el.textContent || el.tagName).replace(/\s+/g, " ").trim().slice(0, 40);
  const nums = v => (v.match(/[\d.]+/g) || []).map(Number);
  const fundo = el => { for (let a = el; a; a = a.parentElement) { const s = getComputedStyle(a); const c = nums(s.backgroundColor); if (c.length >= 3 && (c[3] === undefined || c[3] > 0.5)) return c.slice(0, 3).join(","); } return null; };
  const temTexto = el => [...el.childNodes].some(n => n.nodeType === 3 && n.textContent.trim());
  const ACENTO = "233,162,59", ACENTO_FG = "21,18,14", MARCA_CLARO = "166,104,8";
  // texto sobre a cor de marca do acento (no claro, --accent-mark #A66808 é distinto do preenchimento) e texto sobre o preenchimento que não é o --accent-fg
  const sobreMarca = [], sobreAcento = [];
  for (const el of document.querySelectorAll("body *")) {
    if (!vis(el) || !temTexto(el)) continue;
    const f = fundo(el), cor = nums(getComputedStyle(el).color).slice(0, 3).join(",");
    if (f === MARCA_CLARO) sobreMarca.push(`${curto(el)} (${nome(el)}) cor ${cor}`);
    if (f === ACENTO && cor !== ACENTO_FG) sobreAcento.push(`${curto(el)} (${nome(el)}) cor ${cor}`);
  }
  // botões primários: a classe da casa e qualquer controle com preenchimento âmbar e texto
  const primarios = [];
  for (const el of document.querySelectorAll("button, a, [role=button], input[type=submit]")) {
    if (!vis(el)) continue;
    const bg = nums(getComputedStyle(el).backgroundColor).slice(0, 3).join(",");
    const ehPrim = el.matches(".sis-btn.primario, .primario") || (bg === ACENTO && el.textContent.trim().length > 1);
    if (ehPrim) primarios.push(`${curto(el)} (${nome(el)}${el.closest("article, .sis-card, li") ? " · dentro de " + nome(el.closest("article, .sis-card, li")) : ""})`);
  }
  // cartão tracejado: o que tem borda tracejada, e se há ação por trás
  const tracejados = [];
  for (const el of document.querySelectorAll("body *")) {
    if (!vis(el)) continue;
    const s = getComputedStyle(el);
    if (![s.borderTopStyle, s.borderLeftStyle, s.borderBottomStyle].includes("dashed")) continue;
    const acao = el.matches("button, a[href], [role=button], label, summary") || !!el.querySelector("button, a[href], input, select, textarea");
    tracejados.push({el: nome(el), texto: curto(el), acao, vazioCol: el.matches(".sis-vazio-col"), tam: `${Math.round(el.getBoundingClientRect().width)}×${Math.round(el.getBoundingClientRect().height)}`});
  }
  // formatos de dinheiro e de número na tela
  const formatos = {}, exemplos = {};
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  for (let n = walker.nextNode(); n; n = walker.nextNode()) {
    const el = n.parentElement; if (!el || !vis(el) || el.closest("script,style,option")) continue;
    for (const m of n.textContent.matchAll(/[−\-+]?\s?R\$\s?[−\-]?\s?[\d.,]+(\s?(mil|mi|k|M))?/g)) {
      const t = m[0];
      const k = /mil|mi\b|k|M/.test(t) ? "abreviado (mil/k)" : /,\d{2}\b/.test(t) ? "com centavos" : "sem centavos";
      const sinal = /^−/.test(t) ? " · sinal −" : /^-/.test(t) ? " · sinal -" : /R\$\s?[−\-]/.test(t) ? " · sinal depois do R$" : "";
      formatos[k + sinal] = (formatos[k + sinal] || 0) + 1; (exemplos[k + sinal] = exemplos[k + sinal] || []).length < 3 && exemplos[k + sinal].push(t.trim());
    }
    for (const m of n.textContent.matchAll(/\b\d{1,3}(\.\d{3})+(,\d+)?\b|\b\d+,\d+\s?%|\b\d+(\.\d+)?\s?%/g)) {
      const t = m[0], k = /%/.test(t) ? (/,/.test(t) ? "porcentagem com vírgula" : /\./.test(t) ? "porcentagem com ponto" : "porcentagem inteira") : "milhar com ponto";
      formatos[k] = (formatos[k] || 0) + 1; (exemplos[k] = exemplos[k] || []).length < 3 && exemplos[k].push(t);
    }
  }
  // raios, espaços e alturas de controle em uso
  const raios = {}, espacos = {}, controles = {};
  for (const el of document.querySelectorAll("body *")) {
    if (!vis(el)) continue;
    const s = getComputedStyle(el);
    const r = s.borderTopLeftRadius; if (r && r !== "0px") raios[r] = (raios[r] || 0) + 1;
    for (const p of ["paddingTop", "paddingLeft", "rowGap", "columnGap", "marginBottom"]) { const v = s[p]; if (v && v !== "0px" && v !== "normal") espacos[v] = (espacos[v] || 0) + 1; }
    if (el.matches("button, a.sis-btn, .sis-pill, select, input:not([type=checkbox]):not([type=radio]), .sis-chip")) {
      const k = `${el.matches(".sis-chip") ? "chip" : el.matches(".sis-pill") ? "pílula" : el.matches("select, input") ? "campo" : el.matches(".sis-btn") ? "botão" : "outro botão"} ${Math.round(el.getBoundingClientRect().height)}`;
      controles[k] = (controles[k] || 0) + 1;
    }
  }
  // número sem marcação de fonte por perto: a tela tem .sis-src? quantos números-herói/KPI
  const marcacoes = [...document.querySelectorAll(".sis-src")].filter(vis).map(e => e.textContent.replace(/\s+/g, " ").trim().slice(0, 50));
  const herois = [...document.querySelectorAll(".sis-hero b, .sis-kpi b, .sis-card-v")].filter(vis).length;
  // trilha e título da tela
  const trilha = (document.querySelector(".sis-top") || {}).innerText?.split("\n").slice(0, 3).join(" / ") || "";
  return {sobreMarca: [...new Set(sobreMarca)].slice(0, 20), sobreAcento: [...new Set(sobreAcento)].slice(0, 20), primarios,
    tracejados: tracejados.slice(0, 20), formatos, exemplos, raiosUso: raios, espacosUso: espacos, controles, marcacoes: [...new Set(marcacoes)].slice(0, 10), herois, trilha,
    tema: document.documentElement.dataset.theme, altura: document.documentElement.scrollHeight};
}
