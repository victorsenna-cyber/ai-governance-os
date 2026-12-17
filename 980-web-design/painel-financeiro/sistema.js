// Continuum-Analytics — o que os dois painéis dividem em comportamento: tema, casca (barra lateral agrupada, topo, gaveta,
// menu da conta) e as peças de desenho pequenas (minigráfico, barras, mapa de calor). Direção E · Grafite, 11/11/2026:
// 60-planos/sistema-ui-2026-11-11/DECISAO-UI.md (D3, D7, §3). Carregado no <head>, antes do corpo, para a página nascer na cor certa.
//
// Tema: escuro por padrão, independente do sistema operacional (D3). A escolha fica neste aparelho em 'sistema.tema.v2'
// (a chave antiga, 'sistema.tema', foi zerada de propósito uma vez). Botão: qualquer elemento com data-alternar-tema.
// Ao trocar, dispara o evento 'sistema:tema' no document (o Caixa redesenha os gráficos).
//
// Barra lateral: só a <aside class="sis" data-sis-nav data-sis-pagina="caixa|projetos"> é montada aqui, a partir do MAPA
// (um mapa só para as duas páginas; muda só qual href é âncora local).
// Contador: sis.contador(id, n, 'bad'|'warn'); os cruzados (F6), iguais nas duas páginas: sis.contadoresProjetos(dados, mensagens)
// e sis.contadorCaixa(kpis). Aviso do pé: sis.aviso({estado, motivo, href}). Busca (3.21, F6): Ctrl+K, ⌘K, "/" ou a pílula do topo;
// cada página registra o que se acha nela com sis.buscaFonte(() => [{ grupo, titulo, sub, ic | inicial, ir: href | função }]).
(() => {
  const raiz = document.documentElement;
  const guardar = (k, v) => { try { localStorage.setItem(k, v); } catch (e) {} };
  const ler = (k) => { try { return localStorage.getItem(k); } catch (e) { return null; } };

  // ── tema ──────────────────────────────────────────────
  const CHAVE = 'sistema.tema.v2';
  function aplicar(tema, avisar) {
    raiz.dataset.theme = tema;
    const meta = document.querySelector('meta[name="theme-color"]');
    if (meta) meta.content = tema === 'light' ? '#E8E8E6' : '#0A0A0A';
    document.querySelectorAll('[data-alternar-tema]').forEach((b) => {
      const r = b.querySelector('span');
      if (r) r.textContent = tema === 'light' ? 'Tema escuro' : 'Tema claro';
      b.setAttribute('aria-label', tema === 'light' ? 'Mudar para o tema escuro' : 'Mudar para o tema claro');
      b.title = b.getAttribute('aria-label');
    });
    if (avisar) document.dispatchEvent(new CustomEvent('sistema:tema', { detail: { tema } }));
  }
  aplicar(ler(CHAVE) === 'light' ? 'light' : 'dark');
  document.addEventListener('click', (ev) => {
    if (!ev.target.closest('[data-alternar-tema]')) return;
    const novo = raiz.dataset.theme === 'light' ? 'dark' : 'light';
    guardar(CHAVE, novo);
    aplicar(novo, true);
  });

  // ── o mapa: grupos por intenção (D7); 11/11/2026: + Automação · Despachante (as tasks que rodam sozinhas no PC) · + Agir · Agenda (o Google Calendar) ──
  const I = {
    operacao: '<path d="M3 12h4l3-7 4 14 3-7h4"/>',
    hoje: '<rect x="3.5" y="5" width="17" height="15.5" rx="2.5"/><path d="M3.5 9.5h17M8 3v4M16 3v4M9 14.5l2 2 4-4"/>',
    decisoes: '<path d="M12 21v-6M12 15 6 9V4M12 15l6-6V4"/>',
    mensagens: '<path d="M4 5.5h16v10.5H9.5L5 20v-4H4z"/>',
    prazos: '<circle cx="12" cy="12" r="8.5"/><path d="M12 7.5V12l3 2"/>',
    projetos: '<rect x="3.5" y="3.5" width="7" height="7" rx="1.5"/><rect x="13.5" y="3.5" width="7" height="7" rx="1.5"/><rect x="3.5" y="13.5" width="7" height="7" rx="1.5"/><rect x="13.5" y="13.5" width="7" height="7" rx="1.5"/>',
    onboarding: '<path d="M5 21V4h11l-2 4 2 4H5"/>',
    entregaveis: '<path d="M3.5 7.5 12 3l8.5 4.5v9L12 21l-8.5-4.5zM3.5 7.5 12 12l8.5-4.5M12 12v9"/>',
    comercial: '<path d="M3 5h18l-7 8v6l-4 2v-8z"/>',
    leads: '<circle cx="9" cy="8" r="3.5"/><path d="M2.5 20c0-3.6 2.9-6 6.5-6s6.5 2.4 6.5 6M17 6.5v5M14.5 9h5"/>',
    despachante: '<path d="M4 6h10M4 12h7M4 18h10"/><path d="M16 9l4 3-4 3"/>',
    gasto: '<circle cx="12" cy="12" r="8.5"/><path d="M14.6 9.3c-.5-.8-1.5-1.3-2.6-1.3-1.5 0-2.6.8-2.6 2s1.1 1.6 2.6 2 2.6.8 2.6 2-1.1 2-2.6 2c-1.2 0-2.1-.5-2.6-1.3M12 6.5V8M12 16v1.5"/>',
    agenda: '<rect x="3.5" y="5" width="17" height="15.5" rx="2.5"/><path d="M3.5 9.5h17M8 3v4M16 3v4M8 13.5h2M14 13.5h2M8 17h2"/>',
    visao: '<path d="M3 7h15a3 3 0 0 1 3 3v7a3 3 0 0 1-3 3H6a3 3 0 0 1-3-3z"/><path d="M3 7V6a2 2 0 0 1 2-2h11"/><path d="M16 14h2"/>',
    dre: '<path d="M5 20V11M11 20V5M17 20v-7M3 20.5h18"/>',
    fluxo: '<path d="M3 17l5-5 4 3 8-8M15 7h5v5"/>',
    pagar: '<path d="M7 17 17 7M9 7h8v8"/>',
    receber: '<path d="M17 7 7 17M15 17H7V9"/>',
    lancamentos: '<path d="M9 6h11M9 12h11M9 18h11M4.5 6h.01M4.5 12h.01M4.5 18h.01"/>',
    recolher: '<rect x="3.5" y="4.5" width="17" height="15" rx="2.5"/><path d="M9.5 4.5v15"/>',
    tema: '<circle cx="12" cy="12" r="8"/><path d="M12 4a8 8 0 0 0 0 16z" fill="currentColor"/>',
    senha: '<circle cx="8" cy="15" r="4"/><path d="M11 12l9-9M17 6l3 3"/>',
    sair: '<path d="M14 4h4a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2h-4"/><path d="M10 16l-4-4 4-4M6 12h10"/>',
  };
  const svg = (k) => `<svg viewBox="0 0 24 24" aria-hidden="true">${I[k] || ''}</svg>`;
  const MAPA = [
    { grupo: 'Visão', itens: [['operacao', 'Operação', 'projetos']] },
    { grupo: 'Agir', itens: [['hoje', 'Hoje', 'projetos'], ['decisoes', 'Decisões', 'projetos'], ['mensagens', 'Mensagens', 'projetos'], ['prazos', 'Prazos', 'projetos'], ['agenda', 'Agenda', 'projetos']] },
    { grupo: 'Contas', itens: [['projetos', 'Projetos', 'projetos'], ['onboarding', 'Onboarding', 'projetos'], ['entregaveis', 'Entregáveis', 'projetos'], ['comercial', 'Comercial', 'projetos'], ['leads', 'Leads', 'projetos']] },
    { grupo: 'Automação', itens: [['despachante', 'Despachante', 'projetos'], ['gasto', 'Gasto de API', 'projetos']] },   // 13/11/2026: + Gasto de API
    { grupo: 'Caixa', itens: [['visao', 'Visão', 'caixa'], ['dre', 'DRE', 'caixa'], ['fluxo', 'Fluxo', 'caixa'], ['pagar', 'A pagar', 'caixa'], ['receber', 'A receber', 'caixa'], ['lancamentos', 'Lançamentos', 'caixa']] },
  ];
  const BASE = { projetos: '/projetos/', caixa: '/index.html' };
  const INICIO = { projetos: 'operacao', caixa: 'visao' };
  let pagina = null;
  const href = (id, pg) => (pg === pagina ? '#' + id : BASE[pg] + '#' + id);
  const daPagina = () => MAPA.flatMap((g) => g.itens.map((i) => ({ id: i[0], rotulo: i[1], pagina: i[2], grupo: g.grupo }))).filter((i) => i.pagina === pagina);
  function atual() {
    const h = location.hash.slice(1);
    const it = daPagina();
    return it.find((i) => i.id === h) || it.find((i) => i.id === INICIO[pagina]);
  }

  function montarNav(aside) {
    pagina = aside.dataset.sisPagina;
    const simbolo = aside.dataset.sisSimbolo || 'simbolo.png';
    const grupos = MAPA.map((g) => `<div class="grupo">${g.grupo}</div>` + g.itens.map(([id, rot, pg]) =>
      `<a href="${href(id, pg)}" data-sis-item="${id}" data-sis-pg="${pg}" title="${rot}">${svg(id)}<span>${rot}</span></a>`).join('')).join('');
    aside.innerHTML = `
      <div class="marca"><img src="${simbolo}" alt="" width="22" height="22"><span>Continuum</span>
        <button type="button" class="sis-recolher" data-sis-recolher aria-label="Recolher a barra lateral" title="Recolher a barra lateral">${svg('recolher')}</button></div>
      <nav class="sis-miolo sis-nav" aria-label="Telas">${grupos}</nav>
      <div class="sis-pe"><div data-sis-aviso></div>
        <div class="sis-gaveta-itens">
          <button type="button" data-alternar-tema>${svg('tema')}<span>Tema claro</span></button>
          <button type="button" data-sis-clica="#trocar-senha">${svg('senha')}<span>Trocar senha</span></button>
          <button type="button" data-sis-clica="#sair">${svg('sair')}<span>Sair</span></button>
        </div></div>`;
    const painel = aside.closest('#painel');
    if (painel && !painel.querySelector('.sis-fundo')) { const f = document.createElement('div'); f.className = 'sis-fundo'; f.dataset.sisFechar = ''; painel.append(f); }
    // recolhida: guardada no aparelho; sem escolha, nasce recolhida no tablet em pé (761 a 1023 px)
    const est = ler('sistema.lateral');
    const recolher = est ? est === 'recolhida' : (innerWidth > 760 && innerWidth < 1024);
    if (painel) painel.classList.toggle('recolhida', recolher);
    rotuloRecolher();
    aplicar(raiz.dataset.theme);
    marcarAtual();
    // a pílula da busca (3.20, centro do topo): só existe porque a paleta existe (F6)
    const top = document.querySelector('.sis-top');
    const trilha = top && top.querySelector('.sis-trilha');
    if (trilha && !top.querySelector('[data-sis-busca]')) {
      const b = document.createElement('button');
      b.type = 'button'; b.className = 'sis-busca-pill'; b.dataset.sisBusca = '';
      b.setAttribute('aria-haspopup', 'dialog'); b.setAttribute('aria-label', `Buscar (${MAC ? '⌘' : 'Ctrl'}+K)`); b.title = b.getAttribute('aria-label');
      b.innerHTML = `${LUPA}<span>Buscar conta, lançamento, decisão…</span><span class="sis-kbd" aria-hidden="true"><kbd>${MAC ? '⌘' : 'Ctrl'}</kbd><kbd>K</kbd></span>`;
      trilha.after(b);
    }
  }
  function rotuloRecolher() {
    const p = document.getElementById('painel'), b = document.querySelector('[data-sis-recolher]');
    if (!p || !b) return;
    const r = p.classList.contains('recolhida');
    b.setAttribute('aria-label', r ? 'Abrir a barra lateral' : 'Recolher a barra lateral');
    b.title = b.getAttribute('aria-label');
    b.setAttribute('aria-expanded', String(!r));
  }

  function marcarAtual() {
    if (!pagina) return;
    const a = atual();
    document.querySelectorAll('[data-sis-item]').forEach((el) => {
      if (a && el.dataset.sisPg === pagina && el.dataset.sisItem === a.id) el.setAttribute('aria-current', 'page'); else el.removeAttribute('aria-current');
    });
    if (!a) return;
    document.querySelectorAll('[data-sis-grupo]').forEach((el) => { el.textContent = a.grupo; });
    document.querySelectorAll('[data-sis-tela]').forEach((el) => { el.textContent = a.rotulo; });
    const fita = document.querySelector('[data-sis-fita]');
    if (fita) {
      const g = MAPA.find((x) => x.grupo === a.grupo);
      fita.innerHTML = g.itens.map(([id, rot, pg]) => `<a class="sis-pill" href="${href(id, pg)}"${pg === pagina && id === a.id ? ' aria-current="page"' : ''}>${rot}</a>`).join('');
      fita.setAttribute('aria-label', a.grupo);
      const cur = fita.querySelector('[aria-current]');
      if (cur) fita.scrollLeft = Math.max(0, fita.scrollLeft + cur.getBoundingClientRect().left - fita.getBoundingClientRect().left - 16);
    }
  }

  function contador(id, n, tom) {
    document.querySelectorAll(`[data-sis-item="${id}"]`).forEach((a) => {
      a.querySelector('.sis-chip')?.remove();
      a.removeAttribute('data-n'); a.removeAttribute('data-n-tom');
      if (!n) return;
      const c = document.createElement('b');
      c.className = 'sis-chip' + (tom ? ' ' + tom : '');
      c.innerHTML = `<span class="n">${n}</span>`;
      a.append(c);
      a.setAttribute('data-n', n);
      if (tom) a.setAttribute('data-n-tom', tom);
    });
  }

  // contadores cruzados (F6): as duas páginas chamam as mesmas funções sobre o mesmo dado, com o filtro padrão do Projetos
  // (contas ativas, todas as contas), então o número é o mesmo nas duas. Leitura que falhou chega como null e o contador
  // some: nunca um zero inventado.
  function contadoresProjetos(d, msgs) {
    if (d) {
      const ativas = (d.contas || []).filter((c) => c.ativa);
      contador('decisoes', (d.decisoes || []).length);
      contador('projetos', ativas.length);
      contador('onboarding', ativas.reduce((s, c) => s + ((c.onboarding && c.onboarding.alertas) || []).filter((a) => a.nivel === 'vermelho').length, 0), 'bad');
      contador('entregaveis', (d.entregaveis || []).filter((e) => e.grupo === 'prontos').length);
      // 11/11/2026: Despachante, vermelho com as tasks que falharam (fora as da rotina na nuvem)
      contador('despachante', ((d.despachante && d.despachante.tasks) || []).filter((t) => t.pasta === 'falhou' && !t.da_nuvem).length, 'bad');
      // 13/11/2026: Gasto de API, os tetos passados de 80 % (vermelho quando algum passou de 100 %)
      const av = (d.gasto_api && d.gasto_api.avisos) || [];
      contador('gasto', av.length, av.some((a) => a.limiar >= 100) ? 'bad' : 'warn');
    } else ['decisoes', 'projetos', 'onboarding', 'entregaveis', 'despachante', 'gasto'].forEach((id) => contador(id, 0));
    contador('mensagens', msgs ? msgs.filter((m) => m.estado === 'aguardando').length : 0, 'warn');
  }
  function contadorCaixa(kpis) {
    const k = kpis ? kpis.find((r) => r.escopo === 'todas') || null : null;
    contador('pagar', k ? k.contas_vencidas : 0, 'bad');
  }

  const PALAVRA = { critica: 'Crítica', atencao: 'Atenção', saudavel: 'Saudável' };
  function aviso(o) {
    const slot = document.querySelector('[data-sis-aviso]');
    if (!slot) return;
    if (!o) { slot.innerHTML = ''; return; }
    const tag = o.href ? 'a' : 'div';
    slot.innerHTML = `<${tag} class="sis-aviso mini ${o.estado}"${o.href ? ` href="${o.href}"` : ''} title="${esc(o.motivo || '')}">
      <span class="sis-estado"><span>${o.palavra || PALAVRA[o.estado] || ''}</span></span>
      ${o.motivo ? `<span class="sis-aviso-m">${esc(o.motivo)}</span>` : ''}</${tag}>`;
  }
  const esc = (s) => String(s == null ? '' : s).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));

  // ── gaveta, recolher, menu da conta, topo ───────────────
  const painel = () => document.getElementById('painel');
  function gaveta(abrir) {
    const p = painel(); if (!p) return;
    p.classList.toggle('gaveta', abrir);
    document.querySelectorAll('[data-sis-menu]').forEach((b) => b.setAttribute('aria-expanded', String(abrir)));
    if (abrir) setTimeout(() => (p.querySelector('.sis[data-sis-nav] [aria-current]') || p.querySelector('.sis[data-sis-nav] a'))?.focus(), 30);
  }
  function menuConta(abrir) {
    document.querySelectorAll('[data-sis-conta]').forEach((b) => {
      b.setAttribute('aria-expanded', String(abrir));
      const m = b.parentElement.querySelector('.sis-menu-conta');
      if (m) m.hidden = !abrir;
      if (abrir && m) setTimeout(() => m.querySelector('button')?.focus(), 0);
    });
  }
  document.addEventListener('click', (ev) => {
    const t = ev.target;
    if (t.closest('[data-sis-recolher]')) {
      const p = painel(); if (!p) return;
      p.classList.toggle('recolhida');
      guardar('sistema.lateral', p.classList.contains('recolhida') ? 'recolhida' : 'aberta');
      rotuloRecolher();
      setTimeout(() => window.dispatchEvent(new Event('resize')), 220);
      return;
    }
    if (t.closest('[data-sis-busca]')) { abrirBusca(); return; }
    if (t.closest('[data-sis-menu]')) { gaveta(!painel()?.classList.contains('gaveta')); return; }
    if (t.closest('[data-sis-fechar]')) { gaveta(false); return; }
    const cl = t.closest('[data-sis-clica]');
    if (cl) { gaveta(false); document.querySelector(cl.dataset.sisClica)?.click(); return; }
    if (t.closest('.sis[data-sis-nav] a')) gaveta(false);
    const conta = t.closest('[data-sis-conta]');
    if (conta) { menuConta(conta.getAttribute('aria-expanded') !== 'true'); return; }
    if (!t.closest('.sis-menu-conta')) menuConta(false);
    else if (t.closest('.sis-menu-conta button')) menuConta(false);
  });
  document.addEventListener('keydown', (ev) => {
    if (ev.key !== 'Escape') return;
    if (painel()?.classList.contains('gaveta')) { gaveta(false); document.querySelector('[data-sis-menu]')?.focus(); }
    const aberto = document.querySelector('[data-sis-conta][aria-expanded="true"]');
    if (aberto) { menuConta(false); aberto.focus(); }
  });
  window.addEventListener('hashchange', marcarAtual);
  window.addEventListener('scroll', () => { document.querySelectorAll('.sis-top').forEach((t) => t.classList.toggle('rolou', scrollY > 4)); }, { passive: true });
  document.addEventListener('DOMContentLoaded', () => {
    aplicar(raiz.dataset.theme);
    const aside = document.querySelector('aside.sis[data-sis-nav]');
    if (aside) montarNav(aside);
  });

  // ── 3.21 paleta de comandos (F6) ────────────────────────
  // Fontes: (a) os 15 destinos do MAPA, sempre; (b) o que a página registra com sis.buscaFonte(fn). Casa sem acento e sem caixa.
  // Até 8 resultados, em grupos; ↑ ↓ andam, Enter abre, Esc fecha; combobox com aria-activedescendant.
  const MAC = /Mac|iPhone|iPad/.test(navigator.platform || navigator.userAgent || '');
  const LUPA = '<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="11" cy="11" r="6.5"/><path d="M16 16l4.5 4.5"/></svg>';
  const fontes = [];
  const semAcento = (s) => String(s == null ? '' : s).normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase();
  const GRUPOS_BUSCA = ['Ir para', 'Contas', 'Decisões', 'Comercial', 'Lançamentos'];
  let dlg = null, res = [], ativo = 0, quemAbriu = null;
  function destinos() {
    return MAPA.flatMap((g) => g.itens.map(([id, rot, pg]) => ({ grupo: 'Ir para', titulo: rot, sub: g.grupo, ic: id, ir: href(id, pg), local: pg === pagina })));
  }
  function buscar(q) {
    const t = semAcento(q).trim();
    if (!t) return destinos().sort((a, b) => b.local - a.local).slice(0, 8);
    const todos = destinos().concat(...fontes.map((f) => { try { return f() || []; } catch (e) { return []; } }));
    const nota = (r) => {
      const ti = semAcento(r.titulo), i = ti.indexOf(t);
      if (i === 0) return 0;
      if (i > 0 && /[\s·/(-]/.test(ti[i - 1])) return 1;
      if (i > 0) return 2;
      return semAcento(r.sub).includes(t) ? 3 : 9;
    };
    const achados = todos.map((r) => ({ r, n: nota(r) })).filter((x) => x.n < 9)
      .sort((a, b) => a.n - b.n || GRUPOS_BUSCA.indexOf(a.r.grupo) - GRUPOS_BUSCA.indexOf(b.r.grupo));
    const porGrupo = {}, out = [];
    for (const { r } of achados) {
      if (out.length >= 8) break;
      if ((porGrupo[r.grupo] = (porGrupo[r.grupo] || 0) + 1) > 4) continue;
      out.push(r);
    }
    return out.sort((a, b) => GRUPOS_BUSCA.indexOf(a.grupo) - GRUPOS_BUSCA.indexOf(b.grupo));
  }
  function desenharBusca() {
    const ul = dlg.querySelector('ul'), inp = dlg.querySelector('input');
    res = buscar(inp.value);
    if (ativo >= res.length) ativo = 0;
    if (!res.length) { ul.innerHTML = '<li class="sis-busca-vazio" role="presentation">nada com esse nome</li>'; inp.removeAttribute('aria-activedescendant'); return; }
    let g = null;
    ul.innerHTML = res.map((r, i) => {
      const cab = r.grupo !== g ? `<li class="g" role="presentation">${esc(r.grupo)}</li>` : '';
      g = r.grupo;
      const icone = r.ic && I[r.ic] ? `<span class="sis-ic">${svg(r.ic)}</span>` : `<span class="sis-ic" aria-hidden="true">${esc((r.inicial || r.titulo || '·').trim().charAt(0).toUpperCase())}</span>`;
      return `${cab}<li role="option" id="sis-b-${i}" data-i="${i}" aria-selected="${i === ativo}">${icone}<span>${esc(r.titulo)}</span><small>${esc(r.sub || '')}</small></li>`;
    }).join('');
    inp.setAttribute('aria-activedescendant', 'sis-b-' + ativo);
    ul.querySelector(`#sis-b-${ativo}`)?.scrollIntoView({ block: 'nearest' });
  }
  function abrirBusca() {
    if (document.getElementById('painel')?.hidden) return;
    if (!dlg) {
      dlg = document.createElement('dialog');
      dlg.className = 'sis-busca'; dlg.setAttribute('aria-label', 'Buscar');
      dlg.innerHTML = `<div class="sis-busca-campo">${LUPA}<input type="text" role="combobox" aria-expanded="true" aria-controls="sis-busca-lista" aria-autocomplete="list"
          aria-label="Buscar conta, lançamento, decisão ou tela" placeholder="Buscar conta, lançamento, decisão…" autocomplete="off" spellcheck="false"></div>
        <ul class="sis-busca-lista" id="sis-busca-lista" role="listbox" aria-label="Resultados"></ul>
        <div class="sis-busca-pe" aria-hidden="true"><span><span class="sis-kbd"><kbd>↑</kbd><kbd>↓</kbd></span>andar</span><span><span class="sis-kbd"><kbd>Enter</kbd></span>abrir</span><span><span class="sis-kbd"><kbd>Esc</kbd></span>fechar</span></div>`;
      document.body.append(dlg);
      const inp = dlg.querySelector('input');
      inp.addEventListener('input', () => { ativo = 0; desenharBusca(); });
      inp.addEventListener('keydown', (ev) => {
        if (ev.key === 'ArrowDown' || ev.key === 'ArrowUp') { ev.preventDefault(); if (res.length) { ativo = (ativo + (ev.key === 'ArrowDown' ? 1 : -1) + res.length) % res.length; desenharBusca(); } }
        else if (ev.key === 'Enter') { ev.preventDefault(); escolherBusca(ativo); }
      });
      dlg.addEventListener('click', (ev) => {
        const o = ev.target.closest('[role="option"]');
        if (o) { escolherBusca(+o.dataset.i); return; }
        if (ev.target === dlg) dlg.close();   // clique no fundo
      });
      dlg.addEventListener('close', () => { if (quemAbriu && document.contains(quemAbriu)) quemAbriu.focus(); quemAbriu = null; });
    }
    if (dlg.open) return;
    quemAbriu = document.activeElement;
    ativo = 0;
    dlg.querySelector('input').value = '';
    desenharBusca();
    dlg.showModal();
    dlg.querySelector('input').focus();
  }
  function escolherBusca(i) {
    const r = res[i]; if (!r) return;
    quemAbriu = null;
    dlg.close();
    if (typeof r.ir === 'function') { r.ir(); return; }
    if (r.ir.startsWith('#')) { if (location.hash === r.ir) window.dispatchEvent(new HashChangeEvent('hashchange')); else location.hash = r.ir; }
    else location.href = r.ir;
  }
  const campoDeTexto = (el) => el && (el.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(el.tagName));
  document.addEventListener('keydown', (ev) => {
    if ((ev.ctrlKey || ev.metaKey) && !ev.altKey && (ev.key === 'k' || ev.key === 'K')) { ev.preventDefault(); abrirBusca(); return; }
    if (ev.key === '/' && !ev.ctrlKey && !ev.metaKey && !ev.altKey && !campoDeTexto(ev.target) && !(dlg && dlg.open)) {
      if (document.getElementById('painel')?.hidden) return;
      ev.preventDefault(); abrirBusca();
    }
  });
  const buscaFonte = (fn) => { fontes.push(fn); };

  // ── formatos ────────────────────────────────────────────
  const F0 = new Intl.NumberFormat('pt-BR', { style: 'currency', currency: 'BRL', maximumFractionDigits: 0 });
  const F2 = new Intl.NumberFormat('pt-BR', { style: 'currency', currency: 'BRL', minimumFractionDigits: 2, maximumFractionDigits: 2 });
  // unslop D1 (adendo A1): negativo com o sinal de menos tipográfico (U+2212) antes do R$, nunca o hífen do Intl
  const brl = (v, casas) => (v == null || !isFinite(v) ? '—' : (casas ? F2 : F0).format(v).replace(/^-/, '−'));
  const SEM = ['dom', 'seg', 'ter', 'qua', 'qui', 'sex', 'sáb'];
  const dt = (iso) => new Date(iso + 'T00:00:00Z');
  const iso = (d) => d.toISOString().slice(0, 10);
  const soma = (isoD, n) => { const d = dt(isoD); d.setUTCDate(d.getUTCDate() + n); return iso(d); };
  const dm = (s) => (s ? `${s.slice(8, 10)}/${s.slice(5, 7)}` : 'sem data');
  const diaCurto = (s) => `${SEM[dt(s).getUTCDay()]} ${dm(s)}`;

  // ── 3.5 minigráfico: SVG de 72×28 ───────────────────────
  function spark(valores, o = {}) {
    const v = (valores || []).map((x) => (x == null || !isFinite(x) ? 0 : +x));
    if (v.length < 3) return '';
    const W = 72, H = 28, p = 3;
    if (o.tipo === 'barras') {
      const b = v.slice(0, 6), n = b.length, max = Math.max(...b, 0) || 1, gap = n > 1 ? (W - n * 8) / (n - 1) : 0;
      return `<svg class="sis-spark" viewBox="0 0 ${W} ${H}" aria-hidden="true">` + b.map((x, i) => {
        const h = Math.max(2, (x / max) * (H - 2));
        return `<rect x="${(i * (8 + gap)).toFixed(1)}" y="${(H - h).toFixed(1)}" width="8" height="${h.toFixed(1)}" rx="2" style="fill:var(${i ? '--chart-muted' : '--fg'})"/>`;
      }).join('') + '</svg>';
    }
    const lo = Math.min(...v), hi = Math.max(...v), r = hi - lo || 1;
    const pts = v.map((x, i) => [p + (i * (W - 2 * p)) / (v.length - 1), H - p - ((x - lo) / r) * (H - 2 * p)]);
    const [ux, uy] = pts[pts.length - 1];
    return `<svg class="sis-spark" viewBox="0 0 ${W} ${H}" aria-hidden="true"><path d="M${pts.map((q) => q.map((n) => n.toFixed(1)).join(' ')).join('L')}" style="fill:none;stroke:var(--fg-2);stroke-width:1.5;stroke-linecap:round;stroke-linejoin:round"/>`
      + `<circle cx="${ux.toFixed(1)}" cy="${uy.toFixed(1)}" r="2.5" style="${o.incompleto ? 'fill:var(--panel);stroke:var(--fg);stroke-width:1.5' : 'fill:var(--fg)'}"/></svg>`;
  }

  // ── 3.14 barras com o ativo aceso ───────────────────────
  // itens: [{ rot, valor, txt, aria }] · par: [{ rot, e, s, ep, sp, aria }] · etapas: [{ rot, valor, href }]
  // o: { tipo: 'simples'|'par'|'etapas', ativo: índice, -1 ou lista de índices (etapas com alerta), trilho: px, onClick(i) }
  function barras(itens, o = {}) {
    const aceso = (i) => (Array.isArray(o.ativo) ? o.ativo.includes(i) : i === o.ativo);
    const el = document.createElement('div');
    el.className = 'sis-barras' + (o.tipo && o.tipo !== 'simples' ? ' ' + o.tipo : '');
    if (o.trilho) el.style.setProperty('--trilho', o.trilho + 'px');
    if (o.tipo === 'etapas') {
      el.innerHTML = itens.map((it, i) => `<a class="sis-barra" href="${it.href || '#'}" aria-pressed="${aceso(i)}"${it.aria ? ` aria-label="${esc(it.aria)}"` : ''}><span class="num">${it.valor}</span><span class="trilho"><i style="height:${0}%"></i></span><span class="rot">${esc(it.rot)}</span></a>`).join('');
      const max = Math.max(...itens.map((x) => x.valor), 0) || 1;
      el.querySelectorAll('.trilho i').forEach((i, k) => { const v = itens[k].valor; i.style.height = v ? `${(v / max) * 100}%` : ''; if (!v) i.className = 'zero'; });
      return el;
    }
    const par = o.tipo === 'par';
    const max = Math.max(...itens.map((it) => (par ? Math.max((it.e || 0) + (it.ep || 0), (it.s || 0) + (it.sp || 0)) : it.valor || 0)), 0) || 1;
    const pct = (v) => `${Math.max(0, (v / max) * 100).toFixed(2)}%`;
    itens.forEach((it, i) => {
      const b = document.createElement('button');
      b.type = 'button'; b.className = 'sis-barra';
      b.setAttribute('aria-pressed', String(aceso(i)));
      if (it.aria) b.setAttribute('aria-label', it.aria);
      const val = document.createElement('span'); val.className = 'val'; val.textContent = it.txt ?? '';
      const tr = document.createElement('span'); tr.className = 'trilho';
      if (par) {
        [['e', it.e, it.ep], ['s', it.s, it.sp]].forEach(([k, real, prev]) => {
          const c = document.createElement('span'); c.className = 'col ' + k;
          const r = document.createElement('i'); r.className = 'real'; r.style.height = pct(real || 0);
          c.append(r);
          if (prev) { const p = document.createElement('i'); p.className = 'prev'; p.style.height = pct(prev); p.style.bottom = pct(real || 0); c.append(p); }
          tr.append(c);
        });
      } else {
        const f = document.createElement('i');
        if (it.valor) f.style.height = pct(it.valor); else f.className = 'zero';
        tr.append(f);
      }
      const rot = document.createElement('span'); rot.className = 'rot'; rot.textContent = it.rot;
      b.append(val, tr, rot);
      if (o.onClick) b.addEventListener('click', () => o.onClick(i));
      el.append(b);
    });
    return el;
  }

  // ── 3.16 mapa de calor ──────────────────────────────────
  // valores: Map iso → { v, n } · o: { de, ate, hoje, modo: 'estatico'|'navegacao', contagem, rotulo(iso, reg) → texto,
  //   resumo (aria-label do modo estático), onClick(iso) }
  function calor(valores, o) {
    const w = document.createElement('div');
    const segunda = (s) => { const d = dt(s); return soma(s, -((d.getUTCDay() + 6) % 7)); };
    const ini = segunda(o.de), fimSem = soma(segunda(o.ate), 6);
    const dias = [];
    for (let d = ini; d <= fimSem; d = soma(d, 1)) dias.push(d);
    const comValor = dias.filter((d) => d >= o.de && d <= o.ate && valores.get(d) && (o.contagem ? valores.get(d).n : valores.get(d).v) > 0)
      .map((d) => (o.contagem ? valores.get(d).n : valores.get(d).v)).sort((a, b) => a - b);
    const q = (p) => comValor[Math.min(comValor.length - 1, Math.floor(p * comValor.length))];
    const [q1, q2, q3] = comValor.length ? [q(.25), q(.5), q(.75)] : [0, 0, 0];
    const nivel = (x) => (!x ? 0 : o.contagem ? Math.min(4, x) : x <= q1 ? 1 : x <= q2 ? 2 : x <= q3 ? 3 : 4);
    const grade = document.createElement('div'); grade.className = 'sis-calor';
    const nav = o.modo === 'navegacao';
    if (!nav) { grade.setAttribute('role', 'img'); if (o.resumo) grade.setAttribute('aria-label', o.resumo); }
    else { grade.setAttribute('role', 'grid'); grade.setAttribute('aria-label', o.resumo || 'Mapa de calor'); }
    const leitura = document.createElement('p'); leitura.className = 'sis-calor-leitura'; leitura.setAttribute('aria-live', 'polite');
    let foco = o.hoje >= o.de && o.hoje <= o.ate ? o.hoje : o.de;
    dias.forEach((d) => {
      const fora = d < o.de || d > o.ate;
      const reg = valores.get(d);
      const x = reg ? (o.contagem ? reg.n : reg.v) : 0;
      const c = document.createElement(nav && !fora ? 'button' : 'span');
      c.className = fora ? 'fut' : 'n' + nivel(x);
      if (!fora) {
        if (d === o.hoje) c.classList.add('hoje');
        const t = o.rotulo ? o.rotulo(d, reg) : `${diaCurto(d)}`;
        c.title = t; c.dataset.dia = d;
        if (nav) { c.type = 'button'; c.setAttribute('aria-label', t); c.tabIndex = d === foco ? 0 : -1; }
        else c.addEventListener('click', () => { grade.querySelectorAll('.sel').forEach((s) => s.classList.remove('sel')); c.classList.add('sel'); leitura.textContent = t; });
      }
      grade.append(c);
    });
    if (nav) {
      grade.addEventListener('click', (ev) => { const b = ev.target.closest('button[data-dia]'); if (b && o.onClick) o.onClick(b.dataset.dia); });
      grade.addEventListener('keydown', (ev) => {
        const b = ev.target.closest('button[data-dia]'); if (!b) return;
        const passo = { ArrowUp: -1, ArrowDown: 1, ArrowLeft: -7, ArrowRight: 7 }[ev.key];
        if (!passo) return;
        ev.preventDefault();
        const alvo = grade.querySelector(`button[data-dia="${soma(b.dataset.dia, passo)}"]`);
        if (alvo) { b.tabIndex = -1; alvo.tabIndex = 0; alvo.focus(); }
      });
    }
    const leg = document.createElement('div'); leg.className = 'sis-calor-leg'; leg.setAttribute('aria-hidden', 'true');
    leg.innerHTML = '<span>menos</span><i></i><i class="n1"></i><i class="n2"></i><i class="n3"></i><i class="n4"></i><span>mais</span>';
    w.append(grade, leg);
    if (!nav) w.append(leitura);
    return w;
  }

  window.sis = { aplicarTema: aplicar, marcarAtual, contador, contadoresProjetos, contadorCaixa, aviso, spark, barras, calor, brl, dm, diaCurto, soma, esc, MAPA,
    buscaFonte, abrirBusca, semAcento };

  // ════════════════════════════════════════════════════════════════════════════════════════════════════════════════
  // I33 · peças comuns (16/11/2026, PLANO-ITERACAO-SISTEMA.md I33): um conjunto só de peças para as duas páginas.
  // Só acrescenta ao sis; nada acima muda de nome nem de comportamento. O Caixa já usa todas; o Projetos troca as cópias
  // dele (esc, brl, dataBR, chip, kpi, st, a porta de entrada, o arrasto da Agenda) pelas daqui no lote em que for mexido.
  //   sis.icones({ k: '<path…>' }) · sis.ic(k, extra)          ícone da página, no mesmo invólucro .sis-ic
  //   sis.chip(txt, tom) · sis.cab(rot, dir) · sis.stat(v, rot, tom, sub) · sis.kpi(o) · sis.dataBR(iso, vazio = '')
  //   sis.seg(el, aoEscolher) · sis.segMarcar(el, (botão) → bool)   segmentado único: role=radiogroup + aria-checked
  //   sis.tabela(host, rows, cols, o)                            tabela que ordena (I31) e vira lista no celular
  //   sis.csv(nome, cabecalho, linhas) · sis.baixar(nome, texto, tipo) · sis.decimal(v)
  //   sis.arrastar({ item, alvo, aoSoltar, rolar })              o motor de arrasto (ponteiro; toque longo no celular)
  //   sis.erroEntrada(error, generico) · sis.entrada(sb, { aoEntrar, aoSair, chave })   a porta inteira (I43)
  // ════════════════════════════════════════════════════════════════════════════════════════════════════════════════
  const ICONES = { ...I };
  const icones = (mapa) => { Object.assign(ICONES, mapa || {}); return ICONES; };
  const ic = (k, extra = '') => `<span class="sis-ic"${extra}><svg viewBox="0 0 24 24" aria-hidden="true">${ICONES[k] || ''}</svg></span>`;
  // unslop D10 (DECISAO-UI D4): algarismo em chip e na linha de apoio do indicador sai em --font-num tabular, aqui na peça
  // comum. Cada sequência de algarismos vira <span class="n"> (sistema.css:94); tag e entidade HTML passam intactas; texto que já traz .n fica como veio.
  const numerar = (h) => (h == null || /class="n"/.test(h) ? h : String(h).replace(/(<[^>]*>|&[#\w]+;)|(\d(?:[\d.,:/]*\d)?)/g, (m, tag, num) => (tag || `<span class="n">${num}</span>`)));
  // o chip é inline-flex com gap: o texto numerado entra num span só, senão cada algarismo vira item de flex e ganha 5 px de cada lado
  const chip = (txt, tom = '') => { const t = numerar(txt); return `<span class="sis-chip ${tom}">${t !== txt ? `<span class="sis-chip-t">${t}</span>` : t}</span>`; };
  const cab = (rot, dir = '') => `<header class="sis-card-h"><h2>${rot}</h2>${dir}</header>`;
  const stat = (v, rot, tom, sub) => `<div><b>${v == null ? '—' : v}</b>${tom ? chip(rot, tom + ' ponto') : `<span>${rot}</span>`}${sub ? `<span class="ga-sub sis-stat-sub">${sub}</span>` : ''}</div>`;
  const dataBR = (iso, vazio = '') => (iso ? dm(String(iso)) : vazio);
  const kebab = (s) => String(s).replace(/[A-Z]/g, (c) => '-' + c.toLowerCase());
  // cartão de número (3.3): o número é sempre --fg; o estado mora no chip. o: { href, ic | icone (html), rot, valor, neg, chip, sub,
  //   spark, extra, estado, cls, k: false (sem a coluna .k), dados: { filtroPagar: '30' } → data-filtro-pagar="30" }
  function kpi(o) {
    const tag = o.href ? 'a' : 'article';
    const dados = Object.entries(o.dados || {}).map(([k, v]) => ` data-${kebab(k)}="${esc(v)}"`).join('');
    const cls = ['sis-card', 'sis-kpi', o.k === false ? '' : 'k', o.cls || '', o.estado || ''].filter(Boolean).join(' ');
    return `<${tag} class="${cls}"${o.href ? ` href="${o.href}"` : ''}${dados}>
      <div class="sis-kpi-t">${o.icone || (o.ic ? ic(o.ic) : '')}<span>${o.rot}</span></div>
      <b class="n${o.neg ? ' neg' : ''}">${o.valor}</b>
      <div class="sis-kpi-p">${o.chip || ''}${o.sub ? `<small>${numerar(o.sub)}</small>` : ''}</div>${o.spark || ''}${o.extra || ''}</${tag}>`;
  }

  // ── segmentado: um grupo de opções exclusivas; ← → ↑ ↓ Home End andam e escolhem (a seleção segue o foco) ──
  const segBotoes = (el) => [...el.querySelectorAll('button')].filter((b) => !b.disabled);
  function segMarcar(el, pred) {
    if (!el) return;
    el.setAttribute('role', 'radiogroup');
    const bs = segBotoes(el);
    let algum = false;
    bs.forEach((b) => { const sim = !!pred(b); algum = algum || sim; b.setAttribute('role', 'radio'); b.setAttribute('aria-checked', String(sim)); b.removeAttribute('aria-pressed'); b.tabIndex = sim ? 0 : -1; });
    if (!algum && bs[0]) bs[0].tabIndex = 0;
  }
  function seg(el, aoEscolher) {
    if (!el || el.dataset.sisSeg) return;
    el.dataset.sisSeg = '1';
    if (!el.querySelector('[aria-checked="true"]')) segMarcar(el, (b) => b.getAttribute('aria-pressed') === 'true' || b === segBotoes(el)[0]);
    else segMarcar(el, (b) => b.getAttribute('aria-checked') === 'true');
    const escolher = (b, focar) => { segMarcar(el, (x) => x === b); if (focar) b.focus(); if (aoEscolher) aoEscolher(b); };
    el.addEventListener('click', (ev) => { const b = ev.target.closest('button'); if (b && el.contains(b) && !b.disabled) escolher(b); });
    el.addEventListener('keydown', (ev) => {
      const bs = segBotoes(el), i = bs.indexOf(document.activeElement);
      if (i < 0) return;
      const j = { ArrowRight: i + 1, ArrowDown: i + 1, ArrowLeft: i - 1, ArrowUp: i - 1, Home: 0, End: bs.length - 1 }[ev.key];
      if (j == null) return;
      ev.preventDefault();
      escolher(bs[(j + bs.length) % bs.length], true);
    });
  }

  // ── tabela (3.11) que ordena (I31) e vira lista no celular ──
  // cols: [rótulo, (linha) → html, classe | (linha) → classe, valor(linha) → número | texto | null]; com valor, a coluna ordena.
  // o: { grupo: { de(linha), rotulo(chave, linhas) → [texto, subtotal] }, lista(linha) → { t, s, v, q, ic, cls, vcls, x }, vazio,
  //      (x: HTML de ação que vai numa faixa embaixo do item, na largura toda; 16/11/2026, I44)
  //      chave: nome da ordem (guardada enquanto a página vive), estreito: bool, aoOrdenar(ordem) }
  // Ordem manual: clique no cabeçalho (crescente → decrescente → a ordem da página); com ela, os grupos por mês somem.
  const ORDENS = {};
  const estreitoPadrao = () => matchMedia('(max-width: 760px)').matches;
  const comparar = (a, b) => {
    const va = a == null || a === '' ? null : a, vb = b == null || b === '' ? null : b;
    if (va === null || vb === null) return va === vb ? 0 : va === null ? 1 : -1;   // vazio sempre por último
    if (typeof va === 'number' && typeof vb === 'number') return va - vb;
    return semAcento(va).localeCompare(semAcento(vb), 'pt-BR', { numeric: true });
  };
  function ordenarLinhas(rows, cols, ordem) {
    if (!ordem || !cols[ordem.col] || !cols[ordem.col][3]) return rows;
    const val = cols[ordem.col][3], sinal = ordem.dir === 'desc' ? -1 : 1;
    return rows.map((r, i) => ({ r, i, v: val(r) })).sort((a, b) => {
      const vazio = (x) => x == null || x === '';
      if (vazio(a.v) || vazio(b.v)) return comparar(a.v, b.v) || a.i - b.i;   // vazio por último nas duas direções
      return sinal * comparar(a.v, b.v) || a.i - b.i;
    }).map((x) => x.r);
  }
  function tabela(host, rows, cols, o = {}) {
    const chave = o.chave || null;
    const ordem = chave ? ORDENS[chave] || null : null;
    if (!rows.length) { host.innerHTML = `<p class="vazio">${o.vazio || 'nada aqui'}</p>`; return; }
    const grupo = ordem ? null : o.grupo;
    const linhas = ordenarLinhas(rows, cols, ordem);
    const redesenhar = () => { tabela(host, rows, cols, o); if (o.aoOrdenar) o.aoOrdenar(chave ? ORDENS[chave] || null : null); };
    const ordenaveis = chave ? cols.map((c, i) => (c[3] ? i : -1)).filter((i) => i >= 0) : [];
    const est = o.estreito != null ? o.estreito : estreitoPadrao();
    if (est && o.lista) {
      let at; const out = [];
      linhas.forEach((r) => {
        if (grupo && grupo.de(r) !== at) { at = grupo.de(r); const [t, s] = grupo.rotulo(at, linhas.filter((x) => grupo.de(x) === at)); out.push(`<li class="grupo"><span>${t}</span><b>${s || ''}</b></li>`); }
        const it = o.lista(r);
        out.push(`<li class="sis-item ${it.cls || ''}${it.ic ? '' : ' sem-ic'}">${it.ic || ''}<div class="sis-item-t"><div>${it.t}</div><small>${it.s || ''}</small></div><div class="sis-item-v"><b class="${it.vcls || ''}">${it.v}</b><small>${it.q || ''}</small></div>${it.x ? `<div class="sis-item-x">${it.x}</div>` : ''}</li>`);
      });
      // no celular não há cabeçalho para clicar: a ordem vem num seletor em cima da lista
      const sel = ordenaveis.length ? `<label class="sis-tabela-ordem"><span>Ordenar</span><select class="sis-pill" aria-label="Ordenar a lista"><option value="">ordem da página</option>${ordenaveis.map((i) => {
        const rot = String(cols[i][0]).replace(/<[^>]+>/g, '');
        return ['asc', 'desc'].map((d) => `<option value="${i}|${d}"${ordem && ordem.col === i && ordem.dir === d ? ' selected' : ''}>${esc(rot)} ${d === 'asc' ? '↑' : '↓'}</option>`).join('');
      }).join('')}</select></label>` : '';
      host.innerHTML = `${sel}<ul class="sis-lista sis-lista-t">${out.join('')}</ul>`;
      const s = host.querySelector('.sis-tabela-ordem select');
      if (s) s.addEventListener('change', () => { if (!s.value) delete ORDENS[chave]; else { const [c, d] = s.value.split('|'); ORDENS[chave] = { col: +c, dir: d }; } redesenhar(); host.querySelector('.sis-tabela-ordem select')?.focus(); });
      return;
    }
    let at; const tr = [];
    linhas.forEach((r) => {
      if (grupo && grupo.de(r) !== at) { at = grupo.de(r); const [t, s] = grupo.rotulo(at, linhas.filter((x) => grupo.de(x) === at)); tr.push(`<tr class="grupo"><td colspan="${cols.length}">${t}${s ? `<span class="n">${s}</span>` : ''}</td></tr>`); }
      tr.push(`<tr${r.__marca ? ' class="marcada"' : ''}>${cols.map(([, f, c]) => `<td${c ? ` class="${typeof c === 'function' ? c(r) : c}"` : ''}>${f(r)}</td>`).join('')}</tr>`);
    });
    const th = cols.map(([t, , c, val], i) => {
      const num = c && /\bn\b/.test(typeof c === 'function' ? 'n' : c);
      if (!chave || !val) return `<th${num ? ' class="n"' : ''}>${t}</th>`;
      const sort = ordem && ordem.col === i ? (ordem.dir === 'asc' ? 'ascending' : 'descending') : 'none';
      const prox = sort === 'none' ? 'crescente' : sort === 'ascending' ? 'decrescente' : 'a ordem da página';
      return `<th class="sis-th-ord${num ? ' n' : ''}" aria-sort="${sort}"><button type="button" data-sis-ordenar="${i}" aria-label="${esc(String(t).replace(/<[^>]+>/g, ''))}: ordenar, ${prox}">${t}<i aria-hidden="true"></i></button></th>`;
    }).join('');
    host.innerHTML = `<div class="sis-table-w"><table class="sis-table${chave ? ' ordenavel' : ''}"><thead><tr>${th}</tr></thead><tbody>${tr.join('')}</tbody></table></div>`;
    host.querySelectorAll('[data-sis-ordenar]').forEach((b) => b.addEventListener('click', () => {
      const i = +b.dataset.sisOrdenar, a = ORDENS[chave];
      const ini = linhas.some((r) => typeof cols[i][3](r) === 'number') ? 'desc' : 'asc';   // número começa do maior; texto, de A a Z
      if (!a || a.col !== i) ORDENS[chave] = { col: i, dir: ini };
      else if (a.dir === ini) ORDENS[chave] = { col: i, dir: ini === 'asc' ? 'desc' : 'asc' };
      else delete ORDENS[chave];
      redesenhar();
      host.querySelector(`[data-sis-ordenar="${i}"]`)?.focus();
    }));
  }
  tabela.ordem = (chave) => ORDENS[chave] || null;
  tabela.ordenar = (chave, rows, cols) => ordenarLinhas(rows, cols, ORDENS[chave] || null);   // a mesma ordem, para exportar

  // ── CSV para o Excel em português: separador ";", vírgula decimal, BOM para o acento ──
  const decimal = (v, casas = 2) => (v == null || v === '' || !isFinite(v) ? '' : Number(v).toFixed(casas).replace('.', ','));
  const celulaCsv = (v) => { const s = v == null ? '' : String(v); return /[;"\r\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s; };
  function csv(nome, cabecalho, linhas) {
    const texto = '\uFEFF' + [cabecalho, ...linhas].map((l) => l.map(celulaCsv).join(';')).join('\r\n') + '\r\n';
    baixar(nome, texto, 'text/csv;charset=utf-8');
    return texto;
  }
  function baixar(nome, texto, tipo = 'text/plain;charset=utf-8') {
    const url = URL.createObjectURL(new Blob([texto], { type: tipo }));
    const a = document.createElement('a');
    a.href = url; a.download = nome; a.hidden = true;
    document.body.append(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 4000);
  }

  // ── arrastar: o motor que era da Agenda (PP, 11/11), para qualquer lista de cartões e alvos ──
  // o: { item: seletor do que se pega, alvo: seletor de onde se solta, aoSoltar(itemEl, alvoEl, origemEl), rolar: seletor que rola
  //      perto da borda, ignorar: seletor dentro do item que não começa arrasto (padrão 'a, button, input, select, textarea') }
  // Ponteiro: anda 6 px e pega. Toque: segurar 380 ms e pega (a página não rola enquanto o dedo leva o cartão).
  // Volta { soltouHa() → ms desde o último soltar, para o clique que vem junto não abrir o cartão; desligar() }.
  function arrastar(o) {
    let a = null, ultimo = 0;
    const ignorar = o.ignorar || 'a, button, input, select, textarea, label';
    const limpar = () => document.querySelectorAll(o.alvo).forEach((c) => c.classList.remove('alvo'));
    function comecar(x, y) {
      a.iniciou = true;
      const f = a.el.cloneNode(true);
      f.classList.add('sis-fantasma'); f.setAttribute('aria-hidden', 'true'); f.removeAttribute('id');
      f.style.width = Math.min(a.el.offsetWidth || 180, 260) + 'px';
      document.body.appendChild(f); a.f = f; a.el.classList.add('arrastando');
      if (a.tipo === 'touch' && navigator.vibrate) try { navigator.vibrate(12); } catch (e) {}
      mover(x, y);
    }
    function mover(x, y) {
      if (!a || !a.f) return;
      a.f.style.left = (x - 90) + 'px'; a.f.style.top = (y - 18) + 'px';
      const col = document.elementFromPoint(x, y)?.closest(o.alvo) || null;
      document.querySelectorAll(o.alvo).forEach((c) => { if (c !== col) c.classList.remove('alvo'); });
      if (col) col.classList.add('alvo');
      a.alvo = col;
      const k = o.rolar && document.querySelector(o.rolar);
      if (k) { const r = k.getBoundingClientRect(); if (x > r.right - 36) k.scrollLeft += 14; else if (x < r.left + 36) k.scrollLeft -= 14; }
    }
    function soltar() {
      const s = a; a = null;
      if (!s) return;
      clearTimeout(s.timer);
      if (!s.iniciou) return;
      ultimo = Date.now();
      s.f && s.f.remove(); s.el.classList.remove('arrastando');
      limpar();
      if (s.alvo && s.alvo !== s.origem && o.aoSoltar) o.aoSoltar(s.el, s.alvo, s.origem);
    }
    const down = (ev) => {
      const el = ev.target.closest && ev.target.closest(o.item);
      if (!el || ev.button !== 0 || ev.target.closest(ignorar)) return;
      a = { el, origem: el.closest(o.alvo), x0: ev.clientX, y0: ev.clientY, iniciou: false, tipo: ev.pointerType };
      if (ev.pointerType === 'touch') { const x = ev.clientX, y = ev.clientY; a.timer = setTimeout(() => { if (a && !a.iniciou) comecar(x, y); }, 380); }
    };
    const move = (ev) => {
      if (!a) return;
      if (!a.iniciou) {
        const d = Math.hypot(ev.clientX - a.x0, ev.clientY - a.y0);
        if (a.tipo === 'touch') { if (d > 10) { clearTimeout(a.timer); a = null; } return; }
        if (d < 6) return;
        comecar(ev.clientX, ev.clientY);
      }
      ev.preventDefault(); mover(ev.clientX, ev.clientY);
    };
    const cancel = () => { if (a && !a.iniciou) { clearTimeout(a.timer); a = null; } };
    const tmove = (ev) => { if (a && a.iniciou) { ev.preventDefault(); const t = ev.touches[0]; if (t) mover(t.clientX, t.clientY); } };
    const tend = (ev) => { if (a && a.iniciou) { const t = ev.changedTouches[0]; if (t) mover(t.clientX, t.clientY); soltar(); } };
    const nativo = (ev) => { if (ev.target.closest && ev.target.closest(o.item)) ev.preventDefault(); };
    const esc_ = (ev) => { if (ev.key === 'Escape' && a && a.iniciou) { a.alvo = null; soltar(); } };
    const ouvir = [['pointerdown', down], ['pointermove', move], ['pointerup', soltar], ['pointercancel', cancel], ['touchmove', tmove, { passive: false }],
      ['touchend', tend], ['dragstart', nativo], ['keydown', esc_]];
    ouvir.forEach(([t, f, op]) => document.addEventListener(t, f, op));
    return { soltouHa: () => Date.now() - ultimo, desligar: () => ouvir.forEach(([t, f, op]) => document.removeEventListener(t, f, op)) };
  }

  // ── a porta de entrada (I43): mensagens do Supabase em português, rótulo visível, mostrar a senha ──
  const ERROS_ENTRADA = [
    [/invalid login credentials/i, 'E-mail ou senha não conferem. Primeiro acesso? Peça o link abaixo.'],
    [/rate limit|too many requests|security purposes/i, 'Muitos pedidos seguidos. Espere alguns minutos e tente de novo.'],
    [/user not found|signups not allowed/i, 'Este e-mail não tem acesso ao sistema. Confira o endereço.'],
    [/email not confirmed/i, 'Este e-mail ainda não foi confirmado. Peça o link abaixo.'],
    [/should be different from the old/i, 'A senha nova precisa ser diferente da atual.'],
    [/password should be at least|weak password/i, 'A senha precisa de 8 caracteres ou mais.'],
    [/failed to fetch|network|load failed/i, 'Sem conexão com o servidor. Confira a internet e tente de novo.'],
    [/token has expired|otp.?expired|invalid.*(token|otp)|(token|otp).*invalid/i, 'Código errado ou vencido. Peça outro e use o do e-mail mais novo.'],
  ];
  // app instalado (16/11/2026): aberto pelo ícone da tela de início, em janela própria. No iPhone ele guarda a sessão separado do
  // Safari, então o link do e-mail (que abre no Safari) não entra aqui: dentro do app o e-mail serve pelo código, nunca pelo link.
  const instalado = () => { try { return matchMedia('(display-mode: standalone)').matches || navigator.standalone === true; } catch (e) { return false; } };
  function erroEntrada(error, generico = 'Não entrou. Tente de novo em instantes.') {
    const m = String((error && (error.message || error.msg || error.error_description)) || error || '');
    const achado = ERROS_ENTRADA.find(([re]) => re.test(m));
    const texto = achado ? achado[1] : generico;
    return { texto: instalado() ? texto.replace('Peça o link abaixo', 'Peça o código abaixo') : texto, original: m };
  }
  // põe um <label> visível acima de cada campo que só tem placeholder/aria-label, e o botão de mostrar a senha
  function enfeitarPorta(form) {
    if (!form || form.dataset.sisPorta) return;
    form.dataset.sisPorta = '1';
    form.querySelectorAll('input').forEach((inp) => {
      if (!inp.id || form.querySelector(`label[for="${inp.id}"]`) || inp.closest('label')) return;
      const l = document.createElement('label');
      l.htmlFor = inp.id; l.className = 'sis-porta-rot';
      l.textContent = inp.getAttribute('aria-label') || inp.placeholder || inp.name;
      inp.before(l);
    });
    form.querySelectorAll('input[type="password"]').forEach((inp) => {
      if (inp.parentElement.classList.contains('sis-senha')) return;
      const w = document.createElement('div'); w.className = 'sis-senha';
      inp.replaceWith(w); w.append(inp);
      const b = document.createElement('button');
      b.type = 'button'; b.className = 'sis-senha-ver'; b.setAttribute('aria-pressed', 'false'); b.setAttribute('aria-controls', inp.id);
      b.setAttribute('aria-label', 'Mostrar a senha'); b.title = 'Mostrar a senha';
      b.innerHTML = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M2.5 12S6 5.5 12 5.5 21.5 12 21.5 12 18 18.5 12 18.5 2.5 12 2.5 12z"/><circle cx="12" cy="12" r="3"/></svg>';
      b.addEventListener('click', () => {
        const ver = inp.type === 'password';
        inp.type = ver ? 'text' : 'password';
        b.setAttribute('aria-pressed', String(ver));
        b.setAttribute('aria-label', ver ? 'Esconder a senha' : 'Mostrar a senha'); b.title = b.getAttribute('aria-label');
        inp.focus();
      });
      w.append(b);
    });
  }
  // sis.entrada(sb, o): as três telas (porta, definir, painel) que as duas páginas têm, com os mesmos ids
  //   (#porta #f-entrar #email #senha #pedir-link #porta-msg · #definir #f-senha #senha-nova #senha-conf #definir-msg ·
  //   #painel #trocar-senha #sair). o: { aoEntrar(sessão), aoSair(), chave: onde o e-mail fica lembrado ('caixa.email', o mesmo nas duas) }
  // Liga tudo no DOMContentLoaded (ou na hora, se já passou) e pergunta a sessão. Volta { porta(msg), definir(msg), entrar(sessão) }.
  function entrada(sb, o = {}) {
    const $ = (s) => document.querySelector(s);
    const chave = o.chave || 'caixa.email';
    const tela = (qual) => ['porta', 'definir', 'painel'].forEach((id) => { const el = $('#' + id); if (el) el.hidden = id !== qual; });
    const msg = (id, texto, original) => { const p = $(id); if (!p) return; p.textContent = texto || ''; if (original) p.title = original; else p.removeAttribute('title'); };
    const lembrar = (email) => guardar(chave, email);
    const ocupado = (form, sim) => form.querySelectorAll('button, input').forEach((el) => { el.disabled = sim; });
    let sessao = null;
    function entrar(sess) { tela('painel'); if (o.aoEntrar) o.aoEntrar(sess || sessao); }
    function porta(m) {
      tela('porta'); msg('#porta-msg', m || '');
      const e = ler(chave);
      if (e && $('#email')) { $('#email').value = e; $('#senha')?.focus(); } else $('#email')?.focus();
    }
    function definir(m) {
      tela('definir'); msg('#definir-msg', m || '');
      if ($('#senha-nova')) { $('#senha-nova').value = ''; $('#senha-conf').value = ''; $('#senha-nova').type = 'password'; $('#senha-conf').type = 'password'; $('#senha-nova').focus(); }
    }
    // quem entrou pelo link e ainda não criou senha cria agora; quem já tem senha vai direto ao painel
    function comSessao(sess) {
      sessao = sess;
      const em = (sess.user && sess.user.email) || '';
      document.querySelectorAll('[data-sis-conta]').forEach((b) => { b.textContent = (em[0] || '·').toUpperCase(); b.title = em; b.setAttribute('aria-label', em ? `Conta de ${em}` : 'Conta'); });
      return sess.user && sess.user.user_metadata && sess.user.user_metadata.senha_definida ? entrar(sess) : definir();
    }
    function ligar() {
      const fe = $('#f-entrar'), fs = $('#f-senha');
      enfeitarPorta(fe); enfeitarPorta(fs);
      // app instalado: o botão do e-mail pede o código e o campo dele aparece depois do envio (signInWithOtp manda os dois no
      // mesmo e-mail; aqui só o código serve). verifyOtp devolve a sessão, que fica guardada neste app.
      let cod = null;
      if (instalado() && fe && $('#pedir-link')) {
        $('#pedir-link').textContent = 'Primeiro acesso ou esqueceu a senha? Receber código por e-mail';
        cod = document.createElement('div'); cod.className = 'sis-porta-cod'; cod.hidden = true;
        cod.innerHTML = '<label class="sis-porta-rot" for="codigo">Código do e-mail</label>'
          + '<input id="codigo" type="text" inputmode="numeric" autocomplete="one-time-code" pattern="[0-9]*" maxlength="8" placeholder="000000">'
          + '<button type="button" id="entrar-codigo">Entrar com o código</button>';
        $('#pedir-link').after(cod);
        const entrarCod = async () => {
          const email = $('#email').value.trim(), token = cod.querySelector('input').value.replace(/\D/g, '');
          if (!email) { msg('#porta-msg', 'Digite o e-mail.'); $('#email').focus(); return; }
          if (token.length < 6) { msg('#porta-msg', 'Digite os números do código que chegou no e-mail.'); cod.querySelector('input').focus(); return; }
          ocupado(fe, true); msg('#porta-msg', 'entrando…');
          let r;
          try { r = await sb.auth.verifyOtp({ email, token, type: 'email' }); } catch (e) { r = { error: e }; }
          ocupado(fe, false);
          if (r.error || !r.data || !r.data.session) { const t = erroEntrada(r.error || 'sem sessão', 'O código não entrou. Peça outro e tente de novo.'); msg('#porta-msg', t.texto, t.original); cod.querySelector('input').select(); return; }
          cod.querySelector('input').value = ''; cod.hidden = true;
          comSessao(r.data.session);
        };
        cod.querySelector('button').addEventListener('click', entrarCod);
        cod.querySelector('input').addEventListener('keydown', (ev) => { if (ev.key === 'Enter') { ev.preventDefault(); entrarCod(); } });
      }
      fe && fe.addEventListener('submit', async (ev) => {
        ev.preventDefault();
        const email = $('#email').value.trim(), password = $('#senha').value;
        if (!email) { msg('#porta-msg', 'Digite o e-mail.'); $('#email').focus(); return; }
        if (!password) { msg('#porta-msg', cod ? 'Digite a senha, ou peça o código abaixo.' : 'Digite a senha, ou peça o link abaixo.'); $('#senha').focus(); return; }
        lembrar(email); ocupado(fe, true); msg('#porta-msg', 'entrando…');
        let r;
        try { r = await sb.auth.signInWithPassword({ email, password }); } catch (e) { r = { error: e }; }
        ocupado(fe, false);
        if (r.error) { const t = erroEntrada(r.error); msg('#porta-msg', t.texto, t.original); $('#senha').select(); return; }
        if ($('#senha')) { $('#senha').value = ''; $('#senha').type = 'password'; }
        comSessao(r.data.session);
      });
      $('#pedir-link') && $('#pedir-link').addEventListener('click', async () => {
        const email = $('#email').value.trim();
        if (!email) { msg('#porta-msg', 'Digite o e-mail primeiro.'); $('#email').focus(); return; }
        lembrar(email); ocupado(fe, true); msg('#porta-msg', 'enviando…');
        let r;
        try { r = await sb.auth.signInWithOtp({ email, options: { shouldCreateUser: false, emailRedirectTo: location.origin + location.pathname } }); } catch (e) { r = { error: e }; }
        ocupado(fe, false);
        if (r.error) { const t = erroEntrada(r.error, cod ? 'O código não saiu. Tente de novo em instantes.' : 'O link não saiu. Tente de novo em instantes.'); msg('#porta-msg', t.texto, t.original); return; }
        if (cod) {
          cod.hidden = false; const c = cod.querySelector('input'); c.value = ''; c.focus();
          msg('#porta-msg', 'Código enviado. Digite aqui os números do e-mail; o link do e-mail abre fora do app.');
          return;
        }
        msg('#porta-msg', 'Link enviado. Abra o e-mail neste aparelho: ao entrar, você cria a senha.');
      });
      fs && fs.addEventListener('submit', async (ev) => {
        ev.preventDefault();
        const a = $('#senha-nova').value, b = $('#senha-conf').value;
        if (a.length < 8) { msg('#definir-msg', 'A senha precisa de 8 caracteres ou mais.'); return; }
        if (a !== b) { msg('#definir-msg', 'As duas senhas não são iguais.'); return; }
        ocupado(fs, true); msg('#definir-msg', 'salvando…');
        let r;
        try { r = await sb.auth.updateUser({ password: a, data: { senha_definida: true } }); } catch (e) { r = { error: e }; }
        ocupado(fs, false);
        if (r.error) { const t = erroEntrada(r.error, 'A senha não foi salva. Tente de novo em instantes.'); msg('#definir-msg', t.texto, t.original); return; }
        entrar(sessao);
      });
      $('#trocar-senha') && $('#trocar-senha').addEventListener('click', () => definir());
      $('#sair') && $('#sair').addEventListener('click', async () => {
        try { await sb.auth.signOut(); } catch (e) {}
        sessao = null;
        document.querySelectorAll('[data-sis-conta]').forEach((b) => { b.textContent = '·'; b.title = ''; b.setAttribute('aria-label', 'Conta'); });
        if (o.aoSair) o.aoSair();
        porta('Você saiu.');
      });
      sb.auth.onAuthStateChange((ev, sess) => { if (ev === 'SIGNED_IN' && sess && !$('#porta')?.hidden) comSessao(sess); });
      sb.auth.getSession().then(({ data }) => (data && data.session ? comSessao(data.session) : porta()), () => porta('Não consegui ler a sessão. Entre de novo.'));
    }
    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', ligar); else ligar();
    return { porta, definir, entrar };
  }

  Object.assign(window.sis, { icones, ic, chip, cab, stat, kpi, dataBR, seg, segMarcar, tabela, csv, baixar, decimal, arrastar, erroEntrada, entrada });
})();

// ════════════════════════════════════════════════════════════════════════════════════════════════════════════════
// I07 · aviso com desfazer (16/11/2026, PLANO-ITERACAO-SISTEMA.md I07): o aviso que aparece no rodapé depois de uma ação.
//   sis.toast(msg, { acao: 'Desfazer', aoClicar, ms })   um por vez, fixo embaixo no centro, role="status"; com aoClicar fica 8 s,
//                                                         sem ele 4 s; o mouse em cima segura. Com um <dialog> aberto, nasce dentro dele.
//   Tecla Z (fora de campo de texto, sem Ctrl/Alt/⌘) aciona o botão do aviso que está na tela.
//   sis.toastDesfazer() aciona o botão · sis.toastFechar() fecha.
// Só acrescenta ao sis; nada acima muda.
// ════════════════════════════════════════════════════════════════════════════════════════════════════════════════
(() => {
  if (!window.sis) return;
  let el = null, timer = 0, atual = null, resta = 0, desde = 0;
  const campo = (x) => x && (x.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(x.tagName));
  function fechar() {
    clearTimeout(timer); atual = null;
    if (el) { el.hidden = true; el.textContent = ''; }
  }
  function contar(ms) { clearTimeout(timer); resta = ms; desde = Date.now(); timer = setTimeout(fechar, ms); }
  function acionar() {
    const a = atual; fechar();
    if (!a) return false;
    try { a(); } catch (e) { console.error(e); }
    return true;
  }
  function toast(msg, o = {}) {
    if (!el) {
      el = document.createElement('div');
      el.className = 'sis-toast'; el.setAttribute('role', 'status'); el.setAttribute('aria-live', 'polite'); el.hidden = true;
      el.addEventListener('mouseenter', () => { if (!el.hidden) { clearTimeout(timer); resta = Math.max(1500, resta - (Date.now() - desde)); } });
      el.addEventListener('mouseleave', () => { if (!el.hidden) contar(resta); });
    }
    const host = document.querySelector('dialog[open]') || document.body;
    if (el.parentNode !== host) host.appendChild(el);
    atual = typeof o.aoClicar === 'function' ? o.aoClicar : null;
    el.textContent = '';
    const m = document.createElement('span');
    m.className = 'sis-toast-m'; m.textContent = String(msg == null ? '' : msg);
    el.append(m);
    if (atual) {
      const b = document.createElement('button');
      b.type = 'button'; b.className = 'sis-toast-b'; b.textContent = o.acao || 'Desfazer'; b.title = (o.acao || 'Desfazer') + ' (tecla Z)';
      b.addEventListener('click', acionar);
      el.append(b);
    }
    const x = document.createElement('button');
    x.type = 'button'; x.className = 'sis-toast-x'; x.setAttribute('aria-label', 'Fechar o aviso'); x.textContent = '×';
    x.addEventListener('click', fechar);
    el.append(x);
    el.hidden = false;
    el.classList.remove('entra'); void el.offsetWidth; el.classList.add('entra');
    contar(o.ms || (atual ? 8000 : 4000));
    return { fechar };
  }
  document.addEventListener('keydown', (ev) => {
    if ((ev.key !== 'z' && ev.key !== 'Z') || ev.ctrlKey || ev.metaKey || ev.altKey || campo(ev.target) || !atual || !el || el.hidden) return;
    ev.preventDefault(); acionar();
  });
  Object.assign(window.sis, { toast, toastDesfazer: acionar, toastFechar: fechar });
})();

// ════════════════════════════════════════════════════════════════════════════════════════════════════════════════
// I34 · atalhos de teclado e a folha "?" (16/11/2026, PLANO-ITERACAO-SISTEMA.md I34). Fora de campo de texto, sem janela aberta:
//   g e uma letra navega (c Com você · d Decisões · m Mensagens · p Prazos · a Agenda · j Projetos · e Entregáveis · o Operação ·
//   x Caixa); ? abre a folha com todas as teclas. A página registra as teclas dela: sis.atalho(tecla, rótulo, fn) (R, F…) e as
//   seções da folha: sis.atalhosSecao(título, [[teclas, o que faz], …]). As teclas próprias rodam no window, depois das da
//   página: a página que usa a tecla (a letra de uma opção em Decisões) chama preventDefault e ela não dispara aqui.
//   Convive com: Ctrl+K e / (busca), Z (o aviso com desfazer), as teclas da sequência e da Agenda (moram na página).
// Só acrescenta ao sis; nada acima muda.
// ════════════════════════════════════════════════════════════════════════════════════════════════════════════════
(() => {
  if (!window.sis) return;
  const campo = (x) => x && (x.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(x.tagName));
  const MAC = /Mac|iPhone|iPad/.test(navigator.platform || navigator.userAgent || '');
  const IR = [['c', 'comvoce', 'projetos', 'Com você'], ['d', 'decisoes', 'projetos', 'Decisões'], ['m', 'mensagens', 'projetos', 'Mensagens'],
    ['p', 'prazos', 'projetos', 'Prazos'], ['a', 'agenda', 'projetos', 'Agenda'], ['j', 'projetos', 'projetos', 'Projetos'],
    ['e', 'entregaveis', 'projetos', 'Entregáveis'], ['o', 'operacao', 'projetos', 'Operação'], ['x', 'visao', 'caixa', 'Caixa']];
  const BASE = { projetos: '/projetos/', caixa: '/index.html' };
  const proprias = {};      // tecla (minúscula) → { rotulo, fn }
  const secoes = [];        // [{ titulo, itens }]
  let gAte = 0, gT = 0, dica = null, dlg = null, quemAbriu = null;
  const esc = (s) => String(s == null ? '' : s).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const pagina = () => { const a = document.querySelector('aside.sis[data-sis-nav]'); return a ? a.dataset.sisPagina : null; };
  const painelFechado = () => { const p = document.getElementById('painel'); return !!(p && p.hidden); };
  const livre = (ev) => !ev.ctrlKey && !ev.metaKey && !ev.altKey && !campo(ev.target) && !document.querySelector('dialog[open]') && !painelFechado();

  function ir(id, pg) {
    if (pg === pagina()) {
      if (location.hash === '#' + id) window.dispatchEvent(new HashChangeEvent('hashchange')); else location.hash = id;
      return;
    }
    // o link da barra lateral leva à outra página (e, na bancada, passa pela troca de caminho do stub)
    const a = document.querySelector(`.sis[data-sis-nav] a[data-sis-item="${id}"][data-sis-pg="${pg}"]`);
    if (a) a.click(); else location.href = BASE[pg] + '#' + id;
  }
  function mostrarDica(on) {
    if (!on) { if (dica) dica.hidden = true; return; }
    if (!dica) {
      dica = document.createElement('div');
      dica.className = 'sis-g-dica'; dica.setAttribute('role', 'status'); dica.setAttribute('aria-live', 'polite');
      document.body.append(dica);
    }
    dica.innerHTML = `<span class="sis-kbd"><kbd>g</kbd></span> ir para: ${IR.map(([k, , , r]) => `<b>${k}</b> ${esc(r)}`).join(' · ')}`;
    dica.hidden = false;
  }
  const kbds = (txt) => String(txt).split(' ').map((t) => (t === '·' ? '<span class="ou">ou</span>' : `<kbd>${esc(t)}</kbd>`)).join('');
  function folha() {
    if (!dlg) {
      dlg = document.createElement('dialog');
      dlg.className = 'sis-modal sis-teclas'; dlg.setAttribute('aria-labelledby', 'sis-teclas-t');
      document.body.append(dlg);
      dlg.addEventListener('click', (ev) => {
        if (ev.target.closest('[data-sis-teclas-fechar]')) { dlg.close(); return; }
        if (ev.target === dlg) { const r = dlg.getBoundingClientRect(); if (ev.clientX < r.left || ev.clientX > r.right || ev.clientY < r.top || ev.clientY > r.bottom) dlg.close(); }
      });
      dlg.addEventListener('keydown', (ev) => { if (ev.key === '?') { ev.preventDefault(); ev.stopPropagation(); dlg.close(); } });
      dlg.addEventListener('close', () => { if (quemAbriu && document.contains(quemAbriu)) quemAbriu.focus(); quemAbriu = null; });
    }
    const linha = ([t, o]) => `<div><dt>${kbds(t)}</dt><dd>${esc(o)}</dd></div>`;
    const geral = [[`${MAC ? '⌘' : 'Ctrl'} K · /`, 'buscar conta, decisão, lançamento ou tela'], ['?', 'abre e fecha esta folha']]
      .concat(Object.entries(proprias).map(([k, v]) => [k.toUpperCase(), v.rotulo]))
      .concat([['Z', 'aciona o Desfazer do aviso que está na tela'], ['Esc', 'fecha a janela ou o menu aberto']]);
    const sec = (tit, itens) => `<section><h4>${esc(tit)}</h4><dl>${itens.map(linha).join('')}</dl></section>`;
    dlg.innerHTML = `<div class="sis-modal-corpo"><h3 id="sis-teclas-t">Atalhos de teclado</h3>
      <p class="sis-modal-sub">Valem fora de campo de texto. Dentro de um campo, as letras escrevem.</p>
      <div class="sis-teclas-g">${sec('Em qualquer tela', geral)}${sec('Ir para (g e a letra)', IR.map(([k, , , r]) => ['g ' + k, r]))}${secoes.map((s) => sec(s.titulo, s.itens)).join('')}</div>
      <div class="sis-modal-acoes"><button type="button" class="sis-btn primario" data-sis-teclas-fechar>Fechar</button></div></div>`;
    if (dlg.open) return;
    quemAbriu = document.activeElement;
    dlg.showModal();
    dlg.querySelector('[data-sis-teclas-fechar]').focus();
  }

  // g e a letra: na captura, para a segunda tecla não chegar à página (a letra de uma opção em Decisões, por exemplo)
  document.addEventListener('keydown', (ev) => {
    if (gAte && Date.now() < gAte) {
      gAte = 0; clearTimeout(gT); mostrarDica(false);
      if (ev.key.length !== 1 || ev.ctrlKey || ev.metaKey || ev.altKey) return;   // Esc, Tab, setas: cancela e segue
      ev.preventDefault(); ev.stopImmediatePropagation();
      const alvo = IR.find(([k]) => k === ev.key.toLowerCase());
      if (alvo) ir(alvo[1], alvo[2]);
      return;
    }
    if ((ev.key === 'g' || ev.key === 'G') && !ev.shiftKey && livre(ev)) {
      ev.preventDefault(); ev.stopImmediatePropagation();
      gAte = Date.now() + 1500; mostrarDica(true);
      clearTimeout(gT); gT = setTimeout(() => { gAte = 0; mostrarDica(false); }, 1500);
    }
  }, true);
  // ? e as teclas da página: no window, depois de a página ter tido a chance de usar a tecla
  window.addEventListener('keydown', (ev) => {
    if (ev.defaultPrevented) return;
    if (ev.key === '?' && !ev.ctrlKey && !ev.metaKey && !ev.altKey && !campo(ev.target) && !painelFechado()) {
      if (document.querySelector('dialog[open]') && !(dlg && dlg.open)) return;
      ev.preventDefault(); if (dlg && dlg.open) dlg.close(); else folha(); return;
    }
    if (ev.key.length !== 1 || ev.shiftKey || !livre(ev)) return;
    const p = proprias[ev.key.toLowerCase()];
    if (p) { ev.preventDefault(); p.fn(ev); }
  });

  function atalho(tecla, rotulo, fn) { proprias[String(tecla).toLowerCase()] = { rotulo, fn }; }
  function atalhosSecao(titulo, itens) { const i = secoes.findIndex((s) => s.titulo === titulo); if (i >= 0) secoes[i] = { titulo, itens }; else secoes.push({ titulo, itens }); }
  Object.assign(window.sis, { atalho, atalhosSecao, folhaAtalhos: folha });
})();

// ════════════════════════════════════════════════════════════════════════════════════════════════════════════════
// I37 · I38 · celular e acesso (16/11/2026, PLANO-ITERACAO-SISTEMA.md lote 9)
//   sis.etapas(raiz)   no celular, o kanban marcado com data-etapas="<chave>" vira um seletor de etapa (pílulas roláveis
//                      com a contagem) e a lista da etapa escolhida; no computador nada muda. A página chama depois de
//                      desenhar; a etapa escolhida fica enquanto a página vive (por chave). ← → Home End andam nas pílulas.
//   Texto de linha (.sis-item-t > div) quebra em até duas linhas; o toque na linha abre o texto inteiro (e fecha), e a linha
//   com o foco dentro mostra o texto inteiro (quem anda por Tab lê tudo).
//   sis.celular()      true na largura de celular (até 760 px).
//   sis.rotularDetalhes(raiz)  o details com h2 no summary ganha aria-label com o título e a contagem (I38.5).
// Só acrescenta ao sis.
// ════════════════════════════════════════════════════════════════════════════════════════════════════════════════
(() => {
  if (!window.sis) return;
  const esc = (s) => String(s == null ? '' : s).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const celular = () => matchMedia('(max-width: 760px)').matches;
  const escolhida = {};   // chave do kanban → id da etapa
  let seq = 0;
  function marcar(bar, i, focar) {
    const k = bar.nextElementSibling;
    if (!k) return;
    const cols = [...k.children].filter((c) => c.classList.contains('sis-col'));
    bar.querySelectorAll('[data-sis-etapa]').forEach((b, j) => { b.setAttribute('aria-selected', String(j === i)); b.tabIndex = j === i ? 0 : -1; });
    cols.forEach((c, j) => c.classList.toggle('atual', j === i));
    escolhida[k.dataset.etapas] = (cols[i] && cols[i].dataset.sisEtapaId) || String(i);
    const b = bar.querySelectorAll('[data-sis-etapa]')[i];
    if (b) { if (focar) b.focus(); b.scrollIntoView({ block: 'nearest', inline: 'nearest' }); }
  }
  function etapas(raiz = document) {
    raiz.querySelectorAll('.sis-kanban[data-etapas]').forEach((k) => {
      const cols = [...k.children].filter((c) => c.classList.contains('sis-col'));
      if (!cols.length) return;
      const info = cols.map((c, i) => {
        if (!c.id) c.id = 'sis-etapa-' + (++seq);
        const id = c.dataset.comEtapa || c.dataset.leadEtapa || c.dataset.etapa || String(i);
        c.dataset.sisEtapaId = id;
        const h = c.querySelector('.sis-col-h > span');
        return { id, nome: h ? h.textContent.trim() : `etapa ${i + 1}`, n: +((c.querySelector('.sis-col-h .n') || {}).textContent || 0), col: c.id };
      });
      let at = info.findIndex((x) => x.id === escolhida[k.dataset.etapas]);
      if (at < 0) at = Math.max(0, info.findIndex((x) => x.n > 0));
      let bar = k.previousElementSibling;
      if (!bar || !bar.classList.contains('sis-etapas')) {
        bar = document.createElement('div'); bar.className = 'sis-etapas'; bar.setAttribute('role', 'tablist');
        bar.setAttribute('aria-label', k.getAttribute('aria-label') || 'Etapas'); k.before(bar);
      }
      bar.innerHTML = info.map((x, i) => `<button type="button" role="tab" class="sis-pill" id="${x.col}-t" aria-controls="${x.col}" data-sis-etapa="${i}">${esc(x.nome)} <span class="n">${x.n}</span></button>`).join('');
      marcar(bar, at, false);
    });
  }
  document.addEventListener('click', (ev) => {
    const b = ev.target.closest('[data-sis-etapa]');
    if (b) { marcar(b.closest('.sis-etapas'), +b.dataset.sisEtapa, false); return; }
    // texto de linha cortado: o toque abre e fecha; link, botão e campo dentro da linha seguem o caminho deles
    const d = ev.target.closest('.sis-item-t > div:first-child');
    if (!d || ev.target.closest('a, button, input, select, textarea, label, summary, [role="button"]')) return;
    if (d.classList.contains('inteiro') || d.scrollHeight > d.clientHeight + 1) d.classList.toggle('inteiro');
  });
  document.addEventListener('keydown', (ev) => {
    const b = ev.target.closest && ev.target.closest('[data-sis-etapa]');
    if (!b || !['ArrowLeft', 'ArrowRight', 'Home', 'End'].includes(ev.key)) return;
    const bar = b.closest('.sis-etapas'), n = bar.querySelectorAll('[data-sis-etapa]').length, i = +b.dataset.sisEtapa;
    const j = ev.key === 'Home' ? 0 : ev.key === 'End' ? n - 1 : (i + (ev.key === 'ArrowRight' ? 1 : -1) + n) % n;
    ev.preventDefault(); marcar(bar, j, true);
  });
  // I38.5: o details cujo summary tem um h2 ganha aria-label com o título e a contagem do chip ("Por provedor, 2")
  function rotularDetalhes(raiz = document) {
    raiz.querySelectorAll('details').forEach((d) => {
      const h = d.querySelector(':scope > summary h2, :scope > summary h3');
      if (!h || d.hasAttribute('data-rotulo-proprio')) return;
      const n = d.querySelector(':scope > summary .sis-chip .n');
      d.setAttribute('aria-label', h.textContent.trim() + (n ? ', ' + n.textContent.trim() : ''));
    });
  }
  Object.assign(window.sis, { etapas, celular, rotularDetalhes });
})();
