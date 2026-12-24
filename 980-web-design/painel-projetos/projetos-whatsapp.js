// Continuum-Analytics · Projetos — a tela WhatsApp. Baixada pelo núcleo (projetos-nucleo.js) só quando a tela é
// aberta; usa os nomes de topo do núcleo (sb, cfg, aba, esc, chip, cabCard). Script comum, sem módulo.
//
// Por que existe: quando o aparelho cai da sessão do servidor, o {{OPERADOR}} precisa do QR à mão para reativar na hora,
// sem depender de terminal.
//
// Mostra, para o número pessoal e o de automação: aberto ou fechado e desde quando, a última queda com o motivo, o histórico
// curto, e, quando fechado, o QR (renovado a cada 20 s) ou o código de pareamento. A API mora no agente público do servidor
// (infra/agente-publico/whatsapp_painel.py, https://agente.{{DOMINIO}}/wa/…) e confere a sessão do Supabase com a
// mesma função do resto do sistema (financas_pode_ler). 🔴 O QR dá acesso ao WhatsApp: vive só na memória desta página,
// nunca vai ao localStorage, ao banco ou a log, e some ao sair da tela, ao passar de 10 min ou ao conectar.
  const WP_API = window.WA_API_STUB_URL || 'https://agente.{{DOMINIO}}/wa';
  const WP_NOMES = { pessoal: ['Número pessoal', 'só leitura e os envios que você aprova'], continuum: ['Número de automação', 'o que o robô usa para falar com cliente e grupo'] };
  const WP_RENOVA = 20, WP_LIMITE_QR = 600;   // segundos: o QR troca a cada 20 s; a sessão de QR se encerra sozinha em 10 min
  const wp = { est: null, erro: '', erroStatus: 0, carregando: false, ticker: 0, qr: {}, ultimo: 0, indo: false };
  // wp.qr[inst] = { modo: 'qr'|'codigo', img, codigo, numero, desde(ms), renovou(ms), msg, pedindo, conectou }

  async function wpChamar(metodo, caminho, corpo) {
    const { data: { session } } = await sb.auth.getSession();
    if (!session) { const e = new Error('sem sessão'); e.status = 401; throw e; }
    const r = await fetch(WP_API + caminho, { method: metodo, cache: 'no-store', credentials: 'omit', referrerPolicy: 'no-referrer',
      headers: { Authorization: 'Bearer ' + session.access_token, ...(corpo ? { 'Content-Type': 'application/json' } : {}) }, body: corpo ? JSON.stringify(corpo) : undefined });
    const j = await r.json().catch(() => ({}));
    if (!r.ok) { const e = new Error(j.erro || 'respondeu ' + r.status); e.status = r.status; throw e; }
    return j;
  }
  const wpMotivoErro = (e) => e.status === 401 ? 'sua sessão não vale mais: saia e entre de novo' : e.status === 429 ? 'muitas chamadas seguidas; espere um minuto' : e.status === 503 ? 'não consegui conferir quem é você agora' : e.status === 502 ? 'a Evolution do servidor não respondeu' : (e instanceof TypeError ? 'sem conexão com o servidor' : e.message);

  // hora de Brasília a partir do ISO que a API manda (já com -03:00): dd/mm HH:MM
  const wpHora = (iso) => (iso ? `${iso.slice(8, 10)}/${iso.slice(5, 7)} ${iso.slice(11, 16)}` : '—');
  function wpDur(seg) {
    seg = Math.max(0, Math.round(seg));
    if (seg < 90) return seg + ' s';
    const m = Math.round(seg / 60);
    if (m < 90) return m + ' min';
    const h = Math.floor(m / 60), r = m % 60;
    if (h < 48) return h + ' h' + (r ? ' ' + r + ' min' : '');
    return Math.round(h / 24) + ' dias';
  }
  const wpHa = (iso) => (iso ? wpDur((Date.now() - Date.parse(iso)) / 1000) : '');

  function wpCartao(i) {
    const [rot, sub] = WP_NOMES[i.nome] || [i.nome, ''];
    const q = wp.qr[i.nome];
    let tom, txt;
    if (i.aberto) { tom = 'ok'; txt = 'Conectado'; } else if (i.estado === 'connecting') { tom = 'warn'; txt = 'Conectando'; } else if (i.estado === 'ausente') { tom = 'bad'; txt = 'Não existe na Evolution'; } else { tom = 'bad'; txt = 'Desconectado'; }
    const quando = i.desde ? `<span data-wp-ha="${esc(i.desde)}">${i.aberto ? 'conectado' : 'fora'} desde ${wpHora(i.desde)} · há ${wpHa(i.desde)}</span>` : '';
    const queda = i.queda && i.queda.em ? `<p class="wp-queda">Última queda: <b>${wpHora(i.queda.em)}</b> · ${esc(i.queda.motivo)}${i.queda.codigo ? ` <small>(código ${esc(i.queda.codigo)})</small>` : ''}</p>` : '';
    const perfil = [i.perfil, i.numero_fim ? 'final ' + i.numero_fim : ''].filter(Boolean).map(esc).join(' · ');
    let corpo = '';
    if (q && q.conectou) {
      corpo = `<div class="wp-ok" role="status"><b class="sis-estado saudavel">Conectado</b><span>O WhatsApp reconheceu o aparelho. Pode fechar a tela.</span><button type="button" class="sis-btn fantasma" data-wp-fechar="${esc(i.nome)}">Ok</button></div>`;
    } else if (i.aberto) {
      corpo = '<p class="wp-nota">Conectado. O QR aparece aqui assim que a conexão cair.</p>';
    } else if (i.estado === 'ausente') {
      corpo = '<p class="wp-nota">A instância não está na Evolution: não há QR a gerar daqui.</p>';
    } else if (q && q.modo) {
      const cod = q.modo === 'codigo';
      const area = cod
        ? (q.codigo ? `<p class="wp-cod" aria-live="polite">${esc(q.codigo.slice(0, 4))}<i>-</i>${esc(q.codigo.slice(4))}</p><p class="wp-nota">WhatsApp → Aparelhos conectados → Conectar aparelho → <b>Conectar com número de telefone</b>, e digite o código acima. Ele vale poucos minutos.</p>`
          : `<p class="wp-nota">${q.pedindo ? 'gerando o código…' : 'Digite o número e gere o código.'}</p>`)
        : `<div class="wp-qrbox"><img class="wp-qr" data-wp-img="${esc(i.nome)}" alt="QR de conexão do WhatsApp"${q.img ? ` src="${q.img}"` : ''} width="280" height="280"${q.img ? '' : ' hidden'}>${q.img ? '' : `<p class="wp-nota" data-wp-gerando>${q.msg ? '' : 'gerando o QR…'}</p>`}</div>
           <p class="wp-nota">No celular: WhatsApp → Aparelhos conectados → <b>Conectar aparelho</b> e aponte para o código. <span class="wp-cont" data-wp-cont="${esc(i.nome)}"></span></p>`;
      const campo = cod ? `<div class="wp-num"><input type="tel" inputmode="numeric" autocomplete="off" placeholder="DDI + DDD + número" value="${esc(q.numero || '')}" data-wp-numero="${esc(i.nome)}" aria-label="Número do aparelho com DDI e DDD"><button type="button" class="sis-btn primario" data-wp-codigo="${esc(i.nome)}"${q.pedindo ? ' disabled' : ''}>${q.codigo ? 'Novo código' : 'Gerar código'}</button></div>` : '';
      corpo = `${campo}${area}${q.msg ? `<p class="wp-msg erro" role="status">${esc(q.msg)}</p>` : ''}<div class="wp-acoes">${cod ? `<button type="button" class="sis-btn secundario" data-wp-gerar="${esc(i.nome)}">Usar QR</button>` : `<button type="button" class="sis-btn secundario" data-wp-gerar="${esc(i.nome)}">Novo QR</button><button type="button" class="sis-btn fantasma" data-wp-modo-codigo="${esc(i.nome)}">Conectar por código</button>`}<button type="button" class="sis-btn fantasma" data-wp-parar="${esc(i.nome)}">Parar</button></div>`;
    } else {
      corpo = `<div class="wp-acoes"><button type="button" class="sis-btn primario" data-wp-gerar="${esc(i.nome)}">Gerar QR</button><button type="button" class="sis-btn secundario" data-wp-modo-codigo="${esc(i.nome)}">Conectar por código</button></div>`;
    }
    return `<section class="sis-card wp-card ${tom}" data-wp-card="${esc(i.nome)}">${cabCard(rot, chip(txt, tom))}<p class="sis-card-sub wp-sub">${esc(sub)}${perfil ? ' · ' + perfil : ''}</p>
      <p class="wp-quando">${quando}</p>${queda}${corpo}</section>`;
  }
  function wpHistorico() {
    const qs = (wp.est && wp.est.quedas) || [];
    const linhas = qs.map((q) => `<li><b>${wpHora(q.em)}</b> <span>${esc((WP_NOMES[q.instancia] || [q.instancia])[0])}</span> ${q.voltou_em ? `<i>voltou ${wpHora(q.voltou_em)} · ${wpDur(q.duracao_s)} fora</i>` : '<i class="fora">ainda fora</i>'}</li>`).join('');
    return `<section class="sis-card wp-hist">${cabCard('Quedas recentes', chip(`<span class="n">${qs.length}</span>`, qs.length ? 'warn' : ''))}${qs.length ? `<ul>${linhas}</ul>` : `<p class="vazio">${wp.est && wp.est.log ? 'nenhuma queda registrada no log do servidor.' : 'o log do servidor não está disponível: só vale o estado de agora.'}</p>`}
      <p class="sis-card-sub wp-sub">Fonte: o log do mensageiro no servidor (hora de Brasília). A volta rápida para "conectando" de tempos em tempos não conta como queda.</p></section>`;
  }
  function whatsappHTML() {
    if (!wp.iniciada) { wp.iniciada = true; setTimeout(() => { wpCarregar(); wpLigar(); }, 0); }
    const topo = `<section class="sis-card wp-topo"><div class="wp-barra"><h2>Conexões do WhatsApp<small>QR e código de pareamento para religar na hora${wp.carregando ? ' · lendo…' : ''}</small></h2><button type="button" class="sis-btn fantasma" data-wp-atualizar>Atualizar</button></div>
      <p class="wp-seg">O QR dá acesso ao seu WhatsApp: só aparece para você, nunca é gravado e some ao sair desta tela.</p></section>`;
    if (wp.erro && !wp.est) return `<div id="wp-corpo">${topo}<section class="sis-card"><p class="vazio">Não consegui ler as conexões: ${esc(wp.erro)}. <button type="button" class="pj-link" data-wp-atualizar>Tentar de novo</button></p></section></div>`;
    if (!wp.est) return `<div id="wp-corpo">${topo}<section class="sis-card"><p class="vazio">lendo as conexões…</p></section></div>`;
    return `<div id="wp-corpo">${topo}${wp.erro ? `<p class="wp-msg erro" role="alert">Não consegui atualizar agora: ${esc(wp.erro)}. Mostrando o último estado lido.</p>` : ''}<div class="wp-grade">${wp.est.instancias.map(wpCartao).join('')}</div>${wpHistorico()}</div>`;
  }

  // o redesenho de um cartão só acontece quando o que se lê muda (o campo digitado e o QR em tela não piscam)
  const wpAssinatura = (i) => JSON.stringify([i.estado, i.aberto, i.desde, i.queda, (wp.qr[i.nome] || {}).modo, !!(wp.qr[i.nome] || {}).img, (wp.qr[i.nome] || {}).codigo, (wp.qr[i.nome] || {}).msg, (wp.qr[i.nome] || {}).pedindo, (wp.qr[i.nome] || {}).conectou]);
  let wpAss = {};
  function wpPintar(forcar) {
    const corpo = document.getElementById('wp-corpo');
    if (!corpo || aba !== 'whatsapp') return;
    if (forcar || !wp.est || !corpo.querySelector('[data-wp-card]')) { wpAss = {}; if (wp.est) wp.est.instancias.forEach((i) => { wpAss[i.nome] = wpAssinatura(i); }); corpo.outerHTML = whatsappHTML(); return; }
    let mudou = false;
    wp.est.instancias.forEach((i) => {
      const a = wpAssinatura(i);
      const el = corpo.querySelector(`[data-wp-card="${CSS.escape(i.nome)}"]`);
      if (el && a !== wpAss[i.nome]) { wpAss[i.nome] = a; const t = document.createElement('template'); t.innerHTML = wpCartao(i); el.replaceWith(t.content.firstElementChild); mudou = true; }
    });
    const h = corpo.querySelector('.wp-hist'); if (h) { const t = document.createElement('template'); t.innerHTML = wpHistorico(); h.replaceWith(t.content.firstElementChild); }
    corpo.querySelectorAll('[data-wp-img]').forEach((im) => { const q = wp.qr[im.dataset.wpImg]; if (q && q.img && im.getAttribute('src') !== q.img) { im.src = q.img; im.hidden = false; } });
    return mudou;
  }
  function wpPararTudo() { wp.qr = {}; wpAss = {}; }

  async function wpCarregar() {
    if (wp.carregando) return;
    wp.carregando = true; wp.indo = true;
    const erroAntes = wp.erro;
    try {
      const est = await wpChamar('GET', '/estado');
      wp.est = est; wp.erro = ''; wp.ultimo = Date.now();
      // o que estava em QR e agora está aberto conectou: o QR sai da memória e a tela diz Conectado (estado com ponto, unslop D6)
      est.instancias.forEach((i) => { const q = wp.qr[i.nome]; if (i.aberto && q && (q.modo || q.pedindo)) wp.qr[i.nome] = { conectou: true }; });
    } catch (e) { wp.erro = wpMotivoErro(e); wp.erroStatus = e.status || 0; }
    wp.carregando = false; wp.indo = false;
    wpPintar(!wp.est || wp.erro !== erroAntes);
  }

  async function wpPedirQr(nome, numero) {
    const q = wp.qr[nome] || (wp.qr[nome] = { modo: numero ? 'codigo' : 'qr', desde: Date.now() });
    if (q.pedindo) return;
    q.pedindo = true; q.msg = '';
    wpPintar();
    try {
      const j = await wpChamar('POST', '/qr', numero ? { instancia: nome, numero } : { instancia: nome });
      if (!wp.qr[nome] || wp.qr[nome] !== q) return;   // parou no meio
      if (j.estado === 'open') { wp.qr[nome] = { conectou: true }; await wpCarregar(); return; }
      if (q.modo === 'codigo') q.codigo = j.codigo || q.codigo || ''; else q.img = j.qr || q.img || '';
      if (!j.qr && !j.codigo) q.msg = 'A Evolution ainda não gerou o código; tentando de novo em instantes.';
      q.renovou = Date.now();
    } catch (e) { q.msg = wpMotivoErro(e); }
    q.pedindo = false;
    wpPintar();
  }

  // o relógio da tela: a cada segundo, o "renova em N s" e a renovação; o estado se relê a cada 3 s com QR na tela e a cada 15 s sem
  let wpUltimoEstado = 0;
  function wpTick() {
    if (aba !== 'whatsapp' || !document.getElementById('wp-corpo')) { clearInterval(wp.ticker); wp.ticker = 0; wpPararTudo(); wp.iniciada = false; return; }
    if (document.hidden) return;
    const agora = Date.now(), ativo = Object.entries(wp.qr).filter(([, q]) => q && q.modo);
    ativo.forEach(([nome, q]) => {
      const idade = (agora - q.desde) / 1000;
      if (idade > WP_LIMITE_QR) { wp.qr[nome] = { msg: 'A sessão de QR se encerrou depois de 10 min. Gere de novo se ainda precisar.' }; wpAss = {}; wpPintar(true); return; }
      const el = document.querySelector(`[data-wp-cont="${CSS.escape(nome)}"]`);
      const resta = Math.max(0, WP_RENOVA - Math.floor((agora - (q.renovou || agora)) / 1000));
      if (el && q.modo === 'qr') el.textContent = q.img ? `Renova em ${resta} s.` : '';
      if (q.modo === 'qr' && !q.pedindo && q.renovou && agora - q.renovou >= WP_RENOVA * 1000) wpPedirQr(nome);
    });
    const espera = ativo.length ? 3000 : 15000;
    if (!wp.carregando && agora - wpUltimoEstado >= espera) { wpUltimoEstado = agora; wpCarregar(); }
    document.querySelectorAll('[data-wp-ha]').forEach((el) => { const i = ((wp.est && wp.est.instancias) || []).find((x) => x.desde === el.dataset.wpHa); if (i) el.textContent = `${i.aberto ? 'conectado' : 'fora'} desde ${wpHora(i.desde)} · há ${wpHa(i.desde)}`; });
  }
  function wpLigar() { if (!wp.ticker) wp.ticker = setInterval(wpTick, 1000); }
  document.addEventListener('visibilitychange', () => { if (!document.hidden && aba === 'whatsapp') { wpUltimoEstado = 0; wpLigar(); } });

  document.addEventListener('click', (ev) => {
    if (aba !== 'whatsapp') return;
    const g = (s) => ev.target.closest(s);
    let b;
    if (g('[data-wp-atualizar]')) { wp.erro = ''; wpCarregar(); return; }
    if ((b = g('[data-wp-gerar]'))) { const n = b.dataset.wpGerar; wp.qr[n] = { modo: 'qr', desde: Date.now() }; wpPintar(); wpPedirQr(n); return; }
    if ((b = g('[data-wp-modo-codigo]'))) { const n = b.dataset.wpModoCodigo; wp.qr[n] = { modo: 'codigo', desde: Date.now(), numero: '' }; wpPintar(); const i = document.querySelector(`[data-wp-numero="${CSS.escape(n)}"]`); if (i) i.focus(); return; }
    if ((b = g('[data-wp-codigo]'))) {
      const n = b.dataset.wpCodigo, q = wp.qr[n], num = ((document.querySelector(`[data-wp-numero="${CSS.escape(n)}"]`) || {}).value || '').replace(/\D/g, '');
      if (!q) return;
      q.numero = num;
      if (num.length < 10 || num.length > 15) { q.msg = 'Digite o número com DDI e DDD, só dígitos (ex.: 55, o DDD e o número).'; wpPintar(); return; }
      q.codigo = ''; wpPedirQr(n, num); return;
    }
    if ((b = g('[data-wp-parar]'))) { delete wp.qr[b.dataset.wpParar]; wpPintar(); return; }
    if ((b = g('[data-wp-fechar]'))) { delete wp.qr[b.dataset.wpFechar]; wpPintar(); return; }
  });
  document.addEventListener('input', (ev) => { const i = ev.target.closest && ev.target.closest('[data-wp-numero]'); if (i && wp.qr[i.dataset.wpNumero]) wp.qr[i.dataset.wpNumero].numero = i.value; });
  document.addEventListener('keydown', (ev) => { if (ev.key === 'Enter' && ev.target.closest && ev.target.closest('[data-wp-numero]')) { const b = document.querySelector(`[data-wp-codigo="${CSS.escape(ev.target.dataset.wpNumero)}"]`); if (b) b.click(); } });
