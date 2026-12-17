// ---------- medidas no documento (rodam na página) ----------
function medirNaTela() {
  const vis = el => { const s = getComputedStyle(el), r = el.getBoundingClientRect(); return s.visibility !== "hidden" && s.display !== "none" && r.width > 0 && r.height > 0 && !el.closest("[hidden]"); };
  const nome = el => el.tagName.toLowerCase() + (el.id ? "#" + el.id : "") + (typeof el.className === "string" && el.className.trim() ? "." + el.className.trim().split(/\s+/).join(".") : "");
  const curto = el => (el.getAttribute("aria-label") || el.textContent || el.tagName).replace(/\s+/g, " ").trim().slice(0, 32);
  const tamanhos = {}, pesos = {}, familias = {}, letraNeg = [], caixa = [], italico = [], semTabular = [], numEsquerda = [];
  for (const el of document.querySelectorAll("body *")) {
    if (!vis(el)) continue;
    const temTexto = [...el.childNodes].some(n => n.nodeType === 3 && n.textContent.trim());
    if (!temTexto) continue;
    const s = getComputedStyle(el), t = el.textContent.replace(/\s+/g, " ").trim().slice(0, 30), px = parseFloat(s.fontSize);
    tamanhos[px] = (tamanhos[px] || 0) + 1;
    pesos[s.fontWeight] = (pesos[s.fontWeight] || 0) + 1;
    const fam = s.fontFamily.split(",")[0].replace(/"/g, "").trim(); familias[fam] = (familias[fam] || 0) + 1;
    const ls = s.letterSpacing === "normal" ? 0 : parseFloat(s.letterSpacing);
    if (ls < 0 && px < 16) letraNeg.push(`${t} (${px}px, ${s.letterSpacing})`);
    if (s.textTransform === "uppercase") caixa.push(`${t} (${px}px, ${s.letterSpacing})`);
    if (s.fontStyle === "italic") italico.push(t);
    if (/\d/.test(t) && !/tabular-nums/.test(s.fontVariantNumeric)) semTabular.push(`${t} (${nome(el)})`);
  }
  // coluna numérica: célula com valor (R$, %, número) que não está à direita
  for (const td of document.querySelectorAll("td, th")) {
    if (!vis(td)) continue;
    const t = td.textContent.trim();
    if (/^(R\$\s?)?-?[\d.,]+\s?(%|dias)?$|^R\$/.test(t) && getComputedStyle(td).textAlign !== "right" && getComputedStyle(td).textAlign !== "end")
      numEsquerda.push(`${t.slice(0, 20)} (${nome(td.closest("table") || td)}, ${getComputedStyle(td).textAlign})`);
  }
  // alvos de toque
  const alvos = [];
  for (const el of document.querySelectorAll("button, a[href], input, select, textarea, summary, [role=button], [tabindex='0']")) {
    if (!vis(el)) continue;
    if (el.tagName === "INPUT" && ["checkbox", "radio"].includes(el.type) && el.closest("label")) continue;
    const r = el.getBoundingClientRect();
    if (r.width < 44 || r.height < 44) alvos.push(`${curto(el)} · ${Math.round(r.width)}×${Math.round(r.height)} (${nome(el)})`);
  }
  // ícones
  const icones = {};
  for (const svg of document.querySelectorAll("svg")) {
    if (!vis(svg) || svg.closest(".leaflet-container")) continue;
    const r = svg.getBoundingClientRect(), s = getComputedStyle(svg);
    const k = `${Math.round(r.width)}×${Math.round(r.height)} · traço ${s.strokeWidth} · ${typeof svg.className.baseVal === "string" ? svg.className.baseVal || "(sem classe)" : ""}`;
    icones[k] = (icones[k] || 0) + 1;
  }
  const imagens = [...document.querySelectorAll("img")].filter(vis).filter(i => !i.closest(".leaflet-container")).map(i => `${i.getAttribute("src")} ${Math.round(i.getBoundingClientRect().width)}×${Math.round(i.getBoundingClientRect().height)}`);
  const emoji = [...document.body.innerText.matchAll(/\p{Extended_Pictographic}/gu)].map(m => m[0]);
  // pontuação em rótulo, botão e título
  const pontuacao = [];
  for (const el of document.querySelectorAll("button, label, h1, h2, h3, th, .sis-btn, .sis-chip, .sis-pill, .sis-card-h, summary, a")) {
    if (!vis(el)) continue;
    const t = el.textContent.replace(/\s+/g, " ").trim();
    if (/!/.test(t) || (/\.$/.test(t) && t.length < 50 && t.split(/[.!?]\s/).length < 2)) pontuacao.push(`${el.tagName.toLowerCase()}: "${t.slice(0, 60)}"`);
  }
  // coisa igual com tamanho igual: irmãos com a mesma tag e classe
  const iguais = [];
  const vistos = new Set();
  for (const pai of document.querySelectorAll("body *")) {
    if (!vis(pai) || pai.children.length < 2) continue;
    const grupos = {};
    for (const f of pai.children) { if (!vis(f)) continue; const k = f.tagName + "." + (typeof f.className === "string" ? f.className.trim() : ""); (grupos[k] = grupos[k] || []).push(f); }
    for (const [k, fs] of Object.entries(grupos)) {
      if (fs.length < 2 || !/^(LI|TR|A|BUTTON|ARTICLE|SECTION|DIV|LABEL|DETAILS)\./.test(k)) continue;
      const alturas = fs.map(f => Math.round(f.getBoundingClientRect().height)), larg = fs.map(f => Math.round(f.getBoundingClientRect().width));
      const topos = fs.map(f => Math.round(f.getBoundingClientRect().top));
      const mesmaFila = topos.every(t => t === topos[0]);
      const da = Math.max(...alturas) - Math.min(...alturas);
      const chave = nome(pai) + " > " + k;
      if (vistos.has(chave)) continue; vistos.add(chave);
      if (da > 1) iguais.push({grupo: chave, n: fs.length, mesmaFila, alturas: [...new Set(alturas)].sort((a, b) => a - b), larguras: [...new Set(larg)].sort((a, b) => a - b)});
    }
  }
  // estouro e rolagem horizontal
  const estouro = {pagina: document.documentElement.scrollWidth - innerWidth, rolam: [], cortados: []};
  for (const el of document.querySelectorAll("body *")) {
    if (!vis(el)) continue;
    const s = getComputedStyle(el);
    if (el.scrollWidth > el.clientWidth + 1 && el.clientWidth > 0) {
      if (/auto|scroll/.test(s.overflowX)) estouro.rolam.push(`${nome(el)} ${el.scrollWidth}>${el.clientWidth}`);
      else if (/hidden|clip/.test(s.overflowX) && !/ellipsis/.test(s.textOverflow)) estouro.cortados.push(`${nome(el)} ${el.scrollWidth}>${el.clientWidth}`);
    }
    const r = el.getBoundingClientRect();
    if (r.right > innerWidth + 1 && !el.closest(".leaflet-container") && s.position !== "fixed") estouro.cortados.push(`${nome(el)} passa da tela: direita ${Math.round(r.right)}`);
  }
  estouro.rolam = [...new Set(estouro.rolam)].slice(0, 20); estouro.cortados = [...new Set(estouro.cortados)].slice(0, 20);
  // cor: matiz 150–200 e degradês, em todo elemento e pseudo
  const rgb = v => { const m = v.match(/rgba?\(([^)]+)\)/g); return m ? m.map(x => x.match(/[\d.]+/g).map(Number)) : []; };
  const hsl = ([r, g, b]) => { r /= 255; g /= 255; b /= 255; const mx = Math.max(r, g, b), mn = Math.min(r, g, b), l = (mx + mn) / 2, d = mx - mn;
    if (!d) return [0, 0, l]; const s = d / (1 - Math.abs(2 * l - 1)); let h = mx === r ? ((g - b) / d) % 6 : mx === g ? (b - r) / d + 2 : (r - g) / d + 4; h *= 60; if (h < 0) h += 360; return [h, s, l]; };
  const matiz = [], fundos = {}, ambar = {};
  const props = ["color", "backgroundColor", "borderTopColor", "borderLeftColor", "outlineColor", "fill", "stroke", "boxShadow", "textDecorationColor", "backgroundImage"];
  for (const el of document.querySelectorAll("*")) {
    if (el.closest(".leaflet-tile-pane")) continue;
    for (const pseudo of [null, "::before", "::after"]) {
      const s = getComputedStyle(el, pseudo);
      if (pseudo && (s.content === "none" || s.content === "normal")) continue;
      for (const p of props) {
        for (const c of rgb(s[p])) { if (c[3] === 0) continue; const [h, sat] = hsl(c); if (sat > 0.15 && !(h >= 26 && h <= 46) && !(h >= 125 && h <= 152) && !(h <= 12 || h >= 348)) matiz.push(`${nome(el)}${pseudo || ""} ${p} rgb(${c.slice(0, 3)}) matiz ${Math.round(h)}°`); if (sat > 0.15 && h >= 26 && h <= 46) ambar[`rgb(${c.slice(0, 3)})${c[3] !== undefined && c[3] < 1 ? " a" + c[3] : ""}`] = (ambar[`rgb(${c.slice(0, 3)})${c[3] !== undefined && c[3] < 1 ? " a" + c[3] : ""}`] || []).concat(`${nome(el)}${pseudo || ""} ${p}`).slice(0, 4); }
      }
      if (s.backgroundImage && s.backgroundImage !== "none") fundos[s.backgroundImage.slice(0, 220)] = (fundos[s.backgroundImage.slice(0, 220)] || []).concat(nome(el) + (pseudo || "")).slice(0, 4);
    }
  }
  // movimento: transition all e propriedades de layout
  const mov = {all: [], layout: [], duracoes: {}, curvas: {}, animacoes: []};
  for (const el of document.querySelectorAll("*")) {
    const s = getComputedStyle(el);
    const ps = s.transitionProperty.split(",").map(x => x.trim()), ds = s.transitionDuration.split(",").map(x => x.trim());
    if (ds.every(d => d === "0s")) { if (s.animationName !== "none") mov.animacoes.push(`${nome(el)} ${s.animationName} ${s.animationDuration} ${s.animationIterationCount}`); continue; }
    if (ps.includes("all")) mov.all.push(nome(el));
    for (const p of ps) if (/^(width|height|top|left|right|bottom|margin|padding|max-height|max-width)/.test(p)) mov.layout.push(`${nome(el)} ${p}`);
    for (const d of ds) mov.duracoes[d] = (mov.duracoes[d] || 0) + 1;
    for (const c of s.transitionTimingFunction.split(/,(?![^(]*\))/)) mov.curvas[c.trim()] = (mov.curvas[c.trim()] || 0) + 1;
    if (s.animationName !== "none") mov.animacoes.push(`${nome(el)} ${s.animationName} ${s.animationDuration} ${s.animationIterationCount}`);
  }
  for (const k of ["all", "layout", "animacoes"]) mov[k] = [...new Set(mov[k])].slice(0, 25);
  // raio aninhado: filho com raio dentro de pai com raio e superfície
  const raios = [];
  const sup = s => (s.backgroundColor !== "rgba(0, 0, 0, 0)" || s.backgroundImage !== "none" || parseFloat(s.borderTopWidth) > 0);
  for (const el of document.querySelectorAll("body *")) {
    if (!vis(el)) continue;
    const s = getComputedStyle(el), ri = parseFloat(s.borderTopLeftRadius);
    if (!ri || !sup(s)) continue;
    const pai = el.parentElement; if (!pai) continue;
    const sp = getComputedStyle(pai), re = parseFloat(sp.borderTopLeftRadius);
    if (!re || !sup(sp) || /hidden|clip/.test(sp.overflow)) continue;
    const a = el.getBoundingClientRect(), b = pai.getBoundingClientRect();
    const gap = Math.round(Math.min(a.top - b.top, a.left - b.left));
    if (gap < 0 || gap > 28) continue;
    const ideal = Math.max(0, re - gap);
    if (Math.abs(ri - ideal) > 2 && ri < 900 && re < 900) raios.push(`${nome(pai)} (${re}) > ${nome(el)} (${ri}), folga ${gap} → ideal ${ideal}`);
  }
  // espaço fora da grade de 4 (calculado)
  const grade = {};
  for (const el of document.querySelectorAll("body *")) {
    if (!vis(el)) continue;
    const s = getComputedStyle(el);
    for (const p of ["paddingTop", "paddingRight", "paddingBottom", "paddingLeft", "marginTop", "marginBottom", "rowGap", "columnGap"]) {
      const v = parseFloat(s[p]); if (!v || isNaN(v)) continue;
      if (Math.abs(v) % 4 > 0.01) { const k = `${p} ${+v.toFixed(2)}`; grade[k] = (grade[k] || []).concat(nome(el)).slice(0, 3); }
    }
  }
  return {tamanhos, pesos, familias, letraNeg: [...new Set(letraNeg)].slice(0, 20), caixa: [...new Set(caixa)].slice(0, 30), italico,
    semTabular: [...new Set(semTabular)].slice(0, 40), numEsquerda: [...new Set(numEsquerda)].slice(0, 20), alvos: [...new Set(alvos)],
    icones, imagens, emoji, pontuacao: [...new Set(pontuacao)], iguais, estouro, matiz: [...new Set(matiz)].slice(0, 30), ambar, fundos, mov, raios: [...new Set(raios)].slice(0, 30), grade};
}

