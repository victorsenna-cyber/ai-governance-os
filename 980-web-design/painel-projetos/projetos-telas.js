// Continuum-Analytics · Projetos — as telas (I39, 16/11/2026): Operação, Projetos, Comercial, Onboarding, Entregáveis,
// Leads, Despachante, Gasto de API, Cybersecurity e o "resolver em sequência" da Com você. Baixado pelo núcleo (projetos-nucleo.js) quando
// uma dessas telas é pedida; usa os nomes de topo do núcleo. Script comum, sem módulo.
  // ── resolver em sequência: um item por vez; Enter faz a ação principal, S pula, Z desfaz, Esc fecha ──
  const sq = { itens: [], i: 0, desfazer: null };
  const PRINCIPAL = { mensagem: 'Enviar', resposta: 'Abrir conversa', entregaveis: 'Abrir a triagem', prazo: 'Feito', tarefa: 'Ver no Despachante', comercial: 'Abrir a ficha' };
  function sqModal() {
    let m = document.getElementById('cv-seq');
    if (m) return m;
    m = document.createElement('dialog');
    m.id = 'cv-seq'; m.className = 'sis-modal cv-seq'; m.setAttribute('aria-labelledby', 'cv-seq-t');
    document.body.appendChild(m);
    m.addEventListener('close', () => { const q = m._abriu; m._abriu = null; desenhar(); if (q && document.contains(q)) q.focus(); });
    m.addEventListener('click', (ev) => {
      if (ev.target === m) { const r = m.getBoundingClientRect(); if (ev.clientX < r.left || ev.clientX > r.right || ev.clientY < r.top || ev.clientY > r.bottom) m.close(); return; }
      const b = ev.target.closest('[data-sq]'); if (b && !b.disabled) { ev.preventDefault(); sqAcao(b.dataset.sq, b); }
    });
    m.addEventListener('keydown', (ev) => {
      if (ev.ctrlKey || ev.metaKey || ev.altKey) return;
      const k = ev.key.toLowerCase(), it = sq.itens[sq.i];
      if (ev.target.closest('textarea, input, select')) return;
      if (k === 's') { ev.preventDefault(); ev.stopPropagation(); sqIr(1); return; }
      if (k === 'z') { ev.preventDefault(); ev.stopPropagation(); sqDesfazer(); return; }
      if (it && it.tipo === 'decisao' && !escolhas[it.d.id] && (it.d.opcoes || []).some((o) => o.letra.toLowerCase() === k)) { ev.preventDefault(); sqAcao('letra:' + k.toUpperCase()); return; }
      if (ev.key === 'Enter' && !ev.target.closest('button, a')) { ev.preventDefault(); if (it && PRINCIPAL[it.tipo]) sqAcao('principal'); }
    });
    return m;
  }
  function abrirSequencia() {
    sq.itens = filaOperador().filter((i) => !i.feito); sq.i = 0; sq.desfazer = null;
    const m = sqModal(); m._abriu = document.activeElement;
    sqDesenhar(); if (!m.open) m.showModal();
    const p = m.querySelector('[data-sq="principal"], [data-sq^="letra:"], [data-sq="pular"]'); if (p) p.focus();
  }
  function sqDesenhar() {
    const m = sqModal(), it = sq.itens[sq.i], n = sq.itens.length;
    if (!it) {
      m.innerHTML = `<div class="sis-modal-corpo"><h3 id="cv-seq-t">Fila vista até o fim</h3><p class="sis-modal-sub">${n ? `${n} ${n === 1 ? 'item' : 'itens'} nesta passada.` : 'Nada esperando por você.'}</p>
        <div class="sis-modal-acoes">${sq.desfazer ? '<button type="button" class="sis-btn secundario" data-sq="desfazer">Desfazer o último</button>' : ''}<button type="button" class="sis-btn primario" data-sq="fechar">Fechar</button></div></div>`;
      m.querySelector('[data-sq="fechar"]').focus(); return;
    }
    let corpo = '', botoes = '';
    if (it.tipo === 'decisao') {
      const d = it.d, e = escolhas[d.id];
      corpo = (d.em_jogo || d.contexto ? `<p class="dec-jogo">${esc(d.em_jogo || d.contexto)}</p>` : '')
        + (e ? `<p class="acao-estado" role="status">✓ respondida: ${esc(e.escolha)}</p>` : `<ol class="dec-ops">${(d.opcoes || []).map((o) => `<li><button type="button" class="op${o.letra === d.recomendado ? ' rec' : ''}" data-sq="letra:${esc(o.letra)}"><span class="letra">${esc(o.letra)}</span><span><span class="rot">${esc(rotuloOp(o))}</span>${o.efeito ? `<span class="ef">${esc(o.efeito)}</span>` : ''}${o.letra === d.recomendado && d.porque ? `<span class="pq"><em>Recomendo porque</em>${esc(d.porque)}</span>` : ''}</span>${o.letra === d.recomendado ? chip('recomendada') : ''}</button></li>`).join('')}</ol>`);
    } else if (it.tipo === 'mensagem') {
      corpo = `<div class="pj-texto">${esc(it.m.texto)}</div><p class="sis-modal-nota">sai pelo número: ${esc(NUMERO[it.m.instancia] || it.m.instancia || '')}</p>`;
      botoes = '<button type="button" class="sis-btn secundario" data-sq="descartar">Descartar</button>';
    } else if (it.tipo === 'resposta') {
      corpo = it.s.trecho ? `<p class="cv-trecho">“${esc(it.s.trecho)}”</p>` : '';
      botoes = '<button type="button" class="sis-btn secundario" data-sq="respondi">Já respondi</button>';
    } else if (it.tipo === 'prazo') {
      corpo = it.completo && it.completo !== it.titulo ? `<p class="dec-jogo">${esc(it.completo)}</p>` : '';
      botoes = '<button type="button" class="sis-btn secundario" data-sq="d1">+1 dia</button><button type="button" class="sis-btn secundario" data-sq="d7">+7 dias</button>';
    } else if (it.sub) corpo = `<p class="dec-jogo">${esc(it.sub)}</p>`;
    const prin = PRINCIPAL[it.tipo] && !(it.tipo === 'resposta' && !waDe(it.s.chat)) ? PRINCIPAL[it.tipo] : it.tipo === 'resposta' ? 'Copiar o nome' : '';
    m.innerHTML = `<div class="sis-modal-corpo"><p class="cv-seq-n">${sq.i + 1} de ${n} · ${esc(ROT_TIPO[it.tipo])} · ${esc(it.conta)}</p>
      <h3 id="cv-seq-t">${esc(it.titulo)}</h3>${it.tipo === 'prazo' ? `<p class="sis-modal-sub">${esc(relativo(it.dias))}${it.prazo ? ' · ' + esc(dataBR(it.prazo)) : ''}</p>` : ''}
      ${corpo}
      <div class="cv-acoes">${prin ? `<button type="button" class="sis-btn primario" data-sq="principal">${esc(prin)}</button>` : ''}${botoes}<button type="button" class="sis-btn fantasma" data-sq="pular">Pular</button>${sq.desfazer ? '<button type="button" class="sis-btn fantasma" data-sq="desfazer">Desfazer o último</button>' : ''}<button type="button" class="sis-btn fantasma" data-sq="fechar">Fechar</button></div>
      <p class="sis-modal-msg" role="status" id="cv-seq-msg"></p>
      <p class="cv-seq-dica">${it.tipo === 'decisao' ? 'A, B, C escolhem' : 'Enter: ' + esc(prin || 'próximo')} · S pula · Z desfaz o último · Esc fecha</p></div>`;
  }
  function sqIr(n) { sq.i = Math.max(0, Math.min(sq.itens.length, sq.i + n)); sqDesenhar(); const m = sqModal(), p = m.querySelector('[data-sq="principal"], [data-sq^="letra:"], [data-sq="pular"], [data-sq="fechar"]'); if (p) p.focus(); }
  async function sqDesfazer() { const f = sq.desfazer; if (!f) return; sq.desfazer = null; sis.toastFechar && sis.toastFechar(); await f(); sqIr(-1); }
  async function sqAcao(qual, botao) {
    const it = sq.itens[sq.i], m = sqModal(), msg = () => m.querySelector('#cv-seq-msg');
    if (qual === 'fechar') { m.close(); return; }
    if (qual === 'pular') { sqIr(1); return; }
    if (qual === 'desfazer') { sqDesfazer(); return; }
    if (!it) return;
    m.querySelectorAll('[data-sq]').forEach((b) => { b.disabled = true; });
    const voltar = () => m.querySelectorAll('[data-sq]').forEach((b) => { b.disabled = false; });
    let ok = false;
    if (qual.startsWith('letra:')) {
      await escolher(it.d.id, qual.slice(6)); ok = !!escolhas[it.d.id];
      if (ok) sq.desfazer = () => desfazer(it.d.id);
    } else if (it.tipo === 'mensagem' && (qual === 'principal' || qual === 'descartar')) {
      if (qual === 'descartar' && !(botao && botao.dataset.armado)) {   // descartar pede o segundo clique
        voltar(); if (botao) { botao.dataset.armado = '1'; botao.classList.replace('secundario', 'perigo'); botao.textContent = 'Confirmar descarte'; } return;
      }
      ok = await escolherMensagem(it.m.id, qual === 'descartar' ? 'descartar' : 'enviar');
      if (ok) sq.desfazer = () => desfazerMensagem(it.m.id);
    } else if (it.tipo === 'resposta' && qual === 'principal') {
      const wa = waDe(it.s.chat);
      if (wa) window.open(wa, '_blank', 'noopener'); else if (botao) await copiar(it.s.quem, botao);
      voltar(); return;
    } else if (it.tipo === 'resposta' && qual === 'respondi') {
      marcarRespondido(it.chave); ok = true; sq.desfazer = () => { delete ocultos[it.chave]; gravarOcultos(); };
    } else if (it.tipo === 'prazo') {
      const v = qual === 'd1' ? sis.soma(hoje(), 1) : qual === 'd7' ? sis.soma(hoje(), 7) : null;
      const r = await registrarDireto(it.chave, v ? 'nova_data' : 'feito', v); ok = !!r;
      if (ok) sq.desfazer = () => desfazerAcao(r.id);
    } else if (qual === 'principal') {
      m.close();
      if (it.tipo === 'entregaveis') { conta = it.conta; soAtivas = false; location.hash = 'entregaveis'; }
      else if (it.tipo === 'tarefa') location.hash = 'despachante';
      else if (it.tipo === 'comercial') abrirFicha(it.i.nome);
      return;
    }
    if (!ok) { voltar(); const p = msg(); if (p) p.textContent = 'Não salvou. Tente de novo, ou pule.'; return; }
    sqIr(1);
  }

  // ── PROJETOS (§4.10 · 16/11/2026: chip "com você"/"com o cliente" e a ordem por com_quem, I03; ação de um toque, I07; texto em duas linhas, I08) ──
  const COM_QUEM = { voce: ['com você', 'warn'], cliente: ['com o cliente', ''] };
  // I13.1: os marcos em três grupos, pelo dono; o mais urgente em cima, três por grupo, o resto em "ver os outros N"
  const GRUPOS_MARCO = [['voce', 'Com você'], ['cliente', 'Com o cliente'], ['operacao', 'Com a operação']];
  const grupoMarco = (m) => (m.dq === 'fora' ? 'cliente' : ehOperador(m.dono) ? 'voce' : 'operacao');
  const PASTA_FALADA = { fila: 'na fila', executando: 'rodando', revisao: 'em revisão', decisao: 'esperando decisão', falhou: 'falhou', entregue: 'entregue' };
  const aReceberDe = (c) => (c.a_receber || []).reduce((s, r) => s + Number(r.valor || 0), 0);
  const ultimaConversa = (c) => (c.sem_toque_dias == null ? 'sem conversa registrada' : c.sem_toque_dias <= 0 ? 'última conversa hoje' : `última conversa há ${c.sem_toque_dias} dia${c.sem_toque_dias === 1 ? '' : 's'}`);
  function cartaoHTML(c) {
    const marcos = (c.marcos || []).map((m) => ({ ...m, dias: m.prazo ? diasAte(m.prazo) : null, dq: deQuem(m.de_quem, m.dono) }))
      .filter((m) => !dono || m.dq === dono).sort((a, b) => (a.dias ?? 999) - (b.dias ?? 999));
    marcos.forEach((m) => { m.g = grupoMarco(m); });
    const tasks = dono === 'fora' ? [] : (c.tasks || []).map((t) => ({ ...t, dias: t.prazo ? diasAte(t.prazo) : null }));
    const prox = c.marco_prazo ? diasAte(c.marco_prazo) : null;
    const pc = pastaDe(c), xc = alvoDe('conta', pc, '', null, c.conta), kc = esc(c.conta);
    // uma linha de marco ou de tarefa: o texto (duas linhas, o clique abre), a ação do I07, a data que se clica; redesenha sozinha
    const li = (x, curto, completo, q, cls, extra) => comLinha(x.k, (id) => `<li class="pj-lin${riscado(x) ? ' pendente' : ''}" data-linha="${id}" data-chave-acao="${esc(x.k)}"><span class="pj-lin-t">${texto2(curto, completo, 'pj|' + x.k, 'span')}${extra || ''}</span><span class="q ${cls || ''}">${q(x)}</span>${acaoUI(x, { curto: true })}${aberto === x.k ? `<div class="pj-form-in">${formHTML(x)}</div>` : ''}</li>`);
    // I38.6: a data vermelha ou âmbar leva o texto junto ("há 9d", "amanhã"), não só a cor
    const quando = (prazo, dias, sem, quem) => (x) => (prazo ? `<span title="${esc(relativo(dias) + (quem ? ' · ' + quem : ''))}">${dataUI(x, prazo)}${dias != null && dias <= 2 ? `<small class="pj-rel">${esc(dias < 0 ? `há ${-dias}d` : relativo(dias))}</small>` : ''}</span>` : sem);
    const xp = c.proximo_marco ? alvoDe(c.marco_prazo && (c.marcos || []).some((m) => m.prazo === c.marco_prazo && m.o_que === c.proximo_marco) ? 'marco' : 'proximo', pc, c.proximo_marco, c.marco_prazo, c.proximo_marco) : null;
    const tomMotivo = c.saude === 'vermelho' ? 'bad' : c.saude === 'amarelo' ? 'warn' : '';
    const saude = c.ativa ? c.saude : 'cinza';
    const cq = COM_QUEM[c.com_quem];
    const cab = comLinha(xc.k, (id) => `<header class="pj-cab" data-linha="${id}" data-chave-acao="${esc(xc.k)}">${ponto(saude, 'saúde ' + (c.ativa ? c.saude : 'fora das ativas'))}<h3>${kc}</h3>${cq ? chip(cq[0], cq[1] + ' pj-com') : ''}${faseUI(c, xc)}</header>`);
    const mostraProx = c.proximo_marco && (!dono || deQuem(c.proximo_marco_de_quem, c.marco_dono) === dono);
    const proxHTML = !c.proximo_marco ? '<div class="pj-marco"><b style="color:var(--fg-muted)">próximo passo não declarado</b></div>'
      : mostraProx ? comLinha(xp.k, (id) => `<div class="pj-marco${riscado(xp) ? ' pendente' : ''}" data-linha="${id}" data-chave-acao="${esc(xp.k)}">${texto2(c.proximo_marco, c.proximo_marco_completo, 'pm|' + xp.k)}<p class="pj-meta ${classeDias(prox)}">${c.marco_prazo ? dataUI(xp, c.marco_prazo) + ' · ' + relativo(prox) : 'sem data'}${c.marco_dono ? ' · ' + esc(/^sess[aã]o$/i.test(c.marco_dono) ? 'operação' : c.marco_dono) : ''} ${acaoUI(xp)}</p>${formHTML(xp)}</div>`) : '';
    // o próximo passo já está em cima: não se repete no grupo
    const ehProx = (m) => mostraProx && m.o_que === c.proximo_marco && (!c.marco_prazo || !m.prazo || m.prazo === c.marco_prazo);
    const linhaM = (m) => li(alvoDe('marco', pc, m.o_que, m.prazo, m.o_que), m.o_que_curto || m.o_que, m.o_que, quando(m.prazo, m.dias, 'sem data', m.g === 'cliente' ? m.dono : ''), classeDias(m.dias),
      m.duro ? ' ' + chip('não pode atrasar') : '');
    const grupos = GRUPOS_MARCO.map(([g, rot]) => {
      const ms = marcos.filter((m) => m.g === g && !ehProx(m));
      if (!ms.length) return '';
      const vis = ms.slice(0, 3), resto = ms.slice(3);
      return `<div class="pj-grupo" data-grupo="${g}"><h4>${rot}<span class="n">${ms.length}</span></h4><ul class="pj-ul">${vis.map(linhaM).join('')}</ul>${resto.length ? `<details class="pj-mais" data-k="projetos|${kc}|${g}"><summary>ver os outros ${resto.length}</summary><ul class="pj-ul">${resto.map(linhaM).join('')}</ul></details>` : ''}</div>`;
    }).join('');
    const tarefas = tasks.length ? `<details class="pj-mais" data-k="projetos|${kc}|tarefas"><summary>Tarefas da operação (${tasks.length})</summary><ul class="pj-ul">${tasks.map((t) => li(alvoDe('task', pc, t.id, t.prazo, t.titulo), t.titulo, t.titulo, quando(t.prazo, t.dias, esc(t.recorrencia || 'sem prazo')), classeDias(t.dias), ' ' + chip(esc(PASTA_FALADA[t.pasta] || t.pasta)))).join('')}</ul></details>` : '';
    const atual = c.atualizado || c.ultimo_registro;
    return `<article class="sis-card pj-cartao pj-conta" data-conta="${kc}">
      ${cab}
      ${c.projeto ? `<div class="pj-meta pj-proj">${texto2(c.projeto, null, 'pjp|' + kc)}</div>` : ''}
      ${c.onboarding && c.onboarding.etapa && c.onboarding.etapa !== 'embarque' ? `<p class="pj-meta"><a href="#onboarding" data-onb-ir="${kc}">início: ${esc(c.onboarding.etapa_nome || '')}${c.onboarding.saude && c.onboarding.saude.score != null ? ` · saúde <b class="n">${c.onboarding.saude.score}</b>` : ''}${c.onboarding.proximo ? ` · próximo: ${esc(c.onboarding.proximo.nome)}${c.onboarding.proximo.prazo ? ' (' + dataBR(c.onboarding.proximo.prazo) + ')' : ''}` : ''}</a></p>` : ''}
      ${proxHTML}
      ${c.motivos && c.motivos.length ? `<div class="pj-motivos ${tomMotivo}">${texto2(c.motivos.join(' · '), null, 'pjm|' + kc)}</div>` : ''}
      ${c.risco ? `<div class="pj-meta pj-risco">${texto2('risco: ' + c.risco, null, 'pjr|' + kc)}</div>` : ''}
      ${grupos}
      ${tarefas}
      ${(c.decisoes || []).length ? `<div class="pj-grupo"><h4>Decisões abertas<span class="n">${c.decisoes.length}</span></h4><ul class="pj-ul">${c.decisoes.map((d) => `<li class="pj-lin"><span class="pj-lin-t">${texto2(d.titulo, null, 'pjd|' + d.id, 'span')}</span><span class="q ${classeDias(d.prazo ? diasAte(d.prazo) : null)}" title="${esc(prazoFalado(d.prazo).txt)}">${d.prazo ? dataBR(d.prazo) : 'sem prazo'}</span><button type="button" class="sis-btn secundario acao-b" data-abrir-dec="${esc(d.id)}">Decidir</button></li>`).join('')}</ul></div>` : ''}
      ${prazosNovosPendentes(c.conta).map(({ a, o }) => `<p class="acao-estado" role="status">${a.erro ? `não salvou o prazo novo: ${esc(a.erro)}` : `prazo novo · ${esc(o.o_que || '')} · ${esc(dataBR(a.valor))} · salvando (até 2 min) <button type="button" data-desfazer-acao="${a.id}">desfazer</button>`}</p>`).join('')}
      ${novoPrazo === c.conta ? novoPrazoHTML(c.conta) : ''}
      <p class="pj-din1"><span>contrato <b>${brl(c.contrato)}</b></span><span>recebido <b>${brl(c.recebido != null ? c.recebido : c.recebido_financeiro)}</b>${c.recebido_financeiro && c.recebido != null && Math.round(c.recebido) !== Math.round(c.recebido_financeiro) ? ' (no Caixa ' + brl(c.recebido_financeiro) + ')' : ''}</span><span>a receber <b>${brl(aReceberDe(c))}</b></span></p>
      <div class="pj-toques"><span>${ultimaConversa(c)}</span>${atual ? `<span>atualizado ${dataBR(atual)}</span>` : ''}${novoPrazo !== c.conta && acoesOk && novoMarcoOk ? `<button type="button" class="pj-link pj-np-b" data-novo-prazo="${kc}">+ prazo</button>` : ''}
        <details data-k="projetos|${kc}|arquivos"><summary>arquivos (técnico)</summary><div class="arquivos"><code title="clique para copiar">${esc(c.arquivos.painel)}</code><code title="clique para copiar">${esc(c.arquivos.status)}</code><code title="clique para copiar">${esc(c.arquivos.decisoes)}</code></div></details></div>
    </article>`;
  }
  // I13.4: Cartões | Tabela; a escolha fica neste aparelho (projetos.ui.vista). Na tabela, o clique na linha abre o cartão em cima.
  const ORDEM_SAUDE = { vermelho: 0, amarelo: 1, verde: 2 };
  function tabelaProjetos(host, contas) {
    const conversa = (c) => (c.sem_toque_dias == null ? '—' : c.sem_toque_dias <= 0 ? 'hoje' : `há ${c.sem_toque_dias} dia${c.sem_toque_dias === 1 ? '' : 's'}`);
    const saudeDe = (c) => (c.ativa ? c.saude : 'cinza');
    const cols = [
      ['Saúde', (c) => ponto(saudeDe(c), 'saúde ' + (c.ativa ? c.saude || 'sem leitura' : 'fora das ativas')), 'pj-t-s', (c) => ORDEM_SAUDE[saudeDe(c)] ?? 3],
      ['Conta', (c) => `<button type="button" class="pj-link pj-t-conta" data-tab-conta="${esc(c.conta)}">${esc(c.conta)}</button>`, 'pj-t-c', (c) => c.conta],
      ['Fase', (c) => esc(FASES[c.fase] || c.fase || '—'), '', (c) => c.fase || ''],
      ['Com quem', (c) => (COM_QUEM[c.com_quem] ? chip(COM_QUEM[c.com_quem][0], COM_QUEM[c.com_quem][1]) : '—'), '', (c) => (c.com_quem === 'voce' ? 0 : c.com_quem === 'cliente' ? 1 : null)],
      ['Próximo passo', (c) => (c.proximo_marco ? `<span class="pj-2l">${esc(c.proximo_marco)}</span>` : '<span class="pj-meta">não declarado</span>'), 'pj-t-p', (c) => c.proximo_marco || ''],
      ['Prazo', (c) => (c.marco_prazo ? `<span class="${classeDias(diasAte(c.marco_prazo))}">${dataBR(c.marco_prazo)}</span><small>${relativo(diasAte(c.marco_prazo))}</small>` : '—'), 'pj-t-d', (c) => c.marco_prazo || null],
      ['A receber', (c) => (aReceberDe(c) ? brl(aReceberDe(c)) : '—'), 'n', (c) => aReceberDe(c) || null],
      ['Última conversa', conversa, 'n', (c) => (c.sem_toque_dias == null ? null : c.sem_toque_dias)],
    ];
    sis.tabela(host, contas, cols, {
      chave: 'projetos', vazio: 'Nenhuma conta neste filtro.', aoOrdenar: () => aplicarTexto(),
      lista: (c) => ({ ic: ponto(saudeDe(c), 'saúde ' + (c.saude || '')), t: `<button type="button" class="pj-link pj-t-conta" data-tab-conta="${esc(c.conta)}">${esc(c.conta)}</button>`,
        s: esc(c.proximo_marco || 'próximo passo não declarado'), v: c.marco_prazo ? dataBR(c.marco_prazo) : '—', q: [COM_QUEM[c.com_quem] ? COM_QUEM[c.com_quem][0] : '', conversa(c) === '—' ? '' : 'conversa ' + conversa(c)].filter(Boolean).join(' · '),
        vcls: classeDias(c.marco_prazo ? diasAte(c.marco_prazo) : null) }),
    });
  }
  function projetosHTML() {
    const ordem = { vermelho: 0, amarelo: 1, verde: 2 }, quem = { voce: 0, cliente: 1 };
    // com dono escolhido: Comigo = contas com o próximo passo conosco; Com o cliente = só esperando o cliente
    const contas = contasVisiveis().filter((c) => !dono || (dono === 'nos' ? c.com_quem === 'voce' : c.com_quem === 'cliente')).slice()
      .sort((a, b) => (a.ativa === b.ativa ? 0 : a.ativa ? -1 : 1) || (quem[a.com_quem] ?? 2) - (quem[b.com_quem] ?? 2) || (ordem[a.saude] ?? 3) - (ordem[b.saude] ?? 3) || ((a.marco_dias ?? 999) - (b.marco_dias ?? 999)));
    const alterna = `<div class="pj-h-l pj-vista"><h2 class="pj-h">Contas ${chip(`<span class="n">${contas.length}</span>`)}</h2>
      <div class="sis-seg" id="pj-vista" role="radiogroup" aria-label="Ver as contas como"><button type="button" class="sis-pill" role="radio" data-vista="cartoes" aria-checked="${vistaProj === 'cartoes'}">Cartões</button><button type="button" class="sis-pill" role="radio" data-vista="tabela" aria-checked="${vistaProj === 'tabela'}">Tabela</button></div></div>`;
    montar.push(() => sis.seg(document.getElementById('pj-vista'), (b) => { vistaProj = b.dataset.vista; tabAberta = null; desenhar(); }));
    if (!contas.length) return alterna + vazio('Nenhuma conta neste filtro.', 'Troque para Todas, ou escolha outra conta no topo.');
    if (vistaProj !== 'tabela') return alterna + `<div class="pj-cartoes">${contas.map(cartaoHTML).join('')}</div>`;
    const ab = tabAberta && contas.find((c) => c.conta === tabAberta);
    montar.push(() => { const host = document.querySelector('.pj-tab-host'); if (host) tabelaProjetos(host, contas); });
    return alterna + (ab ? `<section class="pj-tab-aberto" aria-label="Cartão de ${esc(ab.conta)}"><div class="pj-tab-aberto-h"><button type="button" class="sis-btn fantasma" data-tab-fechar>Fechar o cartão</button></div>${cartaoHTML(ab)}</section>` : '')
      + `<section class="sis-card pj-tab-card"><div class="pj-tab-host"></div></section>`;
  }
  const linkArea = (area) => ({ onboarding: '#onboarding', comercial: '#comercial', comvoce: '#comvoce', receber: '/index.html#receber', caixa: '/index.html#visao' }[area] || '#comvoce');
  const nomeArea = (area) => ({ onboarding: 'Início', comercial: 'Comercial', comvoce: 'Com você', receber: 'A receber', caixa: 'Caixa' }[area] || 'Com você');
  function operacaoHTML() {
    const { crit, aten, estado, topo } = estadoOperacao();
    const rot = { critica: 'Crítica', atencao: 'Atenção', saudavel: 'Saudável' }[estado];
    const k = (caixa && caixa.k) || {};
    const runway = caixa && caixa.saidaMedia && k.caixa_estimado != null ? (k.caixa_estimado / caixa.saidaMedia) : null;
    const rc = dados.receita || {}, cm = (dados.comercial || {}).resumo || {}, ob = dados.onboarding || {};
    // I14.4: a Operação conta sempre sobre as contas ativas, sem o filtro de conta e sem Ativas · Todas
    const ativas = (dados.contas || []).filter((c) => c.ativa);
    const scores = ativas.filter((c) => c.onboarding && c.onboarding.saude && c.onboarding.saude.score != null).map((c) => c.onboarding.saude.score);
    const saudeMedia = scores.length ? Math.round(scores.reduce((s, v) => s + v, 0) / scores.length) : null;
    const receberVenc = (dados.contas || []).flatMap((c) => c.a_receber || []).filter((r) => r.dias != null && r.dias < 0).reduce((s, r) => s + Number(r.valor || 0), 0);
    const etapasOnb = {}; ativas.filter((c) => c.onboarding && c.onboarding.etapa).forEach((c) => { etapasOnb[c.onboarding.etapa] = (etapasOnb[c.onboarding.etapa] || 0) + 1; });

    // 1 · aviso (3.17): o único botão primário da tela
    const aviso = `<section class="sis-aviso ${estado} pj-aviso" aria-label="Estado da operação">
        <span class="sis-estado"><span>${rot}</span></span>
        <div><div class="sis-aviso-m">${topo.length ? topo.map((s) => `<strong>${esc(s.conta)}</strong>: ${esc(s.texto)}`).join(' · ') : 'nenhum alerta: entregas, funil, caixa e recebimentos em dia'}</div>
          ${topo[0] && topo[0].ato ? `<div class="sis-aviso-a">→ ${esc(topo[0].ato)}</div>` : ''}</div>
        ${estado !== 'saudavel' && topo[0] ? `<a class="sis-btn primario" href="${linkArea(topo[0].area)}">Abrir ${nomeArea(topo[0].area)}</a>` : ''}
      </section>`;

    // 2 · herói (I16.1): o que entrou no mês, em três partes; a recorrente contratada fica ao lado, como referência
    const contratada = rc.recorrente_contratada, recebida = rc.recorrente_recebida;
    const partes = [['rec', 'recorrente', Number(recebida || 0)], ['proj', 'projeto', Number(rc.projeto_recebido || 0)], ['out', 'outras entradas', Number(rc.outras_entradas || 0)]];
    const entrou = partes.reduce((s, p) => s + p[2], 0);
    const semTipo = (rc.sem_tipo || []).length;
    const barra = entrou > 0 ? `<div class="pj-entrou" role="img" aria-label="${esc(partes.map(([, r, v]) => `${r} ${brl(v)}`).join(', '))}">${partes.filter((p) => p[2] > 0).map(([c, , v]) => `<i class="${c}" style="width:${(100 * v / entrou).toFixed(2)}%"></i>`).join('')}</div>` : '';
    // unslop 0020 (04/12/2026): o texto do chip da recorrente corre como frase num embrulho só (.sis-chip-t, o do D10);
    // sem ele cada pedaço era item de flex e ganhava 5 px ('(recebido R$ {{VALOR}} )')
    const heroi = `<section class="sis-hero" aria-label="Dinheiro do mês">
        <span class="sis-hero-r">Entrou no mês</span>
        <div class="sis-hero-l"><b class="n">${brl(entrou)}</b>${contratada != null ? chip(`<span class="sis-chip-t">recorrente contratada: <span class="n">${brl(contratada)}</span> por mês (recebido <span class="n">${brl(recebida)}</span>)</span>`, contratada && (recebida || 0) + 0.5 < contratada ? 'warn' : '') : ''}</div>
        ${barra}<p class="pj-entrou-leg">${partes.map(([c, r, v]) => `<span class="${c}">${r} <strong>${brl(v)}</strong></span>`).join('')}${semTipo ? `<span>${semTipo} ${semTipo === 1 ? 'conta' : 'contas'} sem tipo de contrato</span>` : ''}</p>
        ${fonteHTML()}
        <div class="sis-hero-acoes"><a class="sis-btn secundario" href="#comercial">Abrir Comercial</a><a class="sis-btn secundario" href="/index.html#visao">Abrir Caixa</a></div>
      </section>`;

    // 3 · fontes de receita (3.4): uma por conta, da maior para a menor; sem mensalidade, "projeto" e o recebido do mês
    const val = (l) => (l.recorrencia === 'mensal' ? l.mensalidade : l.recebido_mes) || 0;
    const fontes = (rc.contas || []).slice().sort((a, b) => val(b) - val(a));
    const fonte = (l) => {
      const mensal = l.recorrencia === 'mensal';
      const pct = mensal && l.mensalidade ? (l.recebido_mes || 0) / l.mensalidade : null;
      const ch = mensal ? ((l.recebido_mes || 0) + 0.5 >= l.mensalidade ? chip('recebido', 'ok') : l.divergencia ? chip('sem entrada no mês', 'warn') : chip('aguardando'))
        : l.divergencia ? chip('sem entrada no mês', 'warn') : l.recorrencia ? chip(l.recebido_mes ? 'entrou no mês' : 'nada no mês') : chip('sem tipo de contrato');
      return `<a class="sis-card sis-kpi sis-fonte" href="#projetos" data-filtrar-conta="${esc(l.conta)}" aria-label="${esc(l.conta)}: ${brl(mensal ? l.mensalidade : l.recebido_mes)} ${mensal ? 'por mês' : l.recorrencia ? 'de projeto no mês' : 'no mês, sem tipo de contrato'}">
        <div class="sis-kpi-t"><span class="sis-ic">${inicial(l.conta)}</span><span class="sis-fonte-nome">${esc(l.conta)}</span></div>
        <b class="n">${brl(mensal ? l.mensalidade : l.recebido_mes)}<small>${mensal ? '/mês' : l.recorrencia ? 'projeto' : 'no mês'}</small></b>
        <div class="sis-kpi-p">${ch}</div>${pct != null ? `<div class="sis-prog${pct >= 1 ? ' cheia' : ''}" aria-hidden="true"><i style="width:${Math.min(100, pct * 100).toFixed(1)}%"></i></div>` : ''}</a>`;
    };

    // 4 · os quatro cartões que decidem (I16.2)
    const spark = caixa && caixa.projecao.length ? sis.spark(caixa.projecao.map((p) => p.saldo_conservador)) : '';
    const fila = filaOperador({ padrao: true }).filter((i) => !i.feito), agoraN = fila.filter((i) => blocoDe(i) === 'agora').length;
    const cartoes = [
      kpi({ ic: 'caixa', rot: 'Caixa estimado', href: '/index.html#visao', cls: 'pj-kcaixa', valor: k.caixa_estimado != null ? brl(k.caixa_estimado) : '—', neg: k.caixa_estimado < 0, estado: runway != null && runway < 1 ? 'is-bad' : '',
        chip: runway != null ? chip(`cobre ${UM.format(runway)} ${runway >= 2 ? 'meses' : 'mês'} de saídas`, runway < 1 ? 'bad' : '') : chip(caixa ? 'sem média de saídas' : 'Caixa não lido'), extra: spark }),
      kpi({ ic: 'receber', rot: 'A receber atrasado', href: '/index.html#receber', valor: brl(receberVenc), estado: receberVenc > 0 ? 'is-bad' : '', chip: receberVenc > 0 ? chip('atrasado', 'bad ponto') : chip('nada atrasado', 'ok') }),
      kpi({ ic: 'pipeline', rot: 'Propostas na mesa', href: '#comercial', valor: brl(cm.pipeline_ponderado), sub: `pesado pela chance · ${cm.vivos || 0} no funil` }),   // unslop 0021: o 'sem valor' mora no Comercial (Vivos no funil, l.638)
      kpi({ ic: 'vivos', rot: 'Com você', href: '#comvoce', valor: fila.length, estado: agoraN ? 'is-bad' : '', chip: agoraN ? chip(`${agoraN} para agora`, 'bad ponto') : chip('nada para agora', 'ok'), sub: 'o que depende só de você' }),
    ].join('');

    // 5 · saúde das entregas (I16.3): menor e recolhível; base pequena escrita (n < 5 é leitura, não tendência)
    const baseTempo = ativas.filter((c) => c.onboarding && c.onboarding.ttfv != null).length;
    const baseAtiv = ob.base_primeiro_valor || 0;
    const base = (n) => (n < 5 ? `base: ${n} ${n === 1 ? 'conta' : 'contas'}` : '');
    const saudeEntregas = `<details class="sis-card pj-sec pj-saude-e" data-k="operacao|saude" open><summary><h2>Saúde das entregas</h2><span class="sis-card-sub solta">contas em início, do aceite ao primeiro resultado</span></summary>
      <div class="pj-grid">
        ${kpi({ ic: 'onboarding', rot: 'Em início', href: '#onboarding', valor: ob.em_onboarding ?? '—', sub: ob.sem_d0 ? `${ob.sem_d0} sem data do aceite` : '' })}
        ${kpi({ ic: 'saude', rot: 'Saúde média', valor: saudeMedia ?? '—', estado: saudeMedia != null && saudeMedia < 70 ? 'is-warn' : '', chip: saudeMedia != null && saudeMedia < 70 ? chip('abaixo da meta', 'warn ponto') : '', sub: `meta: 70 ou mais${scores.length < 5 ? ' · ' + base(scores.length) : ''}`,
          extra: saudeMedia != null ? `<div class="sis-medidor pj-med" role="img" aria-label="saúde média ${saudeMedia} de 100, meta 70"><i style="width:${Math.max(0, Math.min(100, saudeMedia))}%"></i><u style="left:70%"></u></div>` : '' })}
        ${kpi({ ic: 'ttfv', rot: 'Até o 1º resultado', valor: ob.ttfv_mediano != null ? ob.ttfv_mediano + ' dias' : '—', sub: ['meta: menos de 30 dias', base(baseTempo)].filter(Boolean).join(' · ') })}
        ${kpi({ ic: 'ativacao', rot: 'Contas com 1º resultado', valor: ob.pct_primeiro_valor != null ? ob.pct_primeiro_valor + '%' : '—', sub: [baseAtiv ? `de ${baseAtiv} ${baseAtiv === 1 ? 'conta' : 'contas'} com mais de 30 dias` : '', base(baseAtiv)].filter(Boolean).join(' · ') })}
      </div></details>`;
    const proj7 = prazos(ativas, { semDono: true, semConta: true }).filter((p) => p.dias != null && p.dias >= 0 && p.dias <= 7).length;
    const cartaoPrazos = `<article class="sis-card g4 pj-tem-calor"><div class="sis-kpi-t">${ic('prazos')}<span>Prazos · 6 semanas</span></div>
        <div class="pj-prazos"><div><b class="n">${proj7}</b><div class="sis-kpi-p"><small>nos próximos 7 dias</small></div></div><div data-montar="calor-op"></div></div></article>`;

    // 6 · funis em barras (3.14 etapas): aceso = etapa com item em alerta vermelho
    const comVerm = new Set(((dados.comercial || {}).itens || []).filter((i) => (i.alertas || []).some((a) => a.nivel === 'vermelho')).map((i) => i.etapa));
    const onbVerm = new Set(ativas.filter((c) => c.onboarding && (c.onboarding.alertas || []).some((a) => a.nivel === 'vermelho')).map((c) => c.onboarding.etapa));
    const ETC = [['contato', 'Contato'], ['g0', 'Diagnóstico'], ['ancoras', 'Números'], ['proposta', 'Proposta'], ['aceite', 'Aceite']];
    const ETO = [['passagem', 'Passagem'], ['kickoff', 'Início'], ['adocao', 'Uso'], ['revisao', 'Revisão'], ['expansao', 'Expansão']];
    montar.push(() => {
      const etapas = (ets, cont, verm, alvo) => sis.barras(ets.map(([key, nome]) => ({ rot: nome, valor: cont[key] || 0, href: alvo, aria: `${nome}: ${cont[key] || 0}${verm.has(key) ? ', com alerta vermelho' : ''}` })),
        { tipo: 'etapas', trilho: 84, ativo: ets.map(([key], i) => (verm.has(key) ? i : -1)).filter((i) => i >= 0) });
      document.querySelector('[data-montar="funil-com"]')?.replaceWith(etapas(ETC, cm.por_etapa || {}, comVerm, '#comercial'));
      document.querySelector('[data-montar="funil-onb"]')?.replaceWith(etapas(ETO, etapasOnb, onbVerm, '#onboarding'));
      const h = hoje(), mp = cargaPorDia({ semDono: true, semConta: true, contas: ativas });
      document.querySelector('[data-montar="calor-op"]')?.replaceWith(sis.calor(mp, { de: sis.soma(h, -7), ate: sis.soma(h, 34), hoje: h, modo: 'navegacao', contagem: true,
        resumo: 'Prazos por dia, de uma semana atrás a cinco à frente', rotulo: rotuloCarga, onClick: (d) => { prazoDia = d; location.hash = 'prazos'; } }));
    });
    const legendaFunil = (n) => (n ? `<span class="sis-card-sub solta">aceso: etapa com alerta vermelho</span>` : '');

    // 7 · alertas (só o que pede ato, I09); quem espera resposta ganha a linha com os botões (I10)
    const linha = (s, nivel) => s.sr ? linhaSR(s) : `<li class="sis-alerta${nivel === 'bad' ? ' bad' : ''}"><a class="pj-al" href="${linkArea(s.area)}"${s.area === 'comercial' ? ` data-abrir-ficha="${esc(s.conta)}"` : ''}${s.area === 'onboarding' ? ` data-onb-ir="${esc(s.conta)}"` : ''}><strong>${esc(s.conta)}</strong> · ${esc(s.texto)}<small>${esc({ onboarding: 'início', comercial: 'comercial', receber: 'caixa', caixa: 'caixa', comvoce: 'com você' }[s.area] || '')}</small>${s.ato ? `<small class="ato">${esc(s.ato)}</small>` : ''}</a></li>`;
    const linhaSR = (s) => {
      const x = s.sr, wa = waDe(x.chat);
      return `<li class="sis-alerta bad"><div class="pj-al"><strong>${esc(x.quem)}</strong> · ${esc(s.texto)}${x.conta && x.conta !== x.quem ? `<small>${esc(x.conta)}</small>` : ''}${x.trecho ? `<p class="cv-trecho pj-2l">“${esc(x.trecho)}”</p>` : ''}${x.ato ? `<small class="ato">${esc(x.ato)}</small>` : ''}
        <span class="cv-acoes">${wa ? `<a class="sis-btn secundario" href="${esc(wa)}" target="_blank" rel="noopener">Abrir conversa</a>` : `<button type="button" class="sis-btn secundario" data-cv-copiar-nome="${esc(x.quem)}" title="o número não está no registro: copia o nome para buscar no WhatsApp">Copiar o nome</button>`}<button type="button" class="sis-btn fantasma" data-cv-respondi="${esc(chaveSR(x))}">Já respondi</button></span></div></li>`;
    };
    // 8 · o que saiu da Hoje (I02.9): o que está para entrar e as contas sem conversa; os painéis a corrigir vão para a arrumação
    const receber = ativas.flatMap((c) => (c.a_receber || []).map((r) => ({ ...r, conta: c.conta })));
    const receberHTML = receber.length ? `<ul class="sis-lista">${receber.map((r) => `<li class="sis-item ${classeDias(r.dias)}">${circulo(r.conta)}<div class="sis-item-t"><div>${esc(r.descricao || 'a receber')}</div><small>${esc(r.conta)}${r.certeza ? ' · ' + esc(r.certeza) : ''}</small></div><div class="sis-item-v"><b class="pos">${brl(r.valor)}</b><small>${r.vencimento ? dataBR(r.vencimento) + ' · ' + relativo(r.dias) : esc(r.estado || 'sem data')}</small></div></li>`).join('')}</ul>` : vazio('Nada combinado em aberto para receber.');
    const semConversa = ativas.filter((c) => c.sem_toque_dias != null && c.sem_toque_dias > 7).sort((a, b) => b.sem_toque_dias - a.sem_toque_dias);
    const semConversaHTML = semConversa.length ? `<ul class="sis-lista">${semConversa.map((c) => `<li class="sis-item cv-linha ${c.sem_toque_dias > 14 ? 'venc' : 'perto'}">${circulo(c.conta)}<div class="sis-item-t">${texto2(c.proximo_marco || c.projeto || '', c.proximo_marco_completo, 'op|sc|' + c.conta)}<small>${esc(c.conta)}</small></div><div class="sis-item-v"><b class="q">${c.sem_toque_dias} dias</b><small>sem conversa</small></div></li>`).join('')}</ul>` : vazio('Todas as contas ativas tiveram conversa na semana.');
    const corrigir = (dados.contas || []).filter((c) => (c.erros && c.erros.length) || (c.ativa && c.defasagem_dias > 3))
      .map((c) => ({ conta: c.conta, texto: (c.erros && c.erros.length) ? c.erros.join('; ') : `a ficha da conta está ${c.defasagem_dias} dias atrás do registro`, ato: 'a sessão atualiza a ficha' }));
    const arrumar = sinaisOperacao().arrumar.concat(corrigir);

    return `${aviso}${heroi}
      <div class="pj-grid">${cartoes}</div>
      ${saudeEntregas}
      ${fontes.length ? `<div class="sis-fontes pj-fontes" aria-label="Fontes de receita">${fontes.map(fonte).join('')}</div>` : ''}
      <div class="pj-grid">
        <section class="sis-card g4 pj-funil">${cabCard('Funil comercial', `${legendaFunil(comVerm.size)}<a class="sis-pill" href="#comercial">Abrir</a>`)}<div data-montar="funil-com"></div></section>
        <section class="sis-card g4 pj-funil">${cabCard('Início das contas', `${legendaFunil(onbVerm.size)}<a class="sis-pill" href="#onboarding">Abrir</a>`)}<div data-montar="funil-onb"></div></section>
        ${cartaoPrazos}
      </div>
      <section class="sis-card">${cabCard('Alertas críticos', chip(`<span class="n">${crit.length}</span>`, crit.length ? 'bad' : ''))}${crit.length ? `<ul class="sis-alertas">${crit.map((s) => linha(s, 'bad')).join('')}</ul>` : vazio('Nenhum alerta crítico agora.')}</section>
      ${aten.length ? `<section class="sis-card pj-sec"><details data-k="operacao|atencao"><summary><h2>Atenção</h2>${chip(`<span class="n">${aten.length}</span>`, 'warn')}</summary><ul class="sis-alertas">${aten.map((s) => linha(s, 'warn')).join('')}</ul></details></section>` : ''}
      <div class="pj-grid">
        <div class="pj-col g6">${bloco('A receber', receber.length, receberHTML)}</div>
        <div class="pj-col g6">${bloco('Sem conversa há mais de 7 dias', semConversa.length, semConversaHTML, 'warn')}</div>
      </div>
      ${ob.ultima_escuta !== undefined ? `<p class="sis-src pj-escuta ${ob.ultima_escuta ? (diasAte(ob.ultima_escuta) < -7 ? 'velho' : '') : 'velho'}"><i></i>${ob.ultima_escuta ? `Última conversa de escuta com cliente: ${dataBR(ob.ultima_escuta)}` : 'Nenhuma conversa de escuta com cliente registrada'}</p>` : ''}
      ${arrumacaoHTML(arrumar, 'operacao|arrumacao')}`;
  }

  // ── OPERAÇÃO: os sinais e o estado (o desenho da tela está acima; a leitura do Caixa ficou no núcleo) ──
  function sinaisOperacao() {
    const contas = (dados.contas || []).filter((c) => c.ativa);
    // 16/11/2026 (I09): só o alerta de classe "ato" conta e aparece; "arrumacao" vai para o bloco recolhido do fim da tela
    const crit = [], aten = [], arrumar = [];
    const poe = (a, item) => (!ehAto(a) ? arrumar : a.nivel === 'vermelho' ? crit : aten).push(item);
    contas.forEach((c) => {
      const o = c.onboarding || {};
      (o.alertas || []).forEach((a) => poe(a, { conta: c.conta, texto: a.texto, ato: a.ato, area: 'onboarding' }));
      (c.a_receber || []).filter((r) => r.dias != null && r.dias < -3).forEach((r) => crit.push({ conta: c.conta, texto: `a receber vencido há ${-r.dias} d · ${brl(r.valor)}`, ato: 'entender o porquê antes de cobrar', area: 'receber' }));
    });
    ((dados.comercial || {}).itens || []).forEach((i) => (i.alertas || []).forEach((a) => poe(a, { conta: i.nome, texto: a.texto, ato: a.ato, area: 'comercial' })));
    // 16/11/2026 (I10): quem espera resposta há 7 dias ou mais, de qualquer conta (inclusive de conta arquivada)
    (dados.sem_resposta || []).filter((x) => x.dias >= 7 && !oculto(chaveSR(x))).forEach((x) => crit.push({ conta: x.quem, texto: `espera sua resposta há ${x.dias} dias`, ato: x.ato, area: 'comvoce', sr: x }));
    const rc = dados.receita || {};
    (rc.contas || []).filter((l) => l.divergencia).forEach((l) => aten.push({ conta: l.conta, texto: `mensalidade de ${brl(l.mensalidade)} sem entrada no mês`, ato: 'conferir o pagamento no Caixa', area: 'caixa' }));
    if (caixa && caixa.k && caixa.saidaMedia && caixa.k.caixa_estimado != null && caixa.k.caixa_estimado / caixa.saidaMedia < 1) crit.push({ conta: 'Caixa', texto: 'caixa cobre menos de 1 mês de saídas', ato: 'abrir o Caixa: o que vence em 30 dias e o que entra', area: 'caixa' });
    return { crit, aten, arrumar };
  }
  // o estado da operação, o mesmo no aviso da tela e no aviso mini do pé da barra lateral (crítico primeiro)
  function estadoOperacao() {
    const { crit, aten } = sinaisOperacao();
    const estado = crit.length ? 'critica' : aten.length ? 'atencao' : 'saudavel';
    return { crit, aten, estado, topo: (crit.length ? crit : aten).slice(0, 3) };
  }

  // ── prazo novo pela tela (16/11/2026, I30; movido do núcleo em 16/11, lote 5 do SDR): o quê, data, de quem e se pode atrasar; vai a public.painel_acoes como
  // novo_marco (alvo conta; valor = a data; nota = JSON { o_que, dono, duro }) e o acoes_do_painel.py acrescenta a linha em
  // `marcos:` do PAINEL.md. Sem o 022-acao-novo-marco.sql no banco, a restrição recusa e o botão some nesta sessão.
  // (novoMarcoOk mora no núcleo: a Com você o lê antes de esta parte chegar)
  const DONO_NP = [['operador', 'Comigo'], ['cliente', 'Cliente'], ['operação', 'Operação']];
  function novoPrazoHTML(onde) {
    if (!acoesOk) return '';
    if (!novoMarcoOk) return `<div class="pj-meta">${naoLigado('Criar prazo pela tela', '022-acao-novo-marco.sql')}</div>`;
    const ativas = (dados.contas || []).filter((c) => c.ativa);
    const sel = onde === 'cv' ? `<label class="sis-campo"><span>Conta</span><select class="sis-input np-conta">${ativas.map((c) => `<option value="${esc(c.conta)}"${c.conta === conta ? ' selected' : ''}>${esc(c.conta)}</option>`).join('')}</select></label>` : '';
    return `<div class="acao-form pj-np" data-np="${esc(onde)}" role="group" aria-label="Prazo novo">
      ${sel}<label class="sis-campo"><span>O quê</span><input type="text" class="sis-input np-oque" maxlength="300" placeholder="o que tem de acontecer"></label>
      <div class="pj-np-l"><label class="sis-campo"><span>Data</span><input type="date" class="sis-input np-data" value="${esc(sis.soma(hoje(), 7))}"></label>
        <div class="sis-campo"><span>De quem</span><div class="sis-seg np-dono" role="radiogroup" aria-label="De quem é o prazo">${DONO_NP.map(([v, r], i) => `<button type="button" class="sis-pill" role="radio" data-np-dono="${esc(v)}" aria-checked="${i === 0}">${r}</button>`).join('')}</div></div></div>
      <label class="np-duro"><input type="checkbox" class="np-duro-c"> não pode atrasar</label>
      <div class="acao-botoes"><button type="button" class="sis-btn primario" data-np-salvar>Criar o prazo</button><button type="button" class="sis-btn fantasma" data-np-cancelar>Cancelar</button></div>
      <p class="acao-msg"></p></div>`;
  }
  function abrirNovoPrazo(onde) {
    novoPrazo = novoPrazo === onde ? null : onde;
    desenhar();
    const f = novoPrazo && [...document.querySelectorAll('.pj-np')].find((x) => x.dataset.np === onde);
    if (f) { f.querySelectorAll('.np-dono').forEach((s) => sis.seg(s)); f.querySelector('.np-oque').focus(); }
  }
  async function salvarNovoPrazo(f) {
    const msg = f.querySelector('.acao-msg');
    const o_que = f.querySelector('.np-oque').value.replace(/\s+/g, ' ').trim(), data = f.querySelector('.np-data').value;
    const nomeConta = f.dataset.np === 'cv' ? f.querySelector('.np-conta')?.value : f.dataset.np;
    const c = (dados.contas || []).find((x) => x.conta === nomeConta);
    const donoNp = (f.querySelector('.np-dono [aria-checked="true"]') || f.querySelector('.np-dono button')).dataset.npDono;
    if (!c) { msg.textContent = 'Escolha a conta.'; return; }
    if (!o_que) { msg.textContent = 'Escreva o que tem de acontecer.'; f.querySelector('.np-oque').focus(); return; }
    if (!data) { msg.textContent = 'Escolha a data.'; return; }
    const nota = JSON.stringify({ o_que, dono: donoNp, duro: f.querySelector('.np-duro-c').checked });
    f.querySelectorAll('button, input, select').forEach((el) => { el.disabled = true; });
    msg.classList.add('neutra'); msg.textContent = 'salvando…';
    const { data: r, error } = await sb.rpc('registrar_acao', { p_alvo: 'conta', p_conta: pastaDe(c), p_ref: 'novo|' + Date.now(), p_prazo: null, p_acao: 'novo_marco', p_valor: data, p_nota: nota });
    if (error || !r) {
      f.querySelectorAll('button, input, select').forEach((el) => { el.disabled = false; });
      msg.classList.remove('neutra');
      if (recusaReabrir(error) || faltaNoBanco(error)) { novoMarcoOk = false; desenhar(); sis.toast('O banco ainda não aceita criar prazo pela tela. A sessão precisa aplicar a atualização do banco.', { ms: 8000 }); return; }
      msg.textContent = 'Não salvou: ' + motivoErro(error) + '. Tente de novo.'; return;
    }
    acoes = [r, ...acoes]; novoPrazo = null;
    desenhar();
    sis.toast(`Prazo novo para ${c.conta}: ${dataBR(data)}. Entra na conta em até 2 minutos.`, { acao: 'Desfazer', aoClicar: () => desfazerAcao(r.id) });
  }

  // ── COMERCIAL (08/11/2026 · §4.8) ──────────────────────
  const ETAPAS_COM = [['contato', 'Contato'], ['g0', 'Diagnóstico'], ['ancoras', 'Números da proposta'], ['proposta', 'Proposta'], ['aceite', 'Aceite'], ['perdido', 'Perdido']];   // I15: a chave não muda
  const DOR_FONTE = { D: 'fala dela', O: 'fato observado', I: 'indicador, hipótese', V: 'leitura nossa, hipótese' };   // I15: sem as letras na tela
  const valorTxt = (i) => i.valor == null ? 'sem valor' : (i.recorrencia === 'mensal' ? `${brl(i.valor)}/mês${i.meses ? ' × ' + i.meses : ''}` : brl(i.valor));
  // I24 (16/11/2026): as ações do prospect vão a public.painel_acoes (alvo 'prospect'; 010-comercial.sql, 021-acao-reabrir.sql) e
  // a VPS aplica na ficha (acoes_do_painel.py). Nada aqui manda mensagem a ninguém.
  //   etapa e aceite: ref = a pasta da ficha (uma substitui a outra enquanto a VPS não aplica, como no banco);
  //   "Conversei hoje" (nota, valor = a data) e o próximo passo (proximo: valor = a data, nota = o texto) levam um sufixo no ref
  //   (#toque, #proximo): o registrar_acao apaga a pendente do mesmo alvo, e sem o sufixo a conversa apagaria a etapa movida.
  //   O acoes_do_painel.py tira o sufixo antes de achar a ficha.
  const comItens = () => (((dados && dados.comercial) || {}).itens || []);
  const comItem = (nome) => comItens().find((i) => i.nome === nome);
  const alvoCom = (i, qual) => alvoDe('prospect', i.nome, i.pasta + (qual ? '#' + qual : ''), null, i.nome);
  // a ação vale sobre o dado enquanto não foi aplicada, ou se foi aplicada depois de o dado ser gerado
  const valeSobreDado = (a) => !!a && !a.erro && (!a.aplicado_em || (geradoMs() != null && Date.parse(a.criado_em) > geradoMs()));
  const nomeEtapa = (k) => (ETAPAS_COM.find((e) => e[0] === k) || [k, k])[1];
  function etapaVista(i) {
    const a = acoesOk ? ultimaAcao(alvoCom(i)) : null;
    if (!valeSobreDado(a)) return i.etapa;
    return a.acao === 'aceite' ? 'aceite' : a.acao === 'etapa' ? a.valor : i.etapa;
  }
  let proximoOk = true, proximoRecusa = null;   // o banco antes do 021 recusa 'proximo': a edição some, com a frase na ficha que tentou
  const estadoAcaoHTML = (a, o = {}) => !a ? '' : a.erro ? `<span class="acao-estado erro" role="status">não salvou: ${esc(a.erro)}</span>`
    : !a.aplicado_em ? `<span class="acao-estado" role="status">${o.txt ? esc(o.txt) + ' · ' : ''}salvando (até 2 min) <button type="button" data-desfazer-acao="${a.id}">desfazer</button></span>`
      : o.salvo ? `<span class="acao-estado">✓ ${o.txt ? esc(o.txt) + ' · ' : ''}salvo</span>` : '';
  // a etapa pelo teclado (o arrasto tem o mesmo caminho): o seletor e "Mover"; Aceite pede a data, Perdido pede o motivo
  function comAcaoHTML(i) {
    if (!acoesOk || i.etapa === 'aceite') return '';
    const a = ultimaAcao(alvoCom(i)), ev = etapaVista(i);
    const txt = a && (a.acao === 'aceite' ? 'aceite em ' + dataBR(a.valor) : a.acao === 'etapa' ? 'etapa: ' + nomeEtapa(a.valor) : '');
    return `<div class="acao-form com-acao" data-ref="${esc(i.pasta)}" data-nome="${esc(i.nome)}">
      <div class="acao-botoes">
        <select class="com-etapa sis-input" aria-label="Etapa de ${esc(i.nome)}">${ETAPAS_COM.map(([k, n]) => `<option value="${k}"${k === ev ? ' selected' : ''}>${n}</option>`).join('')}</select>
        <button type="button" class="sis-btn secundario" data-com-acao="etapa">Mover etapa</button>
        ${estadoAcaoHTML(a && (a.acao === 'etapa' || a.acao === 'aceite') ? a : null, { txt })}
      </div>
      <p class="acao-msg neutra">Aceite pede a data e abre a tarefa "Abrir a conta"; Perdido pede o motivo. Também se arrasta o cartão no funil.</p>
    </div>`;
  }
  // "Conversei hoje": a conversa de hoje entra na ficha (ultimo_toque) e no registro dela
  function comToqueHTML(i) {
    const a = acoesOk ? ultimaAcao(alvoCom(i, 'toque')) : null, usa = valeSobreDado(a);
    const txt = usa ? `conversa de ${dataBR(a.valor)} registrada` : ultimaConversa(i);
    const botao = acoesOk && !usa && i.etapa !== 'aceite' ? `<button type="button" class="sis-btn fantasma acao-b" data-com-toque="${esc(i.nome)}">Conversei hoje</button>` : '';
    return `<div class="com-toque"><span class="pj-meta">${esc(txt)}</span>${botao}${estadoAcaoHTML(a)}</div>`;
  }
  // o próximo passo e a data se editam no lugar: o clique troca o texto por dois campos; Enter grava ('proximo'), Esc volta
  function comProximoHTML(i) {
    const a = acoesOk ? ultimaAcao(alvoCom(i, 'proximo')) : null, usa = valeSobreDado(a);
    const passo = usa ? a.nota : i.proximo_passo, prazo = usa ? a.valor : i.proximo_prazo;
    const corpo = `${passo ? `<b>${esc(passo)}</b>` : '<b class="com-sem">sem próximo passo</b>'}<span class="pj-meta ${classeDias(prazo ? diasAte(prazo) : null)}">${prazo ? dataBR(prazo) + ' · ' + relativo(diasAte(prazo)) : 'sem data'}</span>`;
    const editavel = acoesOk && proximoOk && i.etapa !== 'aceite';
    return `<div class="pj-marco com-prox">${editavel ? `<button type="button" class="com-prox-b" data-com-prox="${esc(i.nome)}" aria-label="Próximo passo: ${esc(passo || 'nenhum')}, ${prazo ? dataBR(prazo) : 'sem data'}. Editar">${corpo}<small class="com-prox-dica" aria-hidden="true">editar</small></button>` : corpo}
      ${estadoAcaoHTML(a)}${!proximoOk && proximoRecusa === i.nome ? `<div class="pj-meta">${naoLigado('Editar o próximo passo pela tela', '021-acao-reabrir.sql')}</div>` : ''}</div>`;
  }
  function abrirProximo(btn) {
    const i = comItem(btn.dataset.comProx); if (!i) return;
    const a = ultimaAcao(alvoCom(i, 'proximo')), usa = valeSobreDado(a);
    const f = document.createElement('div');
    f.className = 'com-prox-f'; f.dataset.nome = i.nome;
    f.innerHTML = `<input type="text" class="sis-input com-prox-t" maxlength="300" placeholder="O próximo passo" aria-label="Próximo passo de ${esc(i.nome)} (Enter grava, Esc cancela)">
      <input type="date" class="sis-input com-prox-d" aria-label="Data do próximo passo">
      <span class="com-prox-a"><button type="button" class="sis-btn secundario" data-com-prox-ok>Gravar</button><button type="button" class="sis-btn fantasma" data-com-prox-sair>Cancelar</button></span>
      <p class="acao-msg" role="status"></p>`;
    f.querySelector('.com-prox-t').value = (usa ? a.nota : i.proximo_passo) || '';
    f.querySelector('.com-prox-d').value = (usa ? a.valor : i.proximo_prazo) || sis.soma(hoje(), 7);
    btn.replaceWith(f);
    const t = f.querySelector('.com-prox-t'); t.focus(); t.select();
  }
  async function gravarProximo(f) {
    const i = comItem(f.dataset.nome); if (!i) return;
    const texto = f.querySelector('.com-prox-t').value.replace(/\s+/g, ' ').trim(), data = f.querySelector('.com-prox-d').value, msg = f.querySelector('.acao-msg');
    if (!texto) { msg.textContent = 'Escreva o próximo passo.'; f.querySelector('.com-prox-t').focus(); return; }
    if (!data) { msg.textContent = 'Escolha a data.'; f.querySelector('.com-prox-d').focus(); return; }
    const trava = (s) => f.querySelectorAll('input, button').forEach((el) => { el.disabled = s; });
    trava(true); msg.textContent = 'salvando…';
    const x = alvoCom(i, 'proximo');
    const { data: d, error } = await sb.rpc('registrar_acao', { p_alvo: 'prospect', p_conta: i.nome, p_ref: x.ref, p_prazo: null, p_acao: 'proximo', p_valor: data, p_nota: texto });
    if (error || !d) {
      if (recusaReabrir(error)) { proximoOk = false; proximoRecusa = i.nome; desenhar(); pintarFichaModal({ forcar: true }); sis.toast('Editar o próximo passo pela tela ainda não está ligado no banco.', { ms: 7000 }); return; }
      trava(false); msg.textContent = 'Não salvou: ' + motivoErro(error) + '. Tente de novo.'; return;
    }
    aposAcao(x.k, d, 'proximo', data, `Próximo passo de ${i.nome}: ${dataBR(data)}`);
    pintarFichaModal({ forcar: true });
  }
  // mover de etapa: o arrasto, Alt+← →, o seletor da ficha. Aceite pede a data; Perdido pede o motivo em uma linha
  async function moverEtapa(nome, etapa) {
    const i = comItem(nome); if (!i || !acoesOk) return;
    if (!ETAPAS_COM.some((e) => e[0] === etapa) || etapa === etapaVista(i)) return;
    const x = alvoCom(i);
    if (etapa === 'aceite') {
      const d = await pedirCom({ titulo: `Aceite de ${i.nome}`, sub: 'A data do aceite começa as etapas do início e abre a tarefa "Abrir a conta". Nada é enviado ao cliente.', tipo: 'date', rotulo: 'Data do aceite', valor: hoje(), ok: 'Registrar aceite' });
      if (d) await registrarDireto(x.k, 'aceite', d, null, { fala: `Aceite de ${i.nome} em ${dataBR(d)}` });
      return;
    }
    if (etapa === 'perdido') {
      const m = await pedirCom({ titulo: `${i.nome} vai para Perdido`, sub: 'Em uma linha: por que não fechou. Vai literal para a ficha.', tipo: 'text', rotulo: 'Motivo', ok: 'Marcar como perdido' });
      if (m) await registrarDireto(x.k, 'etapa', 'perdido', m, { fala: `${i.nome}: Perdido` });
      return;
    }
    await registrarDireto(x.k, 'etapa', etapa, null, { fala: `${i.nome}: ${nomeEtapa(etapa)}` });
  }
  // a janela pequena que pede um dado só (a data do aceite, o motivo da perda); devolve o valor, ou null se cancelou
  function pedirCom(o) {
    let m = document.getElementById('com-pede');
    if (!m) {
      m = document.createElement('dialog');
      m.id = 'com-pede'; m.className = 'sis-modal'; m.setAttribute('aria-labelledby', 'com-pede-t');
      m.innerHTML = `<form class="sis-modal-corpo" method="dialog" novalidate><h3 id="com-pede-t"></h3><p class="sis-modal-sub" id="com-pede-s"></p>
        <label class="sis-campo"><span id="com-pede-r"></span><input id="com-pede-in" class="sis-input" maxlength="300" autocomplete="off"></label>
        <p class="sis-modal-msg" id="com-pede-m" role="status"></p>
        <div class="sis-modal-acoes"><button type="button" class="sis-btn secundario" id="com-pede-nao">Cancelar</button><button type="submit" class="sis-btn primario" id="com-pede-ok"></button></div></form>`;
      document.body.appendChild(m);
      m.querySelector('form').addEventListener('submit', (ev) => {
        ev.preventDefault();
        const v = m.querySelector('#com-pede-in').value.trim();
        if (!v) { m.querySelector('#com-pede-m').textContent = m.dataset.tipo === 'date' ? 'Escolha a data.' : (m.dataset.vazio || 'Escreva o motivo.'); return; }
        const fim = m._fim; m._fim = null; m.close(); if (fim) fim(v);
      });
      m.querySelector('#com-pede-nao').addEventListener('click', () => m.close());
      m.addEventListener('close', () => { const fim = m._fim; m._fim = null; if (fim) fim(null); const q = m._abriu; m._abriu = null; if (q && document.contains(q)) q.focus(); });
    }
    return new Promise((resolve) => {
      m._fim = resolve; m._abriu = document.activeElement; m.dataset.tipo = o.tipo; m.dataset.vazio = o.vazio || '';
      m.querySelector('#com-pede-t').textContent = o.titulo;
      m.querySelector('#com-pede-s').textContent = o.sub || '';
      m.querySelector('#com-pede-r').textContent = o.rotulo;
      const inp = m.querySelector('#com-pede-in');
      inp.type = o.tipo === 'date' ? 'date' : 'text'; inp.value = o.valor || ''; inp.placeholder = o.tipo === 'date' ? '' : (o.ph || 'por que não fechou');
      m.querySelector('#com-pede-ok').textContent = o.ok;
      m.querySelector('#com-pede-m').textContent = '';
      if (!m.open) m.showModal();
      inp.focus();
    });
  }
  // a ficha abre num dialog (o clique no cartão do funil, a busca, o alerta); a lista de fichas continua embaixo
  let comModal = null;
  function fichaModalEl() {
    let m = document.getElementById('com-modal');
    if (m) return m;
    m = document.createElement('dialog');
    m.id = 'com-modal'; m.className = 'sis-modal pj-modal-ficha'; m.setAttribute('aria-labelledby', 'com-modal-t');
    document.body.appendChild(m);
    m.addEventListener('click', (ev) => {
      if (ev.target.closest('[data-com-modal-fechar]')) { m.close(); return; }
      if (ev.target !== m) return;
      const r = m.getBoundingClientRect();
      if (ev.clientX < r.left || ev.clientX > r.right || ev.clientY < r.top || ev.clientY > r.bottom) m.close();
    });
    m.addEventListener('close', () => {
      const nome = comModal; comModal = null; fichaAberta = null;
      document.querySelectorAll('.sis-kcard[data-com].aberto, .pj-ficha.aberta').forEach((el) => el.classList.remove('aberto', 'aberta'));
      const q = m._abriu; m._abriu = null;
      if (q && document.contains(q)) q.focus(); else if (nome) document.querySelector(`.sis-kcard[data-com="${CSS.escape(nome)}"]`)?.focus();
    });
    return m;
  }
  // repinta a ficha aberta (depois de uma ação, de uma leitura nova); o foco volta ao mesmo controle
  function focoDe(el, dentro) {
    if (!el || !dentro.contains(el)) return null;
    if (el.id) return '#' + CSS.escape(el.id);
    const at = [...el.attributes].filter((x) => x.name.startsWith('data-')).map((x) => `[${x.name}="${CSS.escape(x.value)}"]`).join('');
    return at ? el.tagName.toLowerCase() + at : el.className ? el.tagName.toLowerCase() + '.' + String(el.className).trim().split(/\s+/).map((c) => CSS.escape(c)).join('.') : null;
  }
  // o aviso (sis.toast) nasce dentro da janela aberta: repintar a janela não o apaga
  function trocarCorpo(m, html) { const t = m.querySelector(':scope > .sis-toast'); m.innerHTML = html; if (t) m.appendChild(t); }
  function pintarFichaModal(o = {}) {
    const m = document.getElementById('com-modal'); if (!m || !m.open || !comModal) return;
    const i = comItem(comModal); if (!i) { m.close(); return; }
    if (!o.forcar && m.querySelector('.com-prox-f') && m.contains(document.activeElement)) return;   // editando no lugar: não apaga o que se digita
    const foco = focoDe(document.activeElement, m);
    trocarCorpo(m, `<div class="sis-modal-corpo">${fichaHTML(i, true)}<div class="sis-modal-acoes"><button type="button" class="sis-btn secundario" data-com-modal-fechar>Fechar</button></div></div>`);
    let f = null; try { f = foco && m.querySelector(foco); } catch (e) {}
    (f || m.querySelector('[data-com-modal-fechar]')).focus({ preventScroll: true });
  }
  function abrirFichaModal(nome) {
    const i = comItem(nome); if (!i) return false;
    const m = fichaModalEl();
    if (!m.open) m._abriu = document.activeElement;
    comModal = nome; fichaAberta = nome;
    document.querySelectorAll('.sis-kcard[data-com]').forEach((el) => el.classList.toggle('aberto', el.dataset.com === nome));
    if (!m.open) m.showModal();
    pintarFichaModal();
    const b = m.querySelector('[data-com-toque], [data-com-prox], .com-etapa'); if (b) b.focus({ preventScroll: true });
    return true;
  }
  function fichaHTML(i, noModal) {
    const ck = i.checklist || {};
    const box = (v, rot2) => `<span class="${v === 'sim' ? 'ok' : ''}">${v === 'sim' ? '☑' : '☐'} ${rot2}</span>`;
    const pior = (i.alertas || []).some((a) => a.nivel === 'vermelho') ? 'vermelho' : (i.alertas || []).length ? 'amarelo' : 'verde';
    const ev = etapaVista(i);
    const tit = noModal ? `<h3 id="com-modal-t">${esc(i.nome)}</h3>` : `<h3>${esc(i.nome)}</h3>`;
    return `<article class="${noModal ? 'pj-ficha no-modal' : `sis-card pj-cartao pj-ficha${fichaAberta === i.nome ? ' aberta' : ''}`}"${noModal ? '' : ` id="com-${esc(i.nome)}"`} data-ficha="${esc(i.nome)}">
        <header class="pj-cab">${ponto(pior, ROT_PIOR[pior])}${tit}${chip(esc(nomeEtapa(ev)))}${cadMenuB(i)}</header>
        <p class="pj-meta">${esc(i.produto || 'produto não dito')} · ${valorTxt(i)} · prob. ${i.probabilidade ?? '—'}%${i.decisor ? ' · decide: ' + esc(i.decisor) : ''}${i.origem ? ' · ' + esc(i.origem) : ''}</p>
        <p class="pj-meta">dor: ${i.dor ? esc(i.dor) + ' <b>(' + esc(DOR_FONTE[i.dor_fonte] || 'fonte não dita') + ')</b>' : 'não escrita'}${i.oferta_recomendada && i.oferta_recomendada !== i.produto ? ' · recomendado: ' + esc(i.oferta_recomendada) : ''}${i.oferta_gatilho ? ' · troca se: ' + esc(i.oferta_gatilho) : ''}</p>
        ${comProximoHTML(i)}
        ${comToqueHTML(i)}
        ${cadHTML(i, noModal)}
        ${(i.alertas || []).length ? `<div class="pj-tags">${i.alertas.map((a) => chip(esc(a.texto), a.nivel === 'vermelho' ? 'bad' : 'warn')).join('')}</div>` : ''}
        ${['proposta', 'ancoras', 'aceite'].includes(i.etapa) ? `<h4>O que a proposta já diz</h4><div class="pj-cks">${box(ck.jornada, 'jornada do início')}${box(ck.primeiro_valor, 'primeiro resultado com data')}${box(ck.plano, 'esboço do plano')}</div>` : ''}
        ${i.motivo_perda ? `<p class="pj-meta" style="color:var(--fg-2)">perda: ${esc(i.motivo_perda)}</p>` : ''}
        ${comAcaoHTML(i)}
        <details data-k="comercial|${esc(i.nome)}|arquivo${noModal ? '|janela' : ''}"><summary>arquivo (técnico)</summary><div class="arquivos"><code title="clique para copiar">${esc(i.pasta)}/PAINEL.md</code></div></details>
      </article>`;
  }
  const ROT_PIOR = { vermelho: 'alerta vermelho', amarelo: 'alerta amarelo', verde: 'sem alerta' };
  // I24.4: as fichas pela urgência: o pior alerta que pede ato, depois o prazo do próximo passo; fechadas no fim
  const pesoAto = (i) => { const al = (i.alertas || []).filter(ehAto); return al.some((a) => a.nivel === 'vermelho') ? 0 : al.length ? 1 : 2; };
  const fechada = (i) => ['aceite', 'perdido'].includes(etapaVista(i));
  const ordemFichas = (a, b) => fechada(a) - fechada(b) || pesoAto(a) - pesoAto(b) || String(a.proximo_prazo || '9999').localeCompare(String(b.proximo_prazo || '9999')) || String(a.nome).localeCompare(String(b.nome));
  // o arrasto do funil (sis.arrastar, I33): só cartão fora do Aceite se pega; o clique que vem junto do soltar não abre a ficha
  const comArrasto = sis.arrastar({ item: '.sis-kcard[data-com-arrasta]', alvo: '[data-com-etapa]', rolar: '.com-kanban', ignorar: 'a, input, select, textarea, label',
    aoSoltar: (el, col) => moverEtapa(el.dataset.com, col.dataset.comEtapa) });
  function comercialHTML() {
    const c = dados.comercial || { itens: [], resumo: {}, sem_ficha: [] };
    const r = c.resumo || {}, itens = c.itens || [];
    const pior = (i) => (i.alertas || []).some((a) => a.nivel === 'vermelho') ? 'vermelho' : (i.alertas || []).length ? 'amarelo' : 'verde';
    // 16/11/2026 (I09): "O que fazer agora" conta e mostra só o que pede ato; a arrumação da ficha vai para o fim, recolhida
    const todosAl = itens.flatMap((i) => (i.alertas || []).map((a) => Object.assign({ nome: i.nome }, a)));
    const alertas = todosAl.filter(ehAto).sort((a, b) => (a.nivel === b.nivel ? 0 : a.nivel === 'vermelho' ? -1 : 1));
    const arrumarCom = todosAl.filter((a) => !ehAto(a)).map((a) => ({ conta: a.nome, texto: a.texto, ato: a.ato }))
      .concat((c.sem_ficha || []).map((n) => ({ conta: n, texto: 'prospect sem ficha', ato: 'a sessão cria a ficha pelo molde de prospect' })));
    const nSem = (c.sem_ficha || []).length;
    const heroi = `<section class="sis-hero" aria-label="Pipeline">
        <span class="sis-hero-r">Propostas na mesa</span>
        <div class="sis-hero-l"><b class="n">${brl(r.pipeline_ponderado)}</b>${chip('valor pesado pela chance de fechar')}</div>
        <p class="sis-hero-comp"><span>Sem pesar <strong>${brl(r.pipeline_bruto)}</strong></span><span class="sep">·</span><span>Propostas abertas <strong>${brl(r.propostas_valor)}</strong></span></p>
        ${fonteHTML()}
      </section>`;
    const cartoes = [
      kpi({ ic: 'ficha', rot: 'Prospects sem ficha', valor: nSem, estado: nSem ? 'is-warn' : '', chip: nSem ? chip('criar a ficha', 'warn ponto') : '' }),
      kpi({ ic: 'alerta', rot: 'Alertas vermelhos', valor: r.alertas_vermelhos ?? 0, estado: r.alertas_vermelhos ? 'is-bad' : '', chip: r.alertas_vermelhos ? chip('pedem ato', 'bad ponto') : '' }),
      kpi({ ic: 'proposta', rot: 'Propostas abertas', valor: r.propostas_abertas ?? 0, sub: r.propostas_valor ? brl(r.propostas_valor) : '' }),
      kpi({ ic: 'vivos', rot: 'Vivos no funil', valor: r.vivos ?? 0, sub: r.sem_valor ? `${r.sem_valor} sem valor` : '' }),
    ].join('');
    const fazer = `<section class="sis-card g7">${cabCard('O que fazer agora', chip(`<span class="n">${alertas.length}</span>`, alertas.some((a) => a.nivel === 'vermelho') ? 'bad' : alertas.length ? 'warn' : ''))}${alertas.length ? `<ul class="sis-alertas pj-rolar">${alertas.map((a) => `<li class="sis-alerta${a.nivel === 'vermelho' ? ' bad' : ''}"><a class="pj-al" href="#comercial" data-abrir-ficha="${esc(a.nome)}"><strong>${esc(a.nome)}</strong> · ${esc(a.texto)}${a.ato ? `<small class="ato">${esc(a.ato)}</small>` : ''}</a></li>`).join('')}</ul>` : vazio('Nenhum alerta pedindo ato agora.')}</section>`;
    // previsão (3.14 simples): ponderado pelo mês do próximo passo
    const porMes = {};
    itens.filter((i) => !['aceite', 'perdido'].includes(i.etapa) && i.ponderado != null).forEach((i) => { const m = (i.proximo_prazo || i.validade || '').slice(0, 7) || 'sem data'; porMes[m] = (porMes[m] || 0) + i.ponderado; });
    const meses = Object.keys(porMes).sort();
    const rotMes = (m) => (m === 'sem data' ? 'sem data' : `${MES[+m.slice(5, 7) - 1]}/${m.slice(2, 4)}`);
    const mesHoje = hoje().slice(0, 7);
    let ativoP = meses.indexOf(prevAtivo); if (ativoP < 0) ativoP = meses.indexOf(mesHoje);
    const prevV = ativoP >= 0 ? `<div class="pj-v"><span class="sis-card-v" id="prev-v">${brl(porMes[meses[ativoP]])}</span><small id="prev-m">em ${rotMes(meses[ativoP])}</small></div>` : '';
    const prev = `<section class="sis-card g5 pj-prev">${cabCard('Previsão')}${meses.length ? prevV + `<div data-montar="prev"></div><p class="sis-card-sub">ponderado pelo mês do próximo passo · n pequeno: leitura, não promessa</p>` : vazio('Nenhuma ficha com valor ainda.', 'A previsão aparece quando o valor entra na ficha.')}</section>`;
    if (meses.length) montar.push(() => {
      document.querySelector('[data-montar="prev"]')?.replaceWith(sis.barras(meses.map((m) => ({ rot: rotMes(m), valor: porMes[m], txt: brl(porMes[m]), aria: `${rotMes(m)}: ${brl(porMes[m])} ponderado` })),
        { ativo: ativoP, trilho: 110, onClick: (i) => { prevAtivo = meses[i]; document.querySelectorAll('.pj-prev .sis-barra').forEach((b, j) => b.setAttribute('aria-pressed', String(j === i))); const v = $('#prev-v'), mm = $('#prev-m'); if (v) v.textContent = brl(porMes[meses[i]]); if (mm) mm.textContent = 'em ' + rotMes(meses[i]); } }));
    });
    // funil (3.12, I24): kanban de seis colunas que se arrasta; o cartão abre a ficha numa janela
    const card = (i) => {
      const ev = etapaVista(i), a = acoesOk ? ultimaAcao(alvoCom(i)) : null, mexe = acoesOk && i.etapa !== 'aceite';
      const salvando = a && !a.erro && !a.aplicado_em && (a.acao === 'etapa' || a.acao === 'aceite');
      return `<button type="button" class="sis-kcard${fichaAberta === i.nome ? ' aberto' : ''}" data-com="${esc(i.nome)}"${mexe ? ' data-com-arrasta' : ''} aria-label="${esc(i.nome)}, ${esc(nomeEtapa(ev))}. Abrir a ficha${mexe ? '; Alt e as setas mudam a etapa' : ''}"><b>${ponto(pior(i), ROT_PIOR[pior(i)])}<span>${esc(i.nome)}</span></b><small>${esc(i.produto || 'produto não dito')} · ${valorTxt(i)}${i.dor_fonte ? ' · dor: ' + esc(DOR_FONTE[i.dor_fonte] || 'fonte não dita') : ''}</small><small>${esc(ultimaConversa(i))}${i.validade ? ' · vale até ' + dataBR(i.validade) : ''}</small>${cadChip(i)}${salvando ? '<small class="com-salvando">salvando (até 2 min)</small>' : a && a.erro && (a.acao === 'etapa' || a.acao === 'aceite') ? '<small class="com-erro">não salvou a etapa</small>' : ''}</button>`;
    };
    const funil = `<section class="sis-card">${cabCard('Funil', '<span class="sis-card-sub solta">arraste o cartão para mudar a etapa · o clique abre a ficha</span>')}<div class="sis-kanban com-kanban" data-etapas="comercial" aria-label="Etapas do funil">${ETAPAS_COM.map(([k, nome]) => { const aqui = itens.filter((i) => etapaVista(i) === k).sort(ordemFichas); return `<div class="sis-col" data-com-etapa="${k}"><div class="sis-col-h"><span>${nome}</span>${chip(`<span class="n">${aqui.length}</span>`)}</div>${aqui.length ? aqui.map(card).join('') : '<div class="sis-vazio-col">nenhum</div>'}</div>`; }).join('')}</div></section>`;
    const fichas = itens.slice().sort(ordemFichas).map((i) => fichaHTML(i, false)).join('');
    return `${heroi}
      <div class="pj-grid">${cartoes}</div>
      <div class="pj-grid">${fazer}${prev}</div>
      ${cadSecaoHTML(itens)}
      ${funil}
      <h2 class="pj-h">Fichas ${chip(`<span class="n">${itens.length}</span>`)} <span class="sis-card-sub solta">a mais urgente primeiro</span></h2>
      <div class="pj-cartoes">${fichas}</div>

      ${(c.necessidades_sem_produto || []).length ? `<section class="sis-card">${cabCard('Necessidade recorrente sem produto', chip(`<span class="n">${c.necessidades_sem_produto.length}</span>`))}<p class="pj-meta" style="font-size:var(--t-small)">${c.necessidades_sem_produto.map((n) => esc(n.dor) + ' (' + n.fichas.map(esc).join(', ') + ')').join(' · ')} — abrir proposta de produto pela decisão de oferta</p></section>` : ''}
      ${arrumacaoHTML(arrumarCom, 'comercial|arrumacao')}`;
  }

  // ── FOLLOW-UP (16/11/2026 · 60-planos/comercial-sdr-2026-11-16/PLANO-SDR-FOLLOWUP.md, lote 5: S23 a S27) ─────────────────────
  // O estado vem do repo (comercial.itens[].cadencia e comercial.sdr, calculados pelo sdr_regras.py, sem texto de mensagem). O texto
  // pronto vem do espelho da fila (mensagens_fila, origem sdr:<pasta>:<toque>), o mesmo da tela Mensagens, e o Enviar é o
  // escolher_mensagem de sempre (com o número da cadência: a instância vai nula). Os gestos vão ao registrar_acao
  // (024-acao-cadencia.sql): alvo prospect, conta = o nome, ref = a pasta com sufixo (#cadencia:<valor>, #sdr:<valor>, #proposta,
  // #nao_contatar, #fato), e a VPS aplica na ficha (acoes_do_painel.py). Nada aqui manda mensagem: o que sai, sai pela fila do
  // mensageiro, com o clique do operador sobre aquele texto.
  let cadBanco = true;                 // o banco antes do 024 recusa (23514): o bloco some nesta sessão, com a frase
  const cadForm = {}, cadTel = {};     // o que se escolheu antes de ligar e o número digitado, por ficha (sobrevive à repintura)
  const NATUREZA = { retomada: 'retomada', valor: 'uma observação de valor', prova: 'prova nova', encerramento: 'encerramento', pendencia: 'o que falta',
    pedido_minimo: 'o pedido mínimo', pergunta: 'pergunta honesta', objecao: 'responde a objeção', validade: 'a validade da proposta' };
  const TRILHAS_CAD = [['retomada', 'Retomada'], ['retomada_curta', 'Retomada curta'], ['pendencia', 'Pendência'], ['proposta', 'Proposta']];
  const CANAIS_CAD = [['pessoal', 'Meu número'], ['automacao', 'Número da Continuum'], ['manual', 'À mão, por você']];
  const CANAL_TXT = { pessoal: 'pelo seu número', automacao: 'pelo número da Continuum', manual: 'à mão, por você' };
  const AVISO_CANAL = {
    pessoal: 'Sai do seu WhatsApp, por uma conexão que não é a oficial: até 5 por dia, só para quem já falou com você nesse número, em horário comercial. O risco é baixo, não é zero; à mão, é zero.',
    automacao: 'Sai em terceira pessoa, e a primeira diz que é o seu assistente. Se ela nunca falou com o número da Continuum, a primeira não sai sozinha: contato de número desconhecido é o pior caso para resposta e para denúncia.',
    manual: 'O texto chega pronto e você envia pelo seu WhatsApp. Nada sai sozinho.' };
  const DIA_LONGO = ['domingo', 'segunda', 'terça', 'quarta', 'quinta', 'sexta', 'sábado'];
  const baseFicha = (i) => String(i.pasta || '').split('/').pop();
  const toqueDe = (o) => (String(o || '').match(/^sdr:[^:]+:(.+)$/) || [])[1] || undefined;
  const naturezaTxt = (n) => NATUREZA[n] || (n ? String(n).replace(/_/g, ' ') : '');
  const proxN = (c) => `mensagem ${Math.min((c.toque || 0) + 1, c.total || 1)} de ${c.total || '?'}`;
  const ehTelefone = (s) => /n[uú]mero de whatsapp/i.test(s);
  // "AAAA-MM-DD HH:MM" → "quinta 19/11, 9h40" (hoje e amanhã pelo nome); curto: "qui"
  function quandoCad(s, curto) {
    if (!s) return '';
    const [d, h = ''] = String(s).split(' '), dd = diasAte(d), wd = new Date(d + 'T12:00:00').getDay();
    const dia = dd === 0 ? 'hoje' : dd === 1 ? 'amanhã' : curto ? diaSemana[wd] : `${DIA_LONGO[wd]} ${dataBR(d)}`;
    if (curto || !h) return dia;
    const [hh, mm] = h.split(':');
    return `${dia}, ${+hh}h${mm && mm !== '00' ? mm : ''}`;
  }
  // o texto pronto: o item da fila esperando o ok, pela origem exata; senão, qualquer um desta ficha
  function msgCad(i) {
    if (!msgOk || !i) return null;
    const pre = 'sdr:' + baseFicha(i) + ':', c = i.cadencia || {};
    const vivas = mensagens.filter((m) => ['aguardando', 'manual'].includes(m.estado) && String(m.origem || '').startsWith(pre));
    return vivas.find((m) => m.origem === c.origem_fila) || vivas[0] || null;
  }
  // S33, S34: o rascunho de resposta ou de retorno desta ficha (origem sdr-resposta:<pasta>), esperando o ok ou à mão
  const msgResp = (i) => (msgOk && i ? mensagens.find((m) => ['aguardando', 'manual'].includes(m.estado) && m.origem === 'sdr-resposta:' + baseFicha(i)) : null) || null;
  const ehMao = (m) => !!m && m.estado === 'manual';
  // o estado da tela: ligada com texto na fila já é "pronta" (o espelho da fila chega antes do repo)
  const estadoCad = (i) => { const c = i && i.cadencia; return !c ? null : c.estado === 'ligada' && msgCad(i) ? 'pronta' : c.estado; };
  // pode ligar: o que o repo diz, ou só falta o número dela e ele foi digitado
  const podeLigar = (i) => { const c = i.cadencia || {}; return !!c.pode_ativar || ((c.falta || []).length > 0 && c.falta.every(ehTelefone) && (cadTel[i.nome] || '').replace(/\D/g, '').length >= 10); };
  // o número dela para o link do WhatsApp: o destino de um item da fila desta ficha, ou a conversa de "quem espera resposta"
  function waCad(i, texto) {
    const pre = 'sdr:' + baseFicha(i) + ':';
    const m = msgOk ? mensagens.find((x) => String(x.origem || '').startsWith(pre) && /@s\.whatsapp\.net$/.test(x.para || '')) : null;
    const s = (dados.sem_resposta || []).find((x) => (x.pasta === i.pasta || x.quem === i.nome) && /@s\.whatsapp\.net$/.test(x.chat || ''));
    const num = String((m && m.para) || (s && s.chat) || '').split('@')[0].replace(/\D/g, '');
    return num || texto != null ? `https://wa.me/${num}${texto != null ? '?text=' + encodeURIComponent(texto) : ''}` : '';
  }
  // a ação mais recente do follow-up sobre a ficha (cada gesto tem o seu ref; a mais nova vem primeiro)
  const ultimaCad = (i) => acoes.find((a) => a.alvo === 'prospect' && a.conta === i.nome && String(a.ref || '').startsWith(i.pasta + '#') && /#(cadencia|sdr|proposta|nao_contatar|fato|conversa)/.test(a.ref));
  const ROT_CAD = { 'cadencia:ligar': 'Ligar o follow-up', 'cadencia:desligar': 'Desligar o follow-up', 'cadencia:pausar': 'Pausar', 'cadencia:retomar': 'Retomar',
    'cadencia:config': 'A mudança no follow-up', 'sdr:adiar': 'Adiar a mensagem', 'sdr:pular': 'Pular a mensagem', 'sdr:reescrever': 'Reescrever a mensagem',
    'sdr:agora': 'Enviar agora', 'sdr:enviei': 'Já enviei', 'sdr:responder': 'Rascunhar a resposta', 'cadencia:roteiro': 'Aprovar o roteiro', proposta: 'Preparar a proposta',
    nao_contatar: 'Não contatar', fato: 'O fato', conversa: 'A conversa' };
  const rotCad = (a) => (String(a.ref).split('#')[1] === 'conversa' ? (/"conversa"\s*:\s*"devolver"/.test(a.nota || '') ? 'Devolver ao agente' : 'Assumir conversa') : ROT_CAD[String(a.ref).split('#')[1]]) || 'O follow-up';
  // ── 21/11/2026 · quem está com a conversa: «Assumir conversa» e «Devolver ao agente» ────────────────────────────────────────
  // regra do operador: a conversa passa ao follow-up sozinha; quem está com ela fica à vista, e ele assume ou devolve na linha. O estado vem do repo
  // (comercial.itens[].cadencia.conversa = { com: operador|agente, desde, por, agente: atendente|followup, mao }, do sdr_regras.estado).
  // Assumir: o gesto vai à fila de ações como os outros (cadencia · config · { conversa: 'assumir' }; a VPS grava na ficha em
  // até 2 min) E ao caminho rápido (POST /wa/conversa do agente-publico, com a sessão do Supabase): o mensageiro deixa de
  // enviar o que é automático para aquela conversa na hora. Devolver vai só pela fila (não tem pressa); se a última palavra é
  // dela, o primeiro clique arma e o segundo confirma. Nada aqui manda mensagem.
  const CV_API = window.WA_API_STUB_URL || 'https://agente.continuumsystems.com.br/wa';
  const convDe = (i) => (i && i.cadencia && i.cadencia.conversa) || {};
  const comOperador = (i) => convDe(i).com === 'operador';
  const temAgente = (i) => { const c = i.cadencia || {}; return ['ligada', 'pronta', 'pausada', 'atendimento', 'respondeu'].includes(estadoCad(i)) || !!c.acompanhada; };
  const delaPorUltimo = (i) => ((i.cadencia || {}).viva || {}).estado === 'vez_nossa';
  const agenteTxt = (i) => (convDe(i).agente === 'atendente' ? 'o assistente (atendimento)' : 'o follow-up');
  async function convRapido(i) {
    try {
      const { data: { session } } = await sb.auth.getSession();
      if (!session) return { ok: false, erro: 'sem sessão' };
      const r = await fetch(CV_API + '/conversa', { method: 'POST', cache: 'no-store', credentials: 'omit', referrerPolicy: 'no-referrer',
        headers: { Authorization: 'Bearer ' + session.access_token, 'Content-Type': 'application/json' }, body: JSON.stringify({ pasta: baseFicha(i), acao: 'assumir' }) });
      const j = await r.json().catch(() => ({}));
      return r.ok ? { ok: true, desde: j.desde } : { ok: false, erro: j.erro || 'respondeu ' + r.status };
    } catch (e) { return { ok: false, erro: 'sem rede' }; }
  }
  async function convAssumir(i) {
    const rapido = convRapido(i);                    // o freio na hora, em paralelo com o registro
    const r = await cadAcao(i, 'cadencia', 'config', { conversa: 'assumir' }, 'conversa', `Conversa com ${i.nome} assumida: o agente cala. A ficha mostra em até 2 min.`);
    const f = await rapido;
    if (r && !f.ok) sis.toast(`Conversa com ${i.nome}: o freio imediato não respondeu (${f.erro}). O agente para em até 2 min, pela fila.`, { ms: 9000 });
    if (!r && f.ok) sis.toast(`O agente já parou na conversa com ${i.nome}, mas o registro na ficha não salvou. Clique de novo.`, { ms: 9000 });
  }
  function convDevolver(i, b) {
    if (delaPorUltimo(i) && !b.dataset.armado) { armar(b, 'Confirmar: ela escreveu por último', b.dataset.volta || b.textContent, { ms: 8000 }); return; }
    const conf = delaPorUltimo(i);
    desarmar(b);
    cadAcao(i, 'cadencia', 'config', conf ? { conversa: 'devolver', confirmado: true } : { conversa: 'devolver' }, 'conversa',
      `Conversa com ${i.nome} devolvida ao agente${conf ? ': ele escreve a resposta para o seu ok' : ''}. A ficha mostra o próximo passo em até 2 min.`);
  }
  // a linha «Conversa» do bloco Follow-up e os botões das linhas de conversa
  const btAssumir = (i, cls = 'secundario') => `<button type="button" class="sis-btn ${cls}" data-cad-assumir="${esc(i.nome)}">Assumir conversa</button>`;
  const btDevolver = (i, cls = 'primario', rot = 'Devolver ao agente') => `<button type="button" class="sis-btn ${cls}" data-cad-devolver="${esc(i.nome)}" data-volta="${esc(rot)}">${esc(rot)}</button>`;
  function convHTML(i) {
    const c = i.cadencia || {}, cv = convDe(i);
    if (!acoesOk || !cadBanco || fechada(i) || !c.conversa) return '';
    if (comOperador(i)) {
      const quando = cv.desde ? quandoCad(cv.desde) : '';
      return `<div class="cad-conv com-operador"><p class="cad-linha"><b>Com você${quando ? ' desde ' + esc(quando) : ''}</b>${cv.por ? ' · ' + esc(cv.por) : ''}</p>
        <p class="pj-meta">O assistente e o follow-up desta conversa estão calados. ${delaPorUltimo(i) ? 'Ela escreveu por último: devolver pede a sua confirmação, e o agente escreve a resposta para o seu ok.' : 'Devolver religa o agente e recalcula a próxima mensagem; a hora aparece aqui.'}</p>
        <div class="cad-acoes">${btDevolver(i)}</div></div>`;
    }
    if (!temAgente(i)) return '';
    if (cv.mao) return `<div class="cad-conv mao"><p class="cad-linha"><b>Você respondeu à mão.</b> ${cv.agente === 'atendente' ? 'O assistente segue na conversa.' : 'O agente parou e espera você.'}</p>
      <div class="cad-acoes">${btAssumir(i, 'primario')}${btDevolver(i, 'secundario')}</div><p class="pj-meta">Assumir: o agente cala até você devolver. Devolver: ${agenteTxt(i)} volta e a próxima mensagem é recalculada.</p></div>`;
    return `<div class="cad-conv"><p class="cad-linha">Conversa com <b>${esc(agenteTxt(i))}</b>.</p><div class="cad-acoes">${btAssumir(i)}</div>
      <p class="pj-meta">Assumir: o assistente e o follow-up desta conversa param na hora, e a ficha mostra desde quando ela está com você.</p></div>`;
  }
  const limpaCad = (s) => String(s || '').replace(/\s*\([^)]*\b(S\d{2}|plano)\b[^)]*\)/gi, '').trim();   // a recusa da VPS vem em frase; sem a referência ao plano
  function estadoCadHTML(i) {
    const a = acoesOk ? ultimaCad(i) : null;
    if (!a || (a.aplicado_em && !(Date.parse(a.criado_em) > (geradoMs() || 0)))) return '';
    if (a.erro) return `<p class="acao-estado erro cad-est" role="status">${esc(rotCad(a))}: não foi. ${esc(limpaCad(a.erro))}</p>`;
    return `<p class="acao-estado cad-est" role="status">${a.aplicado_em ? `✓ ${esc(rotCad(a))} · salvo` : `${esc(rotCad(a))} · salvando (até 2 min) <button type="button" data-desfazer-acao="${a.id}">desfazer</button>`}</p>`;
  }
  // um gesto = uma chamada; o 23514 (banco antes do 024) esconde o bloco nesta sessão e diz por quê
  async function cadAcao(i, acao, valor, nota, qual, fala) {
    if (!acoesOk || !cadBanco) return null;
    const x = alvoCom(i, qual), bs = () => document.querySelectorAll(`.cad[data-cad="${CSS.escape(i.nome)}"] button`);
    bs().forEach((b) => { b.disabled = true; });
    let r;
    try { r = await sb.rpc('registrar_acao', { p_alvo: 'prospect', p_conta: i.nome, p_ref: x.ref, p_prazo: null, p_acao: acao, p_valor: valor == null ? null : valor, p_nota: nota == null ? null : typeof nota === 'string' ? nota : JSON.stringify(nota) }); } catch (e) { r = { error: e }; }
    if (r.error || !r.data) {
      if (recusaReabrir(r.error)) { cadBanco = false; desenhar(); pintarFichaModal({ forcar: true }); sis.toast('O follow-up pela tela ainda não está ligado no banco.', { ms: 8000 }); return null; }
      bs().forEach((b) => { b.disabled = false; });
      sis.toast('Não salvou: ' + motivoErro(r.error) + '. Tente de novo.', { ms: 7000 });
      return null;
    }
    aposAcao(x.k, r.data, acao, valor, fala);
    pintarFichaModal({ forcar: true });
    return r.data;
  }
  // S24: o chip do cartão do funil
  function cadChip(i) {
    const c = i.cadencia, st = estadoCad(i);
    if (!c || !st || st === 'desligada') return '';
    const t = { pronta: ['mensagem pronta', 'warn'], respondeu: ['respondeu', 'ok'], pausada: ['pausado', ''], terminada: ['follow-up terminou', ''], nao_contatar: ['não contatar', 'bad'],
      atendimento: ['com o assistente', ''], assumida: ['com você' + (convDe(i).desde ? ' desde ' + quandoCad(convDe(i).desde, true) : ''), 'warn'],
      ligada: [`follow-up ${Math.min((c.toque || 0) + 1, c.total || 1)}/${c.total || '?'}${c.proximo ? ' · ' + quandoCad(c.proximo, true) : ''}`, ''] }[st];
    return t ? `<small class="cad-chip">${chip(esc(t[0]), t[1])}</small>` : '';
  }
  // S27: o menu ⋯ da ficha (Preparar proposta…, Não contatar mais)
  let cadMenuAberto = null;
  const cadMenuB = (i) => (!acoesOk || !cadBanco || fechada(i) ? '' : `<span class="cad-menu-w"><button type="button" class="cad-menu-b" data-cad-menu="${esc(i.nome)}" aria-haspopup="menu" aria-expanded="false" aria-label="Mais ações para ${esc(i.nome)}">⋯</button></span>`);
  function abrirCadMenu(b) {
    fecharCadMenu();
    const i = comItem(b.dataset.cadMenu); if (!i) return;
    const nc = i.cadencia && i.cadencia.estado === 'nao_contatar';
    const m = document.createElement('div');
    m.className = 'pj-fase-menu cad-menu'; m.setAttribute('role', 'menu'); m.setAttribute('aria-label', 'Mais ações');
    m.innerHTML = `<button type="button" role="menuitem" data-cad-proposta="${esc(i.nome)}">Preparar proposta…</button>`
      + `<button type="button" role="menuitem" data-cad-naocont="${esc(i.nome)}" data-valor="${nc ? 'nao' : 'sim'}">${nc ? 'Voltar a poder contatar…' : 'Não contatar mais…'}</button>`;
    b.parentElement.appendChild(m); b.setAttribute('aria-expanded', 'true');
    cadMenuAberto = { b, m };
    m.querySelector('button').focus();
  }
  function fecharCadMenu(foco) {
    if (!cadMenuAberto) return;
    const { b, m } = cadMenuAberto; cadMenuAberto = null;
    m.remove(); b.setAttribute('aria-expanded', 'false');
    if (foco && document.contains(b)) b.focus();
  }
  // Adiar ▾: +1 dia, +3 dias ou a data (a partir do dia em que a mensagem ia sair)
  function adiarHTML(i) {
    const c = i.cadencia || {}, base = String(c.proximo || '').slice(0, 10), b0 = base && base > hoje() ? base : hoje(), n = esc(i.nome);
    return `<details class="cad-adiar"><summary class="sis-btn secundario">Adiar</summary><div class="cad-adiar-m" role="group" aria-label="Adiar a mensagem de ${n}">
      <button type="button" class="sis-btn fantasma" data-cad-adiar="${n}" data-data="${sis.soma(b0, 1)}">+1 dia</button><button type="button" class="sis-btn fantasma" data-cad-adiar="${n}" data-data="${sis.soma(b0, 3)}">+3 dias</button>
      <input type="date" class="sis-input cad-adiar-d" value="${sis.soma(b0, 7)}" min="${hoje()}" aria-label="Adiar para a data"><button type="button" class="sis-btn secundario" data-cad-adiar="${n}" data-data="">Adiar para a data</button></div></details>`;
  }
  // o roteiro inteiro (modo roteiro, S22; lote 5): ler todas as mensagens e aprovar de uma vez, com o segundo clique. O texto vem
  // do repo (comercial.itens[].cadencia.roteiro, lido do CADENCIA.md), porque ainda não está na fila
  function rotHTML(i) {
    const c = i.cadencia || {}, r = c.roteiro, n = esc(i.nome);
    if (!r) return '<p class="pj-meta">O roteiro inteiro é escrito na próxima rodada e aparece aqui, para você ler e aprovar de uma vez.</p>';
    const ts = r.toques || [], faltam = ts.filter((t) => !t.enviado).length;
    const quando = (s) => s ? `${dataBR(s.slice(0, 10))}${s.length > 10 ? ', ' + s.slice(11, 16) : ''}` : '';
    const lista = `<ol class="cad-rot-l">${ts.map((t) => `<li${t.enviado ? ' class="feito"' : ''}><div class="cad-rot-c"><b>mensagem ${t.n || '?'} de ${t.total || ts.length}</b>${t.natureza ? ' · ' + esc(naturezaTxt(t.natureza)) : ''}${t.previsto ? ' · ' + esc(t.previsto) : ''}${t.enviado ? ' ' + chip('enviada', 'ok') : ''}</div><div class="pj-texto cad-texto">${esc(t.texto)}</div></li>`).join('')}</ol>`;
    const fim = r.aprovado
      ? `<p class="rec-nota ok" role="status">✓ Aprovado em ${esc(quando(r.aprovado))}. Cada mensagem sai na sua data se o texto, a ficha e a conversa não mudarem; duas horas antes chega o aviso no seu WhatsApp, e um «não» segura.</p>`
      : `<div class="cad-acoes"><button type="button" class="sis-btn primario" data-cad-roteiro="${n}" data-volta="Aprovar o roteiro">Aprovar o roteiro</button></div><p class="pj-meta">Aprovar vale para as ${faltam} ${faltam === 1 ? 'mensagem' : 'mensagens'} como estão, cada uma na sua data. Se a conversa andar, ou a ficha ou o texto mudar, a mensagem volta para o seu ok.</p>`;
    return `<details class="cad-rot-d" data-k="comercial|${n}|rot"${r.aprovado ? '' : ' open'}><summary>o roteiro${r.proposto ? ' de ' + esc(quando(r.proposto).split(',')[0]) : ''} (${ts.length} ${ts.length === 1 ? 'mensagem' : 'mensagens'})</summary>${lista}${fim}</details>`;
  }
  // S33, S34: o rascunho de resposta (ela respondeu) ou de retorno atrasado (ela espera há 3 dias ou mais). Pedido por clique; quem
  // escreve é a rodada na VPS (sdr_resposta.py), e o texto chega à fila esperando o seu ok, como as mensagens do follow-up
  function respHTML(i, tipo) {
    const r = msgResp(i), p = (i.cadencia || {}).resposta, n = esc(i.nome), rot = tipo === 'retorno' ? 'do retorno' : 'da resposta';
    if (r) {
      const e = msgEscolhas[r.id], pend = e && !e.processado_em && !e.erro;
      return `<div class="cad-resp"><b class="cad-t">Rascunho ${rot}</b><div class="pj-texto cad-texto">${esc(r.texto)}</div>`
        + (ehMao(r) ? `<div class="cad-acoes"><a class="sis-btn primario" href="${esc(waCad(i, r.texto))}" target="_blank" rel="noopener">Abrir no WhatsApp</a></div><p class="pj-meta">À mão: abra no WhatsApp e mande do seu número.</p>`
          : pend ? `<p class="rec-nota ok" role="status">✓ ${e.acao === 'descartar' ? 'descartado' : 'aprovado'} · sai pela fila. <button type="button" data-msg-desfazer="${esc(r.id)}">Desfazer</button></p>`
          : `<textarea class="msg-campo sis-input baixo" data-msg-campo="${esc(r.id)}" rows="2" maxlength="4000" aria-label="Ajuste ou texto seu" placeholder="ajuste ou texto seu (opcional)">${esc(msgRascunho[r.id] || '')}</textarea><div class="cad-acoes"><button type="button" class="sis-btn primario" data-msg-enviar="${esc(r.id)}">Enviar</button></div>`) + '</div>';
    }
    if (p && ['pedido', 'na_fila'].includes(p.estado)) return `<p class="pj-meta cad-resp">Rascunho ${rot} pedido: chega aqui para o seu ok em alguns minutos.</p>`;
    const fala = p && p.estado === 'falta_fato' ? '<p class="pj-meta">O rascunho anterior parou num fato que falta: veja o registro da ficha.</p>' : '';
    return `<div class="cad-acoes cad-resp"><button type="button" class="sis-btn secundario" data-cad-resp="${n}" data-tipo="${tipo}">${tipo === 'retorno' ? 'Rascunhar o retorno' : 'Rascunhar resposta'}</button></div>${fala}`;
  }
  function abrirRascunho(i, tipo) {
    let m = document.getElementById('cad-resp');
    if (!m) {
      m = document.createElement('dialog');
      m.id = 'cad-resp'; m.className = 'sis-modal'; m.setAttribute('aria-labelledby', 'cad-resp-t');
      m.innerHTML = `<form class="sis-modal-corpo" method="dialog" novalidate><h3 id="cad-resp-t"></h3><p class="sis-modal-sub" id="cad-resp-s"></p>
        <div id="cad-resp-fatos"><label class="sis-campo"><span>A falha real do nosso lado</span><input id="cad-resp-falha" class="sis-input" maxlength="300" autocomplete="off" placeholder="o que travou; ou: nenhuma"></label>
        <label class="sis-campo"><span>O mini bônus</span><input id="cad-resp-bonus" class="sis-input" maxlength="300" autocomplete="off" placeholder="uma arte, um recurso que a casa já tem; ou: nenhum"></label></div>
        <label class="sis-campo"><span>O que você quer dizer (opcional)</span><textarea id="cad-resp-ped" class="sis-input baixo" rows="2" maxlength="600" placeholder="o ponto que a resposta tem de tocar"></textarea></label>
        <p class="sis-modal-sub">Nada é enviado. O rascunho chega para o seu ok, como as mensagens do follow-up.</p><p class="sis-modal-msg" id="cad-resp-m" role="status"></p>
        <div class="sis-modal-acoes"><button type="button" class="sis-btn secundario" id="cad-resp-nao">Cancelar</button><button type="submit" class="sis-btn primario" id="cad-resp-ok">Pedir o rascunho</button></div></form>`;
      document.body.appendChild(m);
      m.querySelector('#cad-resp-nao').addEventListener('click', () => m.close());
      m.querySelector('form').addEventListener('submit', async (ev) => {
        ev.preventDefault();
        const it = comItem(m.dataset.nome), tp = m.dataset.tipo, ok = m.querySelector('#cad-resp-ok'), msg = m.querySelector('#cad-resp-m');
        if (!it || ok.disabled) return;
        const v = (s) => m.querySelector(s).value.replace(/\s+/g, ' ').trim(), o = { tipo: tp, pedido: v('#cad-resp-ped') || undefined };
        if (tp === 'retorno') {
          o.falha = v('#cad-resp-falha'); o.bonus = v('#cad-resp-bonus');
          if (!o.falha || !o.bonus) { msg.textContent = 'Escreva a falha real e o mini bônus ("nenhuma" e "nenhum" valem).'; return; }
          if (/r\$|\bdesconto|\d+\s*%|\bgr[aá]tis\b/i.test(o.bonus)) { msg.textContent = 'O mini bônus não é dinheiro nem desconto: isso é decisão sua, fora do rascunho.'; return; }
        }
        ok.disabled = true;
        const r = await cadAcao(it, 'toque', 'responder', o, 'sdr:responder', `Rascunho de ${tp === 'retorno' ? 'retorno' : 'resposta'} para ${it.nome} pedido. Chega para o seu ok em alguns minutos; nada foi enviado.`);
        ok.disabled = false;
        if (r) m.close(); else msg.textContent = cadBanco ? 'Não salvou. Tente de novo.' : 'O follow-up pela tela ainda não está ligado no banco.';
      });
      m.addEventListener('close', () => { const q = m._abriu; m._abriu = null; if (q && document.contains(q)) q.focus(); });
    }
    m.dataset.nome = i.nome; m.dataset.tipo = tipo; m._abriu = document.activeElement;
    m.querySelector('#cad-resp-t').textContent = (tipo === 'retorno' ? 'Rascunhar o retorno para ' : 'Rascunhar resposta para ') + i.nome;
    m.querySelector('#cad-resp-s').textContent = tipo === 'retorno' ? 'Ela espera a sua resposta há dias. O rascunho reconhece o atraso; a falha real e o bônus só você sabe, e vão ao registro da ficha.' : 'Ela respondeu. O rascunho responde ao que ela disse por último, com um próximo passo.';
    m.querySelector('#cad-resp-fatos').hidden = tipo !== 'retorno';
    ['#cad-resp-falha', '#cad-resp-bonus', '#cad-resp-ped'].forEach((s) => { m.querySelector(s).value = ''; });
    m.querySelector('#cad-resp-m').textContent = '';
    if (!m.open) m.showModal();
    m.querySelector(tipo === 'retorno' ? '#cad-resp-falha' : '#cad-resp-ped').focus();
  }
  // S23: o bloco Follow-up da ficha
  function cadHTML(i, noModal) {
    const c = i.cadencia;
    if (!c || !acoesOk || (fechada(i) && c.estado === 'desligada')) return '';
    const n = esc(i.nome);
    if (!cadBanco) return `<section class="cad" data-cad="${n}" aria-label="Follow-up"><b class="cad-t">Follow-up</b><div class="pj-meta">${naoLigado('O follow-up pela tela', '024-acao-cadencia.sql')}</div></section>`;
    const st = estadoCad(i), m = st === 'pronta' ? msgCad(i) : null, f = cadForm[i.nome] || {};
    const trilha = f.trilha || c.trilha || 'retomada', canal = f.canal || c.canal || 'pessoal', modo = f.modo || c.modo || 'ok';
    const viva = ['desligada', 'ligada', 'pronta', 'pausada', 'atendimento'].includes(st);
    const pode = st !== 'desligada' || podeLigar(i);
    const rotSw = st === 'desligada' ? 'Desligado' : st === 'pausada' ? 'Pausado' : st === 'atendimento' ? 'Em atendimento' : 'Ligado';
    const cab = viva ? `<button type="button" class="cad-sw" role="switch" aria-checked="${st !== 'desligada'}" data-cad-sw="${n}"${pode ? '' : ' aria-disabled="true"'} aria-label="Follow-up de ${n}: ${rotSw.toLowerCase()}. ${st === 'desligada' ? 'Ligar' : 'Desligar'}"><i aria-hidden="true"></i><span>${rotSw}</span></button>`
      : chip({ respondeu: 'respondeu', terminada: 'terminou', nao_contatar: 'não contatar', assumida: 'com você' }[st] || esc(st), { respondeu: 'ok', nao_contatar: 'bad', assumida: 'warn' }[st] || '');
    const sel = (cls, lista, v, rot) => `<label class="sis-campo cad-campo"><span>${rot}</span><select class="sis-input" data-cad-campo="${cls}" data-cad="${n}">${lista.map(([k, r]) => `<option value="${k}"${k === v ? ' selected' : ''}>${r}${cls === 'trilha' && k === c.trilha && c.total ? ` · ${c.total} mensagens` : ''}</option>`).join('')}</select></label>`;
    const nome = 'cad-modo-' + baseFicha(i).replace(/\W+/g, '-') + (noModal ? '-j' : '');
    const config = viva ? `<div class="cad-par">${sel('trilha', TRILHAS_CAD, trilha, 'Trilha')}${sel('canal', CANAIS_CAD, canal, 'Número')}</div>
      <p class="cad-aviso" data-cad-aviso>${esc(AVISO_CANAL[canal] || '')}</p>
      <div class="cad-modo" role="radiogroup" aria-label="Como sai">${[['ok', 'Com meu ok em cada mensagem'], ['roteiro', 'Roteiro aprovado de uma vez']].map(([k, r]) => `<label><input type="radio" name="${nome}" value="${k}" data-cad-modo="${n}"${k === modo ? ' checked' : ''}> ${r}</label>`).join('')}</div>
      <div class="cad-rot"${modo === 'roteiro' ? '' : ' hidden'}>${c.modo === 'roteiro' && st !== 'desligada' ? rotHTML(i) : '<p class="pj-meta">Roteiro aprovado: todas as mensagens da trilha chegam escritas de uma vez, você lê e aprova aqui, e cada uma sai na sua data se nada mudar.</p>'}</div>` : '';
    let corpo = '';
    if (st === 'desligada') {
      const falta = c.falta || [];
      corpo = (c.motivo ? `<p class="pj-meta">${esc(cap(c.motivo))}</p>` : '')
        + (falta.length ? `<div class="cad-falta"><b>Para ligar falta:</b><ul>${falta.map((x) => `<li>${esc(x)}</li>`).join('')}</ul>${falta.some(ehTelefone) ? `<label class="sis-campo"><span>O número dela, com DDD</span><input type="tel" class="sis-input cad-tel" data-cad-tel="${n}" inputmode="tel" maxlength="20" placeholder="55 DDD número" value="${esc(cadTel[i.nome] || '')}"></label>` : ''}</div>` : '')
        // unslop D2 (04/12/2026, adendo A4): na grade de fichas é configuração, secundário; com a ficha aberta sozinha (modal), primário dela
        + `<div class="cad-acoes"><button type="button" class="sis-btn ${noModal ? 'primario' : 'secundario'}" data-cad-sw="${n}"${pode ? '' : ' disabled'}>Ligar o follow-up</button></div>`
        + (falta.some((x) => /retorno atrasado/.test(x)) ? respHTML(i, 'retorno') : '');
    } else if (st === 'ligada' || st === 'pronta') {
      corpo = `<p class="cad-linha"><b>${proxN(c)}</b>${c.proximo ? ' · ' + esc(quandoCad(c.proximo)) : ''}${c.natureza_proxima ? ' · ' + esc(naturezaTxt(c.natureza_proxima)) : ''}</p>`;
      if (st === 'ligada') corpo += c.proximo ? `<p class="pj-meta">O texto chega pronto na véspera, às 17h, para o seu ok. Sai ${esc(CANAL_TXT[c.canal] || '')}.</p>` : '<p class="pj-meta">A trilha não tem mais mensagem por vir.</p>';
      else if (ehMao(m)) {
        corpo += `<div class="pj-texto cad-texto">${esc(m.texto)}</div><div class="cad-acoes"><a class="sis-btn primario" href="${esc(waCad(i, m.texto))}" target="_blank" rel="noopener">Abrir no WhatsApp</a><button type="button" class="sis-btn secundario" data-cad-enviei="${n}">Já enviei</button>${adiarHTML(i)}<button type="button" class="sis-btn fantasma" data-cad-pular="${n}">Pular</button></div><p class="pj-meta">À mão: abra no WhatsApp, mande do seu número e marque Já enviei. A mensagem conta como enviada e o follow-up segue.</p>`;
      } else if (m) {
        const e = msgEscolhas[m.id], pend = e && !e.processado_em && !e.erro, wa = waCad(i, m.texto);
        corpo += `<div class="pj-texto cad-texto">${esc(m.texto)}</div>`
          + (pend ? `<p class="rec-nota ok" role="status">✓ ${e.acao === 'descartar' ? 'descartada' : 'aprovada'} · sai ${esc(quandoCad(c.proximo) || 'no horário da trilha')}, ${esc(CANAL_TXT[c.canal] || '')}. <button type="button" data-msg-desfazer="${esc(m.id)}">Desfazer</button></p>`
            : `<textarea class="msg-campo sis-input baixo" data-msg-campo="${esc(m.id)}" rows="2" maxlength="4000" aria-label="Ajuste ou texto seu (Ctrl+Enter envia)" placeholder="ajuste ou texto seu (opcional) · Ctrl+Enter envia">${esc(msgRascunho[m.id] || '')}</textarea>
              <div class="cad-acoes"><button type="button" class="sis-btn primario" data-msg-enviar="${esc(m.id)}">Enviar</button>${adiarHTML(i)}<button type="button" class="sis-btn secundario" data-cad-pular="${n}">Pular</button><a class="sis-btn fantasma" href="${esc(wa)}" target="_blank" rel="noopener">Abrir no WhatsApp</a><button type="button" class="sis-btn fantasma" data-cad-enviei="${n}">Já enviei</button></div>
              ${msgErros[m.id] ? `<p class="rec-nota erro" role="alert">Não gravou: ${esc(msgErros[m.id])}. Tente de novo.</p>` : ''}
              <p class="pj-meta">Enviar aprova este texto (com o seu ajuste, se houver) e ele sai ${esc(quandoCad(c.proximo) || 'no horário da trilha')}, ${esc(CANAL_TXT[c.canal] || '')}. Vazio envia como está.</p>`);
      }
      if (st === 'ligada') { /* o texto só existe pronta */ } else if (m) {
        const proc = Array.isArray(m.procedencia) ? m.procedencia : [];
        if (proc.length) corpo += `<details class="cad-proc" data-k="comercial|${n}|proc"><summary>de onde vem cada parte (${proc.length})</summary><table><thead><tr><th>Na mensagem</th><th>De onde vem</th></tr></thead><tbody>${proc.map((p) => `<tr><td>“${esc(p.trecho || '')}”</td><td>${esc(p.fonte || '')}</td></tr>`).join('')}</tbody></table>${m.nao_faz ? `<p class="pj-meta">Não faz: ${esc([].concat(m.nao_faz).join(' · '))}</p>` : ''}</details>`;
      } else corpo += '<p class="pj-meta">O texto ainda não chegou à tela. Ele aparece aqui em até 2 minutos.</p>';
      corpo += `<div class="cad-acoes cad-sec-a"><button type="button" class="sis-btn fantasma" data-cad-pausar="${n}">Pausar</button></div>`;
    } else if (st === 'pausada' && convDe(i).mao) {   // 21/11/2026: ele respondeu à mão; Assumir e Devolver moram na linha Conversa
      corpo = `<p class="cad-linha">Pausado${c.motivo ? ': ' + esc(c.motivo) : ''}.</p>`;
    } else if (st === 'pausada') {
      corpo = `<p class="cad-linha">Pausado${c.motivo ? ': ' + esc(c.motivo.replace(/^pausa\s*·\s*/i, '')) : ''}.</p><div class="cad-acoes"><button type="button" class="sis-btn primario" data-cad-retomar="${n}">Retomar</button></div>`;
    } else if (st === 'atendimento') {   // 21/11/2026: a fase do atendente; o follow-up está armado e assume sozinho
      corpo = `<p class="cad-linha"><b>Em atendimento.</b> Quem responde é o assistente${c.motivo ? ' (' + esc(c.motivo) + ')' : ''}.</p>
        <p class="pj-meta">Se ela parar de responder, o follow-up assume sozinho: primeiro o toque de continuidade (em horas), e, 48 h depois da última mensagem dela, a trilha do lead de anúncio. Cada mensagem chega pronta para o seu ok; nada sai sem ele.</p>`;
    } else if (st === 'assumida') {
      corpo = '';   // a linha Conversa diz com quem está, desde quando, e traz o Devolver
    } else if (st === 'respondeu') {
      // 21/11/2026 («nunca para do nada»): ela respondeu → o agente escreve a resposta e ela chega para o ok; nada morre aqui
      const w = waCad(i);
      corpo = `<p class="cad-linha"><b>Ela respondeu.</b> A conversa segue: o agente escreve a resposta e ela chega para o seu ok, aqui e no seu WhatsApp.</p>${c.motivo ? `<p class="pj-meta">${esc(cap(c.motivo))}</p>` : ''}${w ? `<div class="cad-acoes"><a class="sis-btn secundario" href="${esc(w)}" target="_blank" rel="noopener">Abrir a conversa</a></div>` : ''}${respHTML(i, 'resposta')}`;
    } else if (st === 'terminada') {
      const semResp = (i.alertas || []).some((a) => a.regra === 'sdr_terminou');
      corpo = `<p class="cad-linha">${semResp ? `${c.toque || 0} ${c.toque === 1 ? 'mensagem' : 'mensagens'} sem resposta.` : 'A trilha terminou.'}</p>${c.motivo && !semResp ? `<p class="pj-meta">${esc(cap(c.motivo))}</p>` : ''}${semResp ? `<div class="cad-acoes"><button type="button" class="sis-btn secundario" data-cad-perdido="${n}">Perdido</button><button type="button" class="sis-btn secundario" data-cad-geladeira="${n}">Geladeira 30 dias</button></div>` : ''}`;
    } else if (st === 'nao_contatar') {
      corpo = `<p class="cad-linha">Pediu para parar. O follow-up não liga para esta pessoa.</p>${c.motivo ? `<p class="pj-meta">${esc(cap(c.motivo))}</p>` : ''}`;
    }
    const hist = c.historico || [];
    const histH = hist.length ? `<details class="cad-hist" data-k="comercial|${n}|hist"><summary>histórico (${hist.length})</summary><ul>${hist.map((h) => `<li>${h.data ? esc(dataBR(h.data.slice(0, 10)) + (h.data.length > 10 ? ', ' + h.data.slice(11, 16) : '')) + ' · ' : ''}mensagem ${h.n || '?'}${h.natureza ? ' · ' + esc(naturezaTxt(h.natureza)) : ''} · ${h.respondeu ? 'respondeu' : 'sem resposta'}</li>`).join('')}</ul></details>` : '';
    return `<section class="cad" data-cad="${n}" aria-label="Follow-up de ${n}"><div class="cad-cab"><b class="cad-t">Follow-up</b>${cab}</div>${estadoCadHTML(i)}${convHTML(i)}${st === 'assumida' ? '' : config}${corpo}${histH}</section>`;
  }
  // S24: a seção Follow-up do Comercial, acima do funil
  function cadSecaoHTML(itens) {
    const com = itens.filter((i) => i.cadencia && !fechada(i));
    if (!com.length || !cadBanco) return '';
    const st = (i) => estadoCad(i);
    const prontas = com.filter((i) => st(i) === 'pronta'), resp = com.filter((i) => st(i) === 'respondeu');
    const comVc = com.filter(comOperador), emAt = com.filter((i) => st(i) === 'atendimento');
    const nLig = com.filter((i) => ['ligada', 'pronta'].includes(st(i))).length;
    const prox = com.filter((i) => st(i) === 'ligada' && i.cadencia.proximo && diasAte(i.cadencia.proximo.slice(0, 10)) <= 7).sort((a, b) => a.cadencia.proximo.localeCompare(b.cadencia.proximo));
    if (!nLig && !resp.length && !comVc.length && !emAt.length) return `<section class="sis-card cad-secao">${cabCard('Follow-up')}${vazio('Nenhuma conta em follow-up agora.', 'Liga-se na ficha, no bloco Follow-up.')}</section>`;
    const resumo = `${nLig} ${nLig === 1 ? 'conta' : 'contas'} em follow-up · ${prontas.length} ${prontas.length === 1 ? 'mensagem esperando' : 'mensagens esperando'} você · ${resp.length} ${resp.length === 1 ? 'respondeu' : 'responderam'}`
      + (emAt.length ? ` · ${emAt.length} em atendimento` : '') + (comVc.length ? ` · ${comVc.length} com você` : '');
    const linhaV = (i) => {
      const cv = convDe(i), w = waCad(i);
      return `<li class="sis-item cv-linha cad-l cad" data-cad="${esc(i.nome)}">${circulo(i.nome)}<div class="sis-item-t"><div class="cv-t"><b>${esc(i.nome)}</b> ${chip('com você' + (cv.desde ? ' desde ' + esc(quandoCad(cv.desde)) : ''), 'warn')}</div>
        <small>O assistente e o follow-up desta conversa estão calados${delaPorUltimo(i) ? '; ela escreveu por último' : ''}.</small>
        <div class="cv-acoes">${w ? `<a class="sis-btn secundario" href="${esc(w)}" target="_blank" rel="noopener">Abrir a conversa</a>` : ''}${btDevolver(i, 'primario')}<button type="button" class="sis-btn fantasma" data-abrir-ficha="${esc(i.nome)}">Abrir a ficha</button></div></div></li>`;
    };
    const linhaR = (i) => {
      const s = (dados.sem_resposta || []).find((x) => x.quem === i.nome || x.pasta === i.pasta), w = waCad(i);
      return `<li class="sis-item cv-linha cad-l">${circulo(i.nome)}<div class="sis-item-t"><div class="cv-t"><b>${esc(i.nome)}</b> ${chip('respondeu', 'ok')}</div>${s && s.trecho ? `<p class="cv-trecho pj-2l">“${esc(s.trecho)}”</p>` : ''}<small>${esc(cap(i.cadencia.motivo || 'o follow-up parou sozinho; a vez é sua'))}</small>
        <div class="cv-acoes">${w ? `<a class="sis-btn primario" href="${esc(w)}" target="_blank" rel="noopener">Abrir a conversa</a>` : ''}${btAssumir(i)}<button type="button" class="sis-btn secundario" data-abrir-ficha="${esc(i.nome)}">Abrir a ficha</button></div></div></li>`;
    };
    const linhaP = (i) => {
      const c = i.cadencia, m = msgCad(i), e = m && msgEscolhas[m.id], pend = e && !e.processado_em && !e.erro;
      const acoesP = pend ? `<span class="acao-estado" role="status">✓ ${e.acao === 'descartar' ? 'descartada' : 'aprovada · sai no horário da trilha'} <button type="button" data-msg-desfazer="${esc(m.id)}">desfazer</button></span>`
        : ehMao(m) ? `<a class="sis-btn primario" href="${esc(waCad(i, m.texto))}" target="_blank" rel="noopener">Abrir no WhatsApp</a><button type="button" class="sis-btn secundario" data-cad-enviei="${esc(i.nome)}">Já enviei</button>`
        : m ? `<button type="button" class="sis-btn primario" data-msg-enviar="${esc(m.id)}">Enviar</button><button type="button" class="sis-btn secundario" data-abrir-ficha="${esc(i.nome)}">Ajustar</button>${adiarHTML(i)}<button type="button" class="sis-btn fantasma" data-cad-pular="${esc(i.nome)}">Pular</button>`
          : `<button type="button" class="sis-btn secundario" data-abrir-ficha="${esc(i.nome)}">Abrir a ficha</button>`;
      return `<li class="sis-item cv-linha cad-l" data-msg="${m ? esc(m.id) : ''}">${circulo(i.nome)}<div class="sis-item-t"><div class="cv-t"><b>${esc(i.nome)}</b></div>
        <div class="pj-tags">${chip(proxN(c))}${c.natureza_proxima ? chip(esc(naturezaTxt(c.natureza_proxima))) : ''}${c.proximo ? chip('sai ' + esc(quandoCad(c.proximo)), 'warn') : ''}</div>
        ${m ? `<p class="pj-2l cad-2l">${esc(m.texto)}</p>` : '<p class="pj-meta">O texto ainda não chegou à tela.</p>'}<small>${esc(CANAL_TXT[c.canal] || '')}</small>
        <div class="cv-acoes">${acoesP}</div>${m && msgErros[m.id] ? `<p class="rec-nota erro" role="alert">Não gravou: ${esc(msgErros[m.id])}.</p>` : ''}</div></li>`;
    };
    const lote = prontas.map(msgCad).filter((m) => m && !ehMao(m) && !(msgEscolhas[m.id] && !msgEscolhas[m.id].processado_em) && semCampo(m));
    const loteB = lote.length >= 2 ? `<button type="button" class="sis-btn secundario" data-cad-lote data-volta="Enviar as ${lote.length} como estão">Enviar as ${lote.length} como estão</button>` : '';
    const sec = (rot, html, dir = '') => `<div class="cad-sub"><h3>${rot}</h3>${dir}</div>${html}`;
    return `<section class="sis-card cad-secao" aria-label="Follow-up">${cabCard('Follow-up', `<span class="sis-card-sub solta">${esc(resumo)}</span>`)}
      ${comVc.length ? sec('Com você', `<ul class="sis-lista">${comVc.map(linhaV).join('')}</ul>`) : ''}
      ${resp.length ? sec('Responderam', `<ul class="sis-lista">${resp.map(linhaR).join('')}</ul>`) : ''}
      ${prontas.length ? sec('Prontas para o seu ok', `<ul class="sis-lista">${prontas.map(linhaP).join('')}</ul>`, loteB) : ''}
      ${prox.length ? sec('Próximos 7 dias', `<ul class="sis-lista cad-prox">${prox.map((i) => `<li class="sis-item cv-linha"><div class="sis-item-t"><div>${esc(quandoCad(i.cadencia.proximo).split(',')[0])} · <b>${esc(i.nome)}</b>${i.cadencia.natureza_proxima ? ' · ' + esc(naturezaTxt(i.cadencia.natureza_proxima)) : ''} ${chip('ainda não escrita')}</div></div></li>`).join('')}</ul>`) : ''}
    </section>`;
  }
  // S25: os botões do follow-up na linha da Com você (o núcleo desenha a linha; Abrir a ficha já vem dele)
  function cvSdr(it) {
    const a = it.sdr, i = it.i, n = esc(i.nome);
    if (a.regra === 'sdr_respondeu') { const w = waCad(i); return (w ? `<a class="sis-btn secundario" href="${esc(w)}" target="_blank" rel="noopener">Abrir a conversa</a>` : '') + (msgResp(i) || ((i.cadencia || {}).resposta || {}).estado === 'pedido' ? '' : `<button type="button" class="sis-btn secundario" data-cad-resp="${n}" data-tipo="resposta">Rascunhar resposta</button>`) + (comOperador(i) ? '' : btAssumir(i, 'fantasma')); }
    if (a.regra === 'sdr_parado' && convDe(i).mao) return btAssumir(i) + btDevolver(i, 'secundario');   // 21/11/2026: ele respondeu à mão
    if (a.regra === 'sdr_falta_fato') return `<button type="button" class="sis-btn secundario" data-cad-fato="${n}">Responder o fato</button>`;
    if (a.regra === 'sdr_terminou') return `<button type="button" class="sis-btn secundario" data-cad-perdido="${n}">Perdido</button><button type="button" class="sis-btn secundario" data-cad-geladeira="${n}">Geladeira 30 dias</button>`;
    return '';
  }
  // S27: a proposta atrás de um gesto — o menu ⋯ e esta janela; a ordem do §9.1, pela ficha (a VPS confere de novo: sdr_regras.pode_propor)
  function propChecks(i) {
    const ev = etapaVista(i), fonte = String(i.dor_fonte || '').trim().charAt(0).toUpperCase();
    const ck = [['diagnóstico feito', !['contato', 'g0'].includes(ev)], ['números da proposta', ['ancoras', 'proposta'].includes(ev)],
      ['dor dita pela pessoa ou observada por nós', !!i.dor && ['D', 'O'].includes(fonte)], ['produto escolhido', !!(i.produto || i.oferta_recomendada)]];
    if (i.cadencia && i.cadencia.estado === 'nao_contatar') ck.push(['a pessoa não pediu para parar', false]);
    return ck;
  }
  function abrirProposta(i) {
    let m = document.getElementById('cad-prop');
    if (!m) {
      m = document.createElement('dialog');
      m.id = 'cad-prop'; m.className = 'sis-modal cad-prop'; m.setAttribute('aria-labelledby', 'cad-prop-t');
      m.innerHTML = `<form class="sis-modal-corpo" method="dialog" novalidate><h3 id="cad-prop-t"></h3><ul class="cad-ck" id="cad-prop-ck"></ul>
        <label class="sis-campo"><span>Observação para a produção (opcional)</span><textarea id="cad-prop-obs" class="sis-input baixo" rows="2" maxlength="300" placeholder="o ponto que a proposta tem de ancorar, por exemplo"></textarea></label>
        <p class="sis-modal-sub">Nada é enviado. A proposta pronta aparece em Entregáveis e só sai com a sua confirmação.</p><p class="sis-modal-msg" id="cad-prop-m" role="status"></p>
        <div class="sis-modal-acoes"><button type="button" class="sis-btn secundario" id="cad-prop-nao">Cancelar</button><button type="submit" class="sis-btn primario" id="cad-prop-ok">Abrir a produção da proposta</button></div></form>`;
      document.body.appendChild(m);
      m.querySelector('#cad-prop-nao').addEventListener('click', () => m.close());
      m.querySelector('form').addEventListener('submit', async (ev) => {
        ev.preventDefault();
        const it = comItem(m.dataset.nome), ok = m.querySelector('#cad-prop-ok');
        if (!it || ok.disabled) return;
        ok.disabled = true;
        const obs = m.querySelector('#cad-prop-obs').value.replace(/\s+/g, ' ').trim();
        const r = await cadAcao(it, 'proposta', null, obs ? { observacao: obs } : null, 'proposta', `Produção da proposta de ${it.nome} aberta. Aparece em Entregáveis quando ficar pronta; nada foi enviado.`);
        if (r) m.close(); else { ok.disabled = false; m.querySelector('#cad-prop-m').textContent = cadBanco ? 'Não salvou. Tente de novo.' : 'O follow-up pela tela ainda não está ligado no banco.'; }
      });
      m.addEventListener('close', () => { const q = m._abriu; m._abriu = null; if (q && document.contains(q)) q.focus(); });
    }
    const ck = propChecks(i), pode = ck.every((x) => x[1]);
    m.dataset.nome = i.nome; m._abriu = document.activeElement;
    m.querySelector('#cad-prop-t').textContent = `Preparar proposta para ${i.nome}`;
    m.querySelector('#cad-prop-ck').innerHTML = ck.map(([t, v]) => `<li class="${v ? 'ok' : 'falta'}"><span aria-hidden="true">${v ? '☑' : '☐'}</span> ${esc(t)}${v ? '' : ' ' + chip('falta', 'warn')}</li>`).join('');
    m.querySelector('#cad-prop-obs').value = '';
    m.querySelector('#cad-prop-m').textContent = pode ? '' : 'A proposta vem depois do diagnóstico e dos números: o botão liga quando a ficha tiver tudo.';
    m.querySelector('#cad-prop-ok').disabled = !pode;
    if (!m.open) m.showModal();
    (pode ? m.querySelector('#cad-prop-ok') : m.querySelector('#cad-prop-nao')).focus();
  }
  // "Enviar as N como estão" do Comercial: só as do follow-up, uma chamada por mensagem, um aviso, e o Desfazer desfaz todas
  async function cadLote() {
    const ids = comItens().filter((i) => i.cadencia && !fechada(i) && estadoCad(i) === 'pronta').map(msgCad).filter((m) => m && !ehMao(m) && !(msgEscolhas[m.id] && !msgEscolhas[m.id].processado_em) && semCampo(m)).map((m) => m.id);
    if (!ids.length || msgEnviando) return;
    msgEnviando = true;
    const res = await Promise.all(ids.map(async (id) => { let r; try { r = await sb.rpc('escolher_mensagem', { p_fila_id: id, p_acao: 'enviar', p_instancia: null, p_campo: null }); } catch (x) { r = { error: x }; } return { id, error: r.error }; }));
    msgEnviando = false;
    const ok = res.filter((x) => !x.error).map((x) => x.id), ko = res.filter((x) => x.error);
    ok.forEach((id) => { delete msgErros[id]; resolvidosSessao.add('msg|' + id); });
    ko.forEach((x) => { msgErros[x.id] = motivoErro(x.error); });
    await carregarMensagens(); desenhar();
    sis.toast((ok.length ? `${ok.length} ${ok.length === 1 ? 'aprovada' : 'aprovadas'}: saem no horário de cada uma` : 'Nenhuma gravou') + (ko.length ? ` · ${ko.length} não ${ko.length === 1 ? 'gravou' : 'gravaram'}` : ''),
      ok.length ? { acao: 'Desfazer', aoClicar: () => desfazerMensagens(ok), ms: 10000 } : { ms: 7000 });
  }
  // "Já enviei": ele mandou à mão. A VPS tira o texto da fila e conta a mensagem como enviada (registro no CADENCIA.md, com o
  // que saiu); a cadência anda para a próxima (toque · enviei, 024)
  async function cadEnviei(i) {
    const m = msgCad(i), c = i.cadencia || {};
    if (!m) { sis.toast('A mensagem pronta ainda não está na tela. Tente de novo em 2 minutos.', { ms: 6000 }); return; }
    const r = await cadAcao(i, 'toque', 'enviei', { toque: toqueDe(m.origem) || toqueDe(c.origem_fila), fila: m.id, texto: String(m.texto || '').slice(0, 1500) },
      'sdr:enviei', `Registrado: você mandou à mão. O follow-up de ${i.nome} segue para a próxima mensagem.`);
    if (r) { resolvidosSessao.add('msg|' + m.id); desenhar(); pintarFichaModal({ forcar: true }); }
  }
  async function cadFato(i) {
    const al = (i.alertas || []).find((a) => a.regra === 'sdr_falta_fato');
    const v = await pedirCom({ titulo: `O fato que falta para a mensagem de ${i.nome}`, sub: al ? cap(al.texto) + '. Vai literal para o registro da ficha, com a data, e a mensagem é reescrita.' : 'Vai literal para o registro da ficha, com a data.',
      tipo: 'text', rotulo: 'O que você sabe', ph: 'em uma linha, como ela disse ou como foi', ok: 'Gravar o fato', vazio: 'Escreva o fato.' });
    if (v) await registrarDireto(alvoCom(i, 'fato').k, 'nota', null, 'Fato para a mensagem do follow-up: ' + v, { fala: `Fato de ${i.nome} gravado: a mensagem é reescrita na próxima rodada` });
  }
  async function cadNaoContatar(i, valor) {
    const v = await pedirCom(valor === 'sim'
      ? { titulo: `${i.nome}: não contatar mais`, sub: 'Desliga o follow-up desta pessoa e tira da fila o que esperava o seu ok. Ele não religa sozinho.', tipo: 'text', rotulo: 'Por quê', ph: 'por exemplo: pediu para parar em 02/11', ok: 'Não contatar mais', vazio: 'Escreva o porquê.' }
      : { titulo: `${i.nome}: voltar a poder contatar`, sub: 'Só limpa a marca. O follow-up continua desligado até você ligar.', tipo: 'text', rotulo: 'Por quê', ph: 'por exemplo: ela voltou a escrever', ok: 'Voltar a poder contatar', vazio: 'Escreva o porquê.' });
    if (v) await cadAcao(i, 'nao_contatar', valor, v, 'nao_contatar', valor === 'sim' ? `${i.nome}: não contatar. O follow-up desliga.` : `${i.nome} volta a poder ser contatada`);
  }
  function cadClique(b) {
    const ds = b.dataset;
    if (ds.cadLote !== undefined) { if (ds.armado) { desarmar(b); cadLote(); } else armar(b, 'Confirmar: enviar as ' + (b.dataset.volta.match(/\d+/) || [''])[0], ds.volta); return; }
    const i = comItem(ds.cadSw || ds.cadPausar || ds.cadRetomar || ds.cadAdiar || ds.cadPular || ds.cadEnviei || ds.cadRoteiro || ds.cadResp || ds.cadMenu || ds.cadProposta || ds.cadNaocont || ds.cadFato || ds.cadPerdido || ds.cadGeladeira || ds.cadAssumir || ds.cadDevolver);
    if (!i) return;
    if (ds.cadAssumir !== undefined) { b.disabled = true; convAssumir(i); return; }   // 21/11/2026
    if (ds.cadDevolver !== undefined) { convDevolver(i, b); return; }
    const c = i.cadencia || {}, st = estadoCad(i), m = msgCad(i);
    const nota = (o) => Object.assign({ toque: toqueDe((m && m.origem) || c.origem_fila), fila: m ? m.id : undefined }, o);
    if (ds.cadMenu !== undefined) { if (cadMenuAberto && cadMenuAberto.b === b) fecharCadMenu(true); else abrirCadMenu(b); return; }
    if (ds.cadProposta !== undefined) { fecharCadMenu(); abrirProposta(i); return; }
    if (ds.cadNaocont !== undefined) { fecharCadMenu(); cadNaoContatar(i, ds.valor); return; }
    if (ds.cadSw !== undefined) {
      if (st === 'desligada') {
        if (!podeLigar(i)) { sis.toast('Para ligar falta: ' + ((c.falta || []).join('; ') || 'o que a ficha não diz') + '.', { ms: 8000 }); return; }
        const f = cadForm[i.nome] || {}, tel = (cadTel[i.nome] || '').trim();
        if (tel && tel.replace(/\D/g, '').length < 10) { sis.toast('O número precisa do DDD: 55, DDD e número.', { ms: 6000 }); return; }
        const o = { trilha: f.trilha || c.trilha || undefined, canal: f.canal || c.canal || 'pessoal', modo: f.modo || c.modo || 'ok' };
        if (tel) o.telefone = tel;
        cadAcao(i, 'cadencia', 'ligar', o, 'cadencia:ligar', `Follow-up de ${i.nome}: ligando. A primeira mensagem chega pronta para o seu ok.`);
        return;
      }
      if (!b.classList.contains('cad-sw')) return;
      if (!ds.armado) {   // ligado: o primeiro toque arma, o segundo desliga
        ds.armado = '1'; b.classList.add('armado'); b.querySelector('span').textContent = 'Toque de novo para desligar';
        clearTimeout(b._t); b._t = setTimeout(() => { delete b.dataset.armado; b.classList.remove('armado'); if (document.contains(b)) b.querySelector('span').textContent = st === 'pausada' ? 'Pausado' : 'Ligado'; }, 5000);
        return;
      }
      cadAcao(i, 'cadencia', 'desligar', null, 'cadencia:desligar', `Follow-up de ${i.nome} desligado. O que esperava o seu ok sai da fila.`);
      return;
    }
    if (ds.cadPausar !== undefined) { cadAcao(i, 'cadencia', 'pausar', null, 'cadencia:pausar', `Follow-up de ${i.nome} pausado`); return; }
    if (ds.cadRetomar !== undefined) { cadAcao(i, 'cadencia', 'retomar', null, 'cadencia:retomar', `Follow-up de ${i.nome} retomado: o relógio recomeça agora`); return; }
    if (ds.cadAdiar !== undefined) {
      const data = ds.data || (b.closest('.cad-adiar') && b.closest('.cad-adiar').querySelector('.cad-adiar-d').value) || '';
      if (!/^\d{4}-\d{2}-\d{2}$/.test(data) || data < hoje()) { sis.toast('Escolha uma data de hoje em diante.', { ms: 5000 }); return; }
      const d = b.closest('details'); if (d) d.open = false;
      cadAcao(i, 'toque', 'adiar', nota({ data }), 'sdr:adiar', `Mensagem de ${i.nome} adiada para ${dataBR(data)}`);
      return;
    }
    if (ds.cadPular !== undefined) {
      if (!ds.armado) { armar(b, 'Confirmar: pular', 'Pular'); return; }
      desarmar(b);
      cadAcao(i, 'toque', 'pular', nota({}), 'sdr:pular', `Mensagem de ${i.nome} pulada: a trilha segue na próxima`);
      return;
    }
    if (ds.cadEnviei !== undefined) { b.disabled = true; cadEnviei(i); return; }
    if (ds.cadResp !== undefined) { abrirRascunho(i, ds.tipo === 'retorno' ? 'retorno' : 'resposta'); return; }
    if (ds.cadRoteiro !== undefined) {
      const k = ((c.roteiro || {}).toques || []).filter((t) => !t.enviado).length;
      if (!ds.armado) { armar(b, `Confirmar: aprovar as ${k}`, ds.volta || 'Aprovar o roteiro'); return; }
      desarmar(b);
      cadAcao(i, 'cadencia', 'config', { roteiro_ok: true }, 'cadencia:roteiro', `Roteiro de ${i.nome} aprovado: cada mensagem sai na sua data, com aviso duas horas antes`);
      return;
    }
    if (ds.cadFato !== undefined) { cadFato(i); return; }
    if (ds.cadPerdido !== undefined) { moverEtapa(i.nome, 'perdido'); return; }
    if (ds.cadGeladeira !== undefined) { registrarDireto(alvoCom(i, 'proximo').k, 'proximo', sis.soma(hoje(), 30), 'Geladeira: retomar a conversa', { fala: `${i.nome} na geladeira: o próximo passo volta em ${dataBR(sis.soma(hoje(), 30))}` }); }
  }
  document.addEventListener('click', (ev) => {
    if (cadMenuAberto && !ev.target.closest('.cad-menu, [data-cad-menu]')) fecharCadMenu();
    const b = ev.target.closest('[data-cad-sw],[data-cad-pausar],[data-cad-retomar],[data-cad-adiar],[data-cad-pular],[data-cad-enviei],[data-cad-roteiro],[data-cad-resp],[data-cad-menu],[data-cad-proposta],[data-cad-naocont],[data-cad-fato],[data-cad-perdido],[data-cad-geladeira],[data-cad-lote],[data-cad-assumir],[data-cad-devolver]');
    if (b && !b.disabled) cadClique(b);
  });
  // antes de ligar, a escolha só se guarda (e o aviso do número troca no lugar); ligado, cada mudança grava (config)
  document.addEventListener('change', (ev) => {
    const s = ev.target.closest && ev.target.closest('select[data-cad-campo], input[data-cad-modo]');
    if (!s) return;
    const nome = s.dataset.cad || s.dataset.cadModo, i = comItem(nome); if (!i) return;
    const campo = s.dataset.cadCampo || 'modo', v = s.value, cx = s.closest('.cad');
    if (campo === 'canal' && cx) { const p = cx.querySelector('[data-cad-aviso]'); if (p) p.textContent = AVISO_CANAL[v] || ''; }
    if (campo === 'modo' && cx) { const p = cx.querySelector('.cad-rot'); if (p) p.hidden = v !== 'roteiro'; }
    if (estadoCad(i) === 'desligada') { cadForm[i.nome] = Object.assign(cadForm[i.nome] || {}, { [campo]: v }); return; }
    const rot = { trilha: 'trilha', canal: 'número', modo: 'modo' }[campo];
    cadAcao(i, 'cadencia', 'config', { [campo]: v }, 'cadencia:config', `Follow-up de ${i.nome}: ${rot} mudou`);
  });
  document.addEventListener('input', (ev) => {
    const t = ev.target.closest && ev.target.closest('input[data-cad-tel]');
    if (!t) return;
    cadTel[t.dataset.cadTel] = t.value;
    const i = comItem(t.dataset.cadTel), cx = t.closest('.cad');
    if (i && cx) cx.querySelectorAll('[data-cad-sw]').forEach((b) => { const ok = podeLigar(i); if (b.classList.contains('cad-sw')) { if (ok) b.removeAttribute('aria-disabled'); else b.setAttribute('aria-disabled', 'true'); } else b.disabled = !ok; });
  });
  document.addEventListener('keydown', (ev) => {
    if (!cadMenuAberto) return;
    if (ev.key === 'Escape') { ev.preventDefault(); ev.stopPropagation(); fecharCadMenu(true); return; }
    if (ev.key === 'ArrowDown' || ev.key === 'ArrowUp') {
      const bs = [...cadMenuAberto.m.querySelectorAll('button')], k = bs.indexOf(document.activeElement);
      ev.preventDefault(); bs[(k + (ev.key === 'ArrowDown' ? 1 : -1) + bs.length) % bs.length].focus();
    }
  }, true);

  // ── ONBOARDING (08/11/2026 · §4.14) ────────────────────
  // a régua é calculada no repo (40-operacao-rotinas/ferramentas/onboarding_regras.py); aqui só se desenha
  const ETAPAS_ONB = [['embarque', 'Proposta'], ['passagem', 'Passagem'], ['kickoff', 'Início'], ['adocao', 'Uso'], ['revisao', 'Revisão'], ['expansao', 'Expansão']];
  const CRIT_ONB = { marcos: 'marcos no prazo', primeiro_valor: 'primeiro resultado', cliente_em_dia: 'cliente em dia', contato: 'conversa', pagamento: 'pagamento', temperatura: 'sinal de renovação' };
  // I27.3: a etapa da régua vira o marco da conta pelo nome (o começo do nome da etapa no texto do marco); sem marco, sem botão
  const nomeCurto = (s) => sis.semAcento(String(s || '').split(/\s[(·]/)[0]).trim();
  const marcoDaEtapa = (c, m) => { const n = nomeCurto(m.nome); return n.length >= 4 ? (c.marcos || []).find((x) => !x.feito && sis.semAcento(x.o_que).includes(n)) : null; };
  function estadoMarco(m) {
    const d = m.dias;
    return {
      feito: ['✓', m.feito ? dataBR(m.feito) : 'feito'],
      feito_atrasado: ['✓', (m.feito ? dataBR(m.feito) : 'feito') + ' · atrasado'],
      aberto: ['○', 'até ' + dataBR(m.prazo)],
      vence_logo: ['!', d === 0 ? 'vence hoje' : `vence em ${d} d`],
      vencido: ['✕', `venceu há ${-d} d`],
      antes_do_metodo: ['·', 'não registrado (antes do método)'],
      sem_prazo: ['○', 'sem data no plano'],
    }[m.estado] || ['·', ''];
  }
  function onboardingHTML() {
    const cs = contasVisiveis().filter((c) => c.onboarding && c.onboarding.etapa);
    if (!cs.length) return vazio('Nenhuma conta no início neste filtro.', 'A conta entra aqui quando o aceite abre as etapas do início.');
    const r = dados.onboarding || {};
    const todosAl = cs.flatMap((c) => c.onboarding.alertas.map((a) => Object.assign({ conta: c.conta }, a)));
    const alertas = todosAl.filter(ehAto).sort((a, b) => (a.nivel === b.nivel ? 0 : a.nivel === 'vermelho' ? -1 : 1));   // só o que pede ato (I09)
    const arrumarOnb = todosAl.filter((a) => !ehAto(a)).map((a) => ({ conta: a.conta, texto: a.texto, ato: a.ato }));
    // I27.4: quatro números; o resto em "ver mais"
    const nAto = alertas.length, vermelhos = alertas.filter((a) => a.nivel === 'vermelho').length;
    const faixa = `<section class="sis-card sis-stats pj-stats" aria-label="Início das contas em números">
      ${st(r.em_onboarding, 'contas em início')}
      ${st(nAto, nAto ? `alertas que pedem ato${vermelhos ? ` · ${vermelhos} vermelhos` : ''}` : 'alertas que pedem ato', vermelhos ? 'bad' : nAto ? 'warn' : '')}
      ${st(r.ttfv_mediano != null ? r.ttfv_mediano + ' dias' : null, 'tempo até o primeiro resultado · meta: menos de 30 dias')}
      ${st(r.revisoes_14d, 'revisões em 14 dias')}
    </section>
    <details class="pj-onb-mais" data-k="onboarding|mais"><summary>ver mais números</summary><div class="sis-card sis-stats pj-stats">
      ${st(r.em_embarque, 'em proposta')}
      ${st(r.pct_primeiro_valor != null ? r.pct_primeiro_valor + '%' : null, `com primeiro resultado${r.base_primeiro_valor ? ' · de ' + r.base_primeiro_valor + ' contas com mais de 30 dias' : ''}`)}
      ${st(r.alertas_amarelos, 'alertas amarelos', r.alertas_amarelos ? 'warn' : '')}
      ${r.sem_d0 ? st(r.sem_d0, 'em entrega sem data do aceite', 'warn') : ''}
    </div></details>`;
    const comCartao = new Set(cs.filter((c) => c.onboarding.etapa !== 'embarque').map((c) => c.conta));
    // I27.1: o alerta leva ao cartão da conta
    const blocoAlertas = `<section class="sis-card">${cabCard('O que fazer agora', chip(`<span class="n">${alertas.length}</span>`, vermelhos ? 'bad' : alertas.length ? 'warn' : ''))}${alertas.length ? `<ul class="sis-alertas">${alertas.map((a) => {
      const corpo = `<strong>${esc(a.conta)}</strong> · ${esc(a.texto)}${a.fonte || a.porque ? `<small>${esc([a.porque, a.fonte].filter(Boolean).join(' · '))}</small>` : ''}${a.ato ? `<small class="ato">${esc(a.ato)}</small>` : ''}`;
      return `<li class="sis-alerta${a.nivel === 'vermelho' ? ' bad' : ''}">${comCartao.has(a.conta) ? `<a class="pj-al" href="#onboarding" data-onb-ir="${esc(a.conta)}">${corpo}</a>` : `<div class="pj-al">${corpo}</div>`}</li>`;
    }).join('')}</ul>` : vazio('Nenhum alerta pedindo ato agora.')}</section>`;
    const temSemD0 = cs.some((c) => c.onboarding.etapa === 'sem_d0');
    const cols = ETAPAS_ONB.concat(temSemD0 ? [['sem_d0', 'Sem data do aceite']] : []);
    const card = (c) => {
      const o = c.onboarding, s = o.saude || {};
      return `<button type="button" class="sis-kcard" data-onb="${esc(c.conta)}"><b>${ponto(s.faixa || '', s.faixa ? 'faixa ' + s.faixa : 'sem saúde')}<span>${esc(c.conta)}</span>${s.score != null ? `<small class="n" style="display:inline;margin-left:auto">${s.score}</small>` : ''}</b><small>${o.d0 ? `${o.dias_desde_d0} dias desde o aceite` : (o.etapa === 'embarque' ? 'proposta' : 'sem data do aceite')}${o.proximo ? ' · ' + esc(o.proximo.nome) : ''}</small></button>`;
    };
    const jornada = `<section class="sis-card">${cabCard('Jornada', '<span class="sis-card-sub solta">do aceite ao resultado, por etapa</span>')}<div class="sis-kanban" data-etapas="onboarding" aria-label="Etapas da jornada">${cols.map(([k, nome]) => {
      const aqui = cs.filter((c) => c.onboarding.etapa === k);
      return `<div class="sis-col"><div class="sis-col-h"><span>${nome}</span>${chip(`<span class="n">${aqui.length}</span>`)}</div>${aqui.length ? aqui.map(card).join('') : '<div class="sis-vazio-col">nenhuma</div>'}</div>`;
    }).join('')}</div></section>`;
    const contas = cs.filter((c) => c.onboarding.etapa !== 'embarque').sort((a, b) => ((a.onboarding.saude.score ?? 101) - (b.onboarding.saude.score ?? 101)));
    const cartoes = contas.map((c) => {
      const o = c.onboarding, s = o.saude || {}, pc = pastaDe(c);
      const crits = Object.entries(s.criterios || {}).map(([k, v]) => `<div class="pj-crit"><span>${CRIT_ONB[k] || k}</span><div class="sis-medidor" role="img" aria-label="${esc(CRIT_ONB[k] || k)}: ${Math.round(v * 100)}%"><i class="${v >= 1 ? '' : v > 0 ? 'meio' : 'zero'}" style="width:${Math.max(0, Math.min(1, v)) * 100}%"></i></div></div>`).join('');
      const reg = o.regua || [];
      const prox = reg.findIndex((m) => m.estado === 'aberto' || m.estado === 'vence_logo');
      // I27.2 e 3: a etapa se clica e abre, no lugar, o porquê e a fonte; a etapa em aberto ganha Feito e Nova data quando é marco da conta
      const regua = reg.map((m, i) => {
        const [, q] = estadoMarco(m);
        const cls = ['feito', 'feito_atrasado'].includes(m.estado) ? 'feito' : m.estado === 'vencido' ? 'ruim' : i === prox ? 'proximo' + (m.estado === 'vence_logo' ? ' perto' : '') : ['antes_do_metodo', 'sem_prazo'].includes(m.estado) ? 'fora' : '';
        const ke = c.conta + '|' + (m.chave || m.nome), ab = onbAbertos.has(ke);
        const emAberto = i === prox || (m.estado === 'vencido' && !m.feito);
        const mk = emAberto ? marcoDaEtapa(c, m) : null;
        const x = mk ? alvoDe('marco', pc, mk.o_que, mk.prazo, mk.o_que) : null;
        const acao = x ? comLinha(x.k, (id) => `<div class="pj-etapa-acao" data-linha="${id}" data-chave-acao="${esc(x.k)}">${acaoUI(x)}${formHTML(x)}</div>`) : '';
        const det = ab ? `<div class="pj-etapa-d">${m.porque ? esc(m.porque) : 'Sem explicação registrada para esta etapa.'}${m.fonte ? `<small>fonte: ${esc(m.fonte)}</small>` : ''}${m.ato ? `<small>o que fazer: ${esc(m.ato)}</small>` : ''}${acao}</div>` : (emAberto && x ? `<div class="pj-etapa-d">${acao}</div>` : '');
        return `<li class="${cls}" data-onb-etapa="${esc(ke)}" role="button" tabindex="0" aria-expanded="${ab}" aria-label="${esc(m.nome)}: ${esc(q)}. Abrir o porquê"><i></i><span>${esc(m.nome)}</span><small>${esc(q)}</small>${det}</li>`;
      }).join('');
      const pend = (o.pendencias_cliente || []).slice(0, 6);
      return `<article class="sis-card pj-cartao pj-onb" id="onb-${esc(c.conta)}">
        <header class="pj-cab">${ponto(s.faixa || '', s.faixa ? 'faixa ' + s.faixa : 'sem saúde')}<h3>${esc(c.conta)}</h3>${s.score != null ? chip(`saúde <span class="n">${s.score}</span>`, tomFaixa(s.faixa)) : ''}${chip(esc(o.etapa_nome || ''))}</header>
        <p class="pj-meta">${o.d0 ? `aceite ${dataBR(o.d0)} · ${o.dias_desde_d0} dias desde o aceite` : 'falta a data do aceite'}${o.ttfv != null ? ` · primeiro resultado em ${o.ttfv} dias` : ''}${o.renovacao ? ` · sinal de renovação: ${o.renovacao === 'nao' ? 'não' : esc(o.renovacao)}` : ''}${o.proxima_revisao ? ` · próxima revisão ${dataBR(o.proxima_revisao)}` : ''}</p>
        ${o.primeiro_valor_fala ? `<p class="pj-fala">${esc(o.primeiro_valor_fala)}</p>` : ''}
        ${regua ? `<h4>Etapas do início</h4><ol class="sis-passos-v">${regua}</ol>` : ''}
        ${crits ? `<h4>Saúde</h4><div class="pj-crits">${crits}</div>` : ''}
        ${pend.length ? `<h4>O cliente deve</h4><ul class="pj-ul">${pend.map((p) => `<li><span>${esc(p.o_que)}</span><span class="q ${p.vencido ? 'venc' : ''}">${p.prazo ? dataBR(p.prazo) : 'sem data'}${p.vencido ? ' · atrasado' : ''}</span></li>`).join('')}</ul>` : ''}
      </article>`;
    }).join('');
    return faixa + blocoAlertas + jornada + (cartoes ? `<h2 class="pj-h">Por conta <small>pior saúde primeiro · toque numa etapa para ver o porquê</small></h2><div class="pj-cartoes">${cartoes}</div>` : '') + arrumacaoHTML(arrumarOnb, 'onboarding|arrumacao');
  }

  // ── ENTREGÁVEIS (09/11/2026, PLANO-PRODUCAO-DE-ENTREGAVEIS §6 · §4.15) ─────
  // a fonte é a task tipo: entregavel no repo (entregaveis.py --painel); "Enviado" vai a public.painel_acoes
  // como alvo 'task' + 'feito', e o acoes_do_painel.py grava enviado_em e move a task para entregue/
  const textosEnt = {};
  const entPorId = {};
  const ENVIO_ROT = { pedido: 'pedido de envio · entra na fila em até 2 minutos', na_fila: 'na fila do WhatsApp, saindo pelo número da Continuum', enviado: 'enviado pelo WhatsApp', falhou: 'não foi' };
  const envioDe = (tid) => envios.find((x) => x.task_id === tid);
  function envioHTML(e) {
    const x = envioDe(e.id);
    if (!enviosOk) return `<div role="status" class="ent-envio erro">${naoLigado('O envio pelo WhatsApp', '012-envio-entregavel.sql')}</div>`;
    if (!x) return '';
    const quem = esc(x.nome || x.para);
    if (x.estado === 'pedido' && !x.processado_em) return `<p role="status" class="ent-envio">✓ ${ENVIO_ROT.pedido} · para ${quem} <button type="button" data-envio-desfazer="${x.id}">desfazer</button></p>`;
    if (x.estado === 'falhou') return `<p role="status" class="ent-envio erro">${ENVIO_ROT.falhou} (para ${quem}): ${esc(x.erro || '?')}</p>`;
    return `<p role="status" class="ent-envio ${x.estado === 'enviado' ? 'ok' : ''}">${ENVIO_ROT[x.estado] || esc(x.estado)} · para ${quem}${x.anexo ? ' · anexo ' + esc(x.anexo.split('/').pop()) : ''}${x.erro ? ' · ' + esc(x.erro) : ''}</p>`;
  }
  // o modal (3.18): <dialog> nativo; Esc fecha, o foco volta a quem abriu. Os campos e a gravação são os de antes.
  function modalEl() {
    let m = document.getElementById('ent-modal');
    if (m) return m;
    m = document.createElement('dialog');
    m.id = 'ent-modal'; m.className = 'sis-modal'; m.setAttribute('aria-labelledby', 'ent-modal-tit');
    m.innerHTML = `<div class="sis-modal-corpo">
      <h3 id="ent-modal-tit">Enviar pelo WhatsApp</h3>
      <p class="sis-modal-sub" id="ent-modal-sub"></p>
      <label class="sis-campo">Para<select id="ent-modal-para"></select></label>
      <label class="sis-campo" id="ent-modal-outro-l" hidden>Outro número (com DDI e DDD, só dígitos)<input id="ent-modal-outro" inputmode="numeric" placeholder="DDI + DDD + número"></label>
      <label class="sis-campo">Sai pelo número<select id="ent-modal-num"><option value="continuum">da Continuum (clientes e parceiros)</option><option value="pessoal">o seu (prospects)</option></select></label>
      <label class="sis-campo">Texto que vai<textarea id="ent-modal-texto" maxlength="4000"></textarea></label>
      <p class="sis-modal-nota" id="ent-modal-anexo"></p>
      <p class="sis-modal-msg" id="ent-modal-msg" role="status"></p>
      <div class="sis-modal-acoes"><button type="button" class="sis-btn secundario" id="ent-modal-cancelar">Cancelar</button><button type="button" class="sis-btn whatsapp" id="ent-modal-ok">Confirmar envio</button></div>
    </div>`;
    document.body.appendChild(m);
    const fechar = () => { if (m.open) m.close(); m.dataset.task = ''; };
    m.addEventListener('click', (ev) => {   // clique fora do painel (no fundo) fecha
      if (ev.target !== m) return;
      const r = m.getBoundingClientRect();
      if (ev.clientX < r.left || ev.clientX > r.right || ev.clientY < r.top || ev.clientY > r.bottom) fechar();
    });
    m.addEventListener('close', () => { m.dataset.task = ''; const q = m._abriu; m._abriu = null; if (q && document.contains(q)) q.focus(); });
    m.querySelector('#ent-modal-cancelar').addEventListener('click', fechar);
    m.querySelector('#ent-modal-para').addEventListener('change', (ev) => { m.querySelector('#ent-modal-outro-l').hidden = ev.target.value !== '__outro'; });
    m.querySelector('#ent-modal-outro').addEventListener('input', () => m.querySelector('#ent-modal-outro-l').classList.remove('erro'));
    m.querySelector('#ent-modal-ok').addEventListener('click', () => confirmarEnvio(m, fechar));
    return m;
  }
  function abrirEnvio(chave) {
    const tid = chave.split('#')[0], e = entPorId[tid];
    if (!e) return;
    const m = modalEl();
    m._abriu = document.activeElement;
    m.dataset.task = tid;
    m.querySelector('#ent-modal-sub').textContent = `${e.titulo} · ${e.conta}`;
    const ds = e.destinos || [];
    m.querySelector('#ent-modal-para').innerHTML = ds.map((d) => `<option value="${esc(d.jid)}" data-nome="${esc(d.nome)}"${d.jid === e.destino_padrao ? ' selected' : ''}>${esc(d.nome)}${d.tipo === 'grupo' ? ' (grupo)' : ''}</option>`).join('') + '<option value="__outro">outro número…</option>';
    if (!ds.length) m.querySelector('#ent-modal-para').value = '__outro';
    m.querySelector('#ent-modal-outro-l').hidden = m.querySelector('#ent-modal-para').value !== '__outro';
    m.querySelector('#ent-modal-outro-l').classList.remove('erro');
    m.querySelector('#ent-modal-outro').value = '';
    m.querySelector('#ent-modal-num').value = /assessoria-prospects/.test(e.saida || '') ? 'pessoal' : 'continuum';
    m.querySelector('#ent-modal-texto').value = textosEnt[chave] || '';
    m.querySelector('#ent-modal-anexo').textContent = e.anexo ? 'Vai junto: ' + e.anexo.split('/').pop() : 'Sem PDF na pasta: vai só o texto.';
    m.querySelector('#ent-modal-msg').innerHTML = enviosOk ? '' : naoLigado('O envio pelo WhatsApp', '012-envio-entregavel.sql');
    m.querySelector('#ent-modal-ok').disabled = !enviosOk;
    if (!m.open) m.showModal();
    m.querySelector('#ent-modal-para').focus();
  }
  async function confirmarEnvio(m, fechar) {
    const e = entPorId[m.dataset.task];
    const msg = m.querySelector('#ent-modal-msg'), ok = m.querySelector('#ent-modal-ok');
    if (!e) { fechar(); return; }
    const sel = m.querySelector('#ent-modal-para');
    let para = sel.value, nome = sel.value === '__outro' ? '' : (sel.options[sel.selectedIndex].dataset.nome || '');   // I40.e: o nome vem do data-nome, não do rótulo
    if (para === '__outro') {
      para = m.querySelector('#ent-modal-outro').value.replace(/\D/g, '');
      if (para.length < 10 || para.length > 15) { m.querySelector('#ent-modal-outro-l').classList.add('erro'); msg.textContent = 'Número com DDI e DDD, só dígitos (DDI, DDD e número).'; return; }
    }
    const texto = m.querySelector('#ent-modal-texto').value.trim();
    if (!texto) { msg.textContent = 'O texto está vazio.'; return; }
    ok.disabled = true; ok.setAttribute('aria-busy', 'true'); msg.textContent = 'gravando…';
    const { data, error } = await sb.rpc('pedir_envio_entregavel', { p_task_id: e.id, p_conta: e.conta, p_para: para, p_nome: nome || null,
      p_instancia: m.querySelector('#ent-modal-num').value, p_texto: texto, p_anexo: e.anexo || null });
    ok.disabled = false; ok.removeAttribute('aria-busy');
    if (error) { if (/does not exist|não existe|PGRST202|404/i.test(error.message + (error.code || ''))) msg.innerHTML = naoLigado('O envio pelo WhatsApp', '012-envio-entregavel.sql'); else msg.textContent = 'Não foi: ' + motivoErro(error) + '. Tente de novo.'; return; }
    envios = [data, ...envios]; fechar(); desenhar();
  }
  const FORMA_ENT = { documento: 'documento', mensagem: 'mensagem', artefato: 'artefato', pacote: 'pacote' };
  // o: { naLinha } — aberto dentro da linha da triagem (I04): sem título, chips e "Já enviei", que a linha já tem
  function entCartao(e, o = {}) {
    entPorId[e.id] = e;
    const folga = e.folga_dias == null ? 'sem data prometida' : (e.folga_dias < 0 ? `<b style="color:var(--bad)">${folgaTxt(e)}</b>` : folgaTxt(e));
    const pend = acoes.find((a) => a.alvo === 'task' && a.ref === e.id && !a.aplicado_em && !a.erro);
    // 10/11/2026: a mensagem pronta aparece no cartão, versão a versão, com Copiar e WhatsApp (o texto vai preenchido;
    // o contato se escolhe no WhatsApp). Bastidor e notas ("> ") ficam à vista, mas fora do que se copia.
    const m = e.grupo === 'prontos' ? e.mensagem : null;
    let msgHTML = '';
    if (m && m.versoes && m.versoes.length) {
      const bloqueado = envioDe(e.id) && ['pedido', 'na_fila', 'enviado'].includes(envioDe(e.id).estado);
      msgHTML = `<div class="pj-msgpronta">
        ${m.canal ? `<p class="pj-meta">${esc(m.canal)}</p>` : ''}
        ${m.nota ? `<details class="ent-nota" data-k="ent|${esc(e.id)}|nota"><summary>antes de colar</summary><pre>${esc(m.nota)}</pre></details>` : ''}
        ${m.versoes.map((v, i) => {
          const k = e.id + '#' + i; textosEnt[k] = v.texto;
          return `<div class="pj-versao">
            ${m.versoes.length > 1 || v.rotulo !== 'Mensagem' ? `<div class="ent-rotulo">${esc(v.rotulo)}</div>` : ''}
            ${v.nota ? `<div class="ent-vnota">${esc(v.nota)}</div>` : ''}
            <pre>${esc(v.texto)}</pre>
            <div class="acao-botoes"><button type="button" class="sis-btn secundario" data-copiar-texto="${esc(k)}">Copiar</button>
            <button type="button" class="sis-btn whatsapp" data-ent-wa="${esc(k)}"${bloqueado ? ' disabled' : ''}>${m.versoes.length > 1 ? 'Enviar esta' : 'Enviar'}</button></div>
          </div>`;
        }).join('')}
      </div>`;
    } else if (e.texto) textosEnt[e.id] = e.texto.replace(/^[^\n]*\n\s*\n/, '').trim();
    // o caminho é o do entregável (PDF > HTML), não o da mensagem; os dois moram na mesma pasta
    const semArquivo = !e.arquivo && e.forma && e.forma !== 'mensagem';
    const botoes = e.grupo === 'prontos' ? `${msgHTML}<div class="acao-botoes">
        ${e.arquivo ? `<button type="button" class="sis-btn fantasma" data-copiar-caminho="${esc(e.arquivo_windows || '')}">Copiar caminho do ${esc((e.arquivo.split('.').pop() || 'arquivo').toUpperCase())}</button>` : ''}
        <button type="button" class="sis-btn fantasma" data-copiar-caminho="${esc(e.pasta_windows || e.caminho_windows || '')}">Copiar pasta</button>
        ${e.texto && !msgHTML ? `<button type="button" class="sis-btn fantasma" data-copiar-texto="${esc(e.id)}">Copiar texto</button>` : ''}
        ${!acoesOk || o.naLinha ? '' : pend ? `<span class="acao-estado">✓ enviado · salvando (até 2 min) <button type="button" data-desfazer-acao="${pend.id}">desfazer</button></span>` : `<button type="button" class="sis-btn secundario" data-ent-enviado="${esc(e.id)}" data-conta="${esc(e.conta)}">Já enviei</button>`}
        ${o.naLinha || pend ? '' : refazerBotao(e)}
      </div>${envioHTML(e)}<p class="acao-msg neutra" id="msg-${esc(e.id)}"></p>` : e.grupo === 'em_producao' && podeRefazer(e) ? `<div class="acao-botoes">${refazerBotao(e)}</div>` : '';
    const caminho = e.arquivo || e.saida || '';
    return `<article class="sis-card pj-cartao pj-ent">
      ${o.naLinha ? '' : `<div class="pj-tags">${chip(esc(FORMA_ENT[e.forma] || e.forma || ''))}${refazerAberto(e) ? chip('refazer pedido', 'warn') : ''}${e.atrasado ? chip('atrasado', 'bad') : ''}${e.hipotese ? chip('data estimada', 'warn') : ''}</div>
      <header class="pj-cab"><h3>${esc(e.titulo)}</h3></header>`}
      ${refazerHTML(e)}
      <p class="pj-meta">${esc(e.conta)} · para ${esc(e.destinatario || '?')} · ${e.prometido_para ? 'prometido para ' + dataBR(e.prometido_para) + ' · ' : ''}${folga}${e.pronto_em ? ' · pronto ' + dataBR(e.pronto_em) : ''}${e.enviado_em ? ' · enviado ' + dataBR(e.enviado_em) : ''}${e.bloqueio ? ' · ' + esc(e.bloqueio) : ''}</p>
      ${caminho ? `<details class="pj-tec" data-k="ent|${esc(e.id || caminho)}|arquivo"><summary>arquivo (técnico)</summary><button type="button" class="pj-caminho" data-copiar-caminho="${esc(e.arquivo_windows || e.pasta_windows || e.caminho_windows || caminho)}" title="toque para copiar o caminho">${esc(caminho)}</button></details>` : ''}
      ${semArquivo ? '<p class="pj-meta" style="color:var(--bad)">a pasta só tem a mensagem: falta o arquivo do entregável ao lado dela</p>' : ''}
      ${progHTML(e)}
      ${botoes}
      ${rascHTML(e)}
    </article>`;
  }

  // ── progresso e rascunhos: uma tela só para os entregáveis de uma conta, onde o operador acrescenta rascunhos e vê o
  // progresso de cada entregável. Progresso = a etapa da task na esteira (entregaveis.py
  // _etapa). Rascunho: adicionar_rascunho() → public.entregaveis_rascunhos (013-rascunhos.sql) → a VPS
  // (rascunhos_do_painel.py) grava literal no RASCUNHOS.md da pasta do entregável; peça pronta volta para a produção.
  const ETAPAS_ENT = ['Prometido', 'Produzindo', 'Com você', 'Pronto', 'Enviado'];
  function progHTML(e) {
    const et = e.etapa == null ? 0 : e.etapa;
    const cls = et < 0 ? 'descartado' : (e.atrasado || (e.folga_dias != null && e.folga_dias < 0 && et < 4) ? 'atrasado' : '');
    return `<ol class="sis-passos ${cls}" aria-label="Progresso: ${et < 0 ? 'descartado' : ETAPAS_ENT[et]}${cls === 'atrasado' ? ', atrasado' : ''}">${ETAPAS_ENT.map((n, i) => `<li class="${et >= 0 && i < et ? 'feito' : ''}${i === et ? ' atual' : ''}"${i === et ? ' aria-current="step"' : ''}><i></i>${n}</li>`).join('')}</ol>`;
  }
  function rascHTML(e) {
    const doRepo = e.rascunhos || [];
    const pend = rascEnt.filter((r) => r.task_id === e.id && !r.aplicado_em);
    const falhos = pend.filter((r) => r.erro);
    const lista = [...doRepo.map((r) => `<div class="r"><small>${esc(r.quando)} · ${esc(r.id)}${r.revisar ? ' · <b>a revisar depois do refazer</b>' : ''}</small>${esc(r.texto)}</div>`),
      ...pend.filter((r) => !r.erro).map((r) => `<div class="r"><small>${dataHoraRasc(r.criado_em)} · salvando (até 2 min) <button type="button" class="sis-btn fantasma" style="height:22px;min-height:22px;padding:0 6px" data-rasc-desfazer="${r.id}">desfazer</button></small>${esc(r.texto.slice(0, 600))}</div>`),
      ...falhos.map((r) => `<div class="r erro"><small>não salvou: ${esc(r.erro)}</small>${esc(r.texto.slice(0, 300))}</div>`)];
    const n = doRepo.length + pend.length;
    const aviso = e.grupo === 'prontos' ? 'a peça está pronta: com o rascunho, ela volta para a produção e incorpora' : e.grupo === 'enviados' ? 'já enviado: fica registrado na pasta, não reabre' : 'vira insumo da produção';
    return `<div class="pj-rasc"><details data-k="ent|${esc(e.id)}|rasc"${pend.length ? ' open' : ''}><summary>Rascunhos${n ? ` (${n})` : ''} · adicionar</summary>
      ${lista.join('')}
      ${rascOk ? `<textarea id="rasc-${esc(e.id)}" class="sis-input" maxlength="20000" aria-label="Rascunho" placeholder="Escreva o rascunho: ideia, trecho, correção, ordem dos blocos… (${aviso})"></textarea>
      <div class="acao-botoes"><button type="button" class="sis-btn secundario" data-rasc-add="${esc(e.id)}" data-conta="${esc(e.conta)}">Adicionar rascunho</button></div>
      <p class="acao-msg" id="rasc-msg-${esc(e.id)}"></p>` : `<div class="pj-meta">${naoLigado('Adicionar rascunho pela tela', '013-rascunhos.sql')}</div>`}
    </details></div>`;
  }
  const dataHoraRasc = (iso) => { const d = new Date(iso); return `${d.toLocaleDateString('pt-BR')} ${d.toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit' })}`; };
  const dataHoraLead = (iso) => { const d = new Date(iso); return `${d.toLocaleDateString('pt-BR')} ${d.toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit' })}`; };
  // I25 (16/11/2026): o cartão do funil é curto (nome, empresa, há quanto chegou, origem, próximo passo); a ficha e o formulário
  // abrem num dialog; arrastar muda só a etapa (lead_atualizar); Perdido e Descartado entram recolhidos
  const RECOLHIDAS_LEAD = ['perdido', 'descartado'];
  const leadColAbertas = new Set(), leadSalvoEm = {};
  let leadModal = null;
  const ORIGEM_PAGINA = { raiz: 'Página principal', assessoria: 'Assessoria' };
  const origemLead = (l) => { const po = String(l.pagina_origem || '').trim().toLowerCase(); return po ? (ORIGEM_PAGINA[po] || po) : ((l.utm || {}).utm_source || l.como_conheceu || ''); };
  // I25.5: o wa.me quer o número com o país; 10 ou 11 dígitos (DDD + número) ganham o 55
  const waLead = (n) => { let d = String(n || '').replace(/\D/g, ''); if (d.length === 10 || d.length === 11) d = '55' + d; return d ? 'https://wa.me/' + d : ''; };
  const diasDoLead = (iso) => Math.max(0, Math.floor((Date.now() - Date.parse(iso)) / 864e5));
  const chegouTxt = (iso) => { if (!iso) return 'chegada sem data'; const n = diasDoLead(iso); return n === 0 ? 'chegou hoje' : n === 1 ? 'chegou ontem' : `chegou há ${n} dias`; };
  // 17/11/2026 (A09 do PLANO-ATENDENTE-TRAFEGO, 027-leads-canal.sql): o lead do anúncio chega pelo WhatsApp com canal,
  // campanha, anúncio, produto, última mensagem e com quem está. Tudo opcional: o lead do site e o banco sem o 027 não têm.
  const ROT_CANAL = { site: 'Site', whatsapp: 'WhatsApp', formulario_meta: 'Formulário da Meta', manual: 'À mão' };
  const ROT_TEMP = { quente: 'bad', morno: 'warn', frio: '' };
  const ESPERA_RESPOSTA_MIN = 10;   // a mensagem dele sem resposta nossa há mais que isso acende o ponto vermelho
  const haQuanto = (iso) => { const t = Date.parse(iso); if (!isFinite(t)) return ''; const m = Math.max(0, Math.floor((Date.now() - t) / 6e4));
    return m < 1 ? 'agora' : m < 60 ? `há ${m} min` : m < 1440 ? `há ${Math.floor(m / 60)} h` : m < 2880 ? 'há 1 dia' : `há ${Math.floor(m / 1440)} dias`; };
  const duracaoLead = (s) => { s = Number(s); if (s == null || !isFinite(s) || s < 0) return ''; return s < 60 ? `${Math.round(s)} s` : s < 3600 ? `${Math.round(s / 60)} min` : s < 86400 ? `${Math.round(s / 3600)} h` : `${Math.round(s / 86400)} d`; };
  const canalDe = (l) => (l.canal && ROT_CANAL[l.canal] ? l.canal : 'site');
  const anuncioDe = (l) => l.anuncio_nome || (l.anuncio_id ? 'anúncio ' + l.anuncio_id : '');
  const comQuemTxt = (l) => (l.com_quem === 'operador' ? 'com você' : l.com_quem === 'assistente' ? 'com o assistente' : '');
  const esperaNossa = (l) => l.ultima_msg_de === 'lead' && l.com_quem !== 'operador' && !['ganho', 'perdido', 'descartado'].includes(l.etapa)
    && isFinite(Date.parse(l.ultima_msg_em)) && Date.now() - Date.parse(l.ultima_msg_em) > ESPERA_RESPOSTA_MIN * 6e4;
  const valorLead = (l) => (l.valor != null && l.valor !== '' && isFinite(Number(l.valor)) ? brl(Number(l.valor)) : '');
  function leadKCard(l) {
    const orig = origemLead(l), pz = l.proximo_prazo ? diasAte(l.proximo_prazo) : null, cn = canalDe(l);
    const daCampanha = [cn !== 'site' ? ROT_CANAL[cn] : '', l.campanha, anuncioDe(l)].filter(Boolean).join(' · ');
    const prodVal = [l.produto, valorLead(l)].filter(Boolean).join(' · ');
    const ult = l.ultima_msg_trecho ? `${l.ultima_msg_de === 'nos' ? 'nós: ' : ''}“${l.ultima_msg_trecho}”${l.ultima_msg_em ? ' · ' + haQuanto(l.ultima_msg_em).replace(/^há /, '') : ''}` : '';
    const ritmo = [l.respondida_em ? `respondida em ${duracaoLead(l.primeira_resposta_s) || haQuanto(l.respondida_em)}` : (cn !== 'site' && l.ultima_msg_de === 'lead' ? 'sem resposta ainda' : ''),
      l.etapa_desde && cn !== 'site' ? `nesta etapa ${haQuanto(l.etapa_desde)}` : ''].filter(Boolean).join(' · ');
    const espera = esperaNossa(l), temp = l.temperatura && l.temperatura in ROT_TEMP ? l.temperatura : '';
    return `<button type="button" class="sis-kcard lead-k${leadModal === l.id ? ' aberto' : ''}" data-lead-abre="${esc(l.id)}" data-lead-arrasta aria-label="${esc(l.nome)}, ${esc(nomeEtapaLead(l.etapa))}${espera ? ', espera resposta' : ''}. Abrir a ficha; Alt e as setas mudam a etapa">
      <b>${espera ? ponto('vermelho', 'espera resposta nossa') : novoParado(l) ? ponto('amarelo', 'novo há mais de um dia') : ''}<span>${esc(l.nome)}</span>${temp ? `<em class="lead-temp ${ROT_TEMP[temp]}">${esc(temp)}</em>` : ''}</b>
      ${l.empresa || cn === 'site' ? `<small>${esc(l.empresa || 'sem empresa')}</small>` : ''}
      <small>${esc(chegouTxt(l.criado_em))}${cn === 'site' && orig ? ' · ' + esc(orig) : ''}</small>
      ${daCampanha ? `<small class="lead-camp">${esc(daCampanha)}</small>` : ''}
      ${prodVal ? `<small>${esc(prodVal)}</small>` : ''}
      ${ult ? `<small class="lead-ult${espera ? ' venc' : ''}">${esc(ult)}</small>` : ''}
      ${ritmo ? `<small>${esc(ritmo)}</small>` : ''}
      <small class="${classeDias(pz)}">${l.proximo_passo ? esc(l.proximo_passo) + (l.proximo_prazo ? ' · ' + dataBR(l.proximo_prazo) : '') : 'sem próximo passo'}</small>
      ${comQuemTxt(l) ? `<small class="lead-cq${l.com_quem === 'operador' ? ' voce' : ''}">${esc(comQuemTxt(l))}</small>` : ''}
    </button>`;
  }
  // a conversa do lead na ficha (só o que existe; o lead do site sem os campos novos não ganha nada)
  function leadConversaHTML(l, linha) {
    const cn = canalDe(l), an = l.anuncio_nome ? l.anuncio_nome + (l.anuncio_id ? ` (${l.anuncio_id})` : '') : anuncioDe(l);
    const ult = l.ultima_msg_trecho ? `${l.ultima_msg_de === 'nos' ? 'nossa' : 'dele'}${l.ultima_msg_em ? ', ' + haQuanto(l.ultima_msg_em) : ''}: “${l.ultima_msg_trecho}”` : '';
    const resp = l.respondida_em ? `${duracaoLead(l.primeira_resposta_s) || '—'} depois da primeira mensagem (${dataHoraLead(l.respondida_em)})` : (l.ultima_msg_de === 'lead' ? 'ainda sem resposta nossa' : '');
    const corpo = (cn !== 'site' ? linha('Canal', ROT_CANAL[cn]) : '') + linha('Anúncio', an) + linha('Campanha', l.campanha) + linha('Conjunto', l.conjunto)
      + linha('Produto', l.produto) + linha('Valor', valorLead(l)) + linha('Temperatura', l.temperatura) + linha('Primeira mensagem', l.primeira_mensagem && `“${l.primeira_mensagem}”`)
      + linha('Última mensagem', ult) + linha('Respondida em', resp) + linha('Com quem está', comQuemTxt(l)) + (l.etapa_desde ? linha('Nesta etapa', haQuanto(l.etapa_desde)) : '')
      + (l.ficha ? linha('Ficha', 'aberta no Comercial') : '');
    return corpo ? `<div class="lead-conversa">${corpo}</div>` : '';
  }
  function leadFichaHTML(l) {
    const t = l.trava || '', longo = t.length > 240, aberto = !!leadsAbertos[l.id];
    const linha = (rot, v) => v ? `<p class="pj-meta"><b>${rot}</b> ${esc(v)}</p>` : '';
    const utm = l.utm || {}, orig = [utm.utm_source, utm.utm_campaign].filter(Boolean).join(' · ');
    const notas = Array.isArray(l.notas) ? l.notas : [];
    // 15/11/2026: a segunda página (/assessoria/) grava pagina_origem e as respostas próprias dela em extra (019-leads-pagina-origem.sql)
    const po = String(l.pagina_origem || '').trim().toLowerCase(), poRot = po ? (ORIGEM_PAGINA[po] || po) : '';
    const ex = (l.extra && typeof l.extra === 'object' && !Array.isArray(l.extra)) ? l.extra : {};
    const tp = ex.teste_pilares, tpTxt = !tp ? '' : typeof tp === 'object'
      ? (Number(tp.travei) > 0 ? `${Number(tp.travei)} de 5 travaram${Array.isArray(tp.quais) && tp.quais.length ? ': ' + tp.quais.join(', ') : ''}` : 'nenhum travou')
      : String(tp);
    const extraHTML = linha('Tipo de negócio', ex.tipo_negocio) + linha('Já vende', ex.ja_vende) + linha('Quem cuida do marketing', ex.quem_cuida) + linha('Anuncia', ex.anuncia) + linha('Teste dos pilares', tpTxt);
    const wa = waLead(l.whatsapp), salvo = leadSalvoEm[l.id] && Date.now() - leadSalvoEm[l.id] < 2000;
    return `<article class="lead-card" data-lead="${esc(l.id)}">
      <header class="pj-cab"><h3 class="lead-nome" id="lead-modal-t">${esc(l.nome)}</h3>${chip(esc(nomeEtapaLead(l.etapa)))}${poRot ? chip(esc(poRot), po === 'assessoria' ? 'warn' : '') : ''}${canalDe(l) !== 'site' ? chip(esc(ROT_CANAL[canalDe(l)]), 'ok') : ''}${esperaNossa(l) ? chip('espera resposta', 'bad') : ''}</header>
      ${l.empresa ? `<p class="pj-meta"><b>${esc(l.empresa)}</b></p>` : ''}
      ${leadConversaHTML(l, linha)}
      ${linha('Faz', l.atividade)}${linha('Time', l.time_tamanho)}${linha('Faturamento', l.faturamento)}${linha('IAs', l.ias)}${extraHTML}
      ${t ? `<p class="pj-meta"><b>O que trava</b> ${esc(longo && !aberto ? t.slice(0, 240) + '…' : t)}${longo ? ` <button type="button" class="sis-btn fantasma lead-ver" data-lead-ver="${esc(l.id)}">${aberto ? 'recolher' : 'ver tudo'}</button>` : ''}</p>` : ''}
      ${linha('Conheceu por', l.como_conheceu)}${linha('Origem', orig)}
      <p class="pj-meta">Chegou em ${dataHoraLead(l.criado_em)} · ${esc(chegouTxt(l.criado_em))}</p>
      <p class="lead-contato">
        ${wa ? `<a class="sis-btn" href="${esc(wa)}" target="_blank" rel="noopener">WhatsApp</a>` : `<span class="pj-meta">${l.whatsapp_jid ? 'sem número: o WhatsApp entregou só o id oculto; a conversa está no número de automação' : 'sem WhatsApp'}</span>`}
        ${l.email ? `<a class="pj-meta" href="mailto:${esc(l.email)}">${esc(l.email)}</a>` : ''}
      </p>
      <div class="lead-form">
        <label class="sis-campo">Etapa<select class="sis-input" data-lead-campo="etapa">${ETAPAS_LEAD.map(([k, n]) => `<option value="${k}"${k === l.etapa ? ' selected' : ''}>${n}</option>`).join('')}</select></label>
        <label class="sis-campo">Próximo passo<input class="sis-input" type="text" data-lead-campo="proximo" placeholder="O que fazer com este lead" value="${esc(l.proximo_passo || '')}"></label>
        <label class="sis-campo">Prazo<input class="sis-input" type="date" data-lead-campo="prazo" value="${esc(l.proximo_prazo || '')}"></label>
        ${'valor' in l && leadEditarOk ? `<div class="lead-form-l">
          <label class="sis-campo">Valor (R$)<input class="sis-input" type="text" inputmode="decimal" data-lead-campo="valor" placeholder="ex.: 15000" value="${esc(l.valor != null ? String(l.valor).replace(/\.00$/, '') : '')}"></label>
          <label class="sis-campo">Produto<input class="sis-input" type="text" data-lead-campo="produto" maxlength="120" placeholder="o que ele quer comprar" value="${esc(l.produto || '')}"></label>
          <label class="sis-campo">Temperatura<select class="sis-input" data-lead-campo="temperatura">${[['', '—'], ['quente', 'quente'], ['morno', 'morno'], ['frio', 'frio']].map(([k, n]) => `<option value="${k}"${(l.temperatura || '') === k ? ' selected' : ''}>${n}</option>`).join('')}</select></label>
        </div>` : ''}
        <label class="sis-campo">Nota<textarea class="sis-input" data-lead-campo="nota" rows="2" placeholder="Fica no histórico do lead, com a data"></textarea></label>
        <div class="lead-salvar"><button type="button" class="sis-btn primario" data-lead-salvar="${esc(l.id)}">Salvar</button><span class="pj-meta" data-lead-msg role="status">${salvo ? '✓ salvo' : ''}</span></div>
      </div>
      ${notas.length ? `<ul class="lead-notas">${notas.slice().reverse().map((n) => `<li><small>${dataHoraLead(n.em)}</small> ${esc(n.texto)}</li>`).join('')}</ul>` : ''}
    </article>`;
  }
  function leadsHTML() {
    if (!leadsOk) return `<section class="sis-card">${cabCard('Leads')}<div class="pj-meta">${leadsFalta ? naoLigado('A lista de leads', '016-leads.sql', { a: true }) : falhaLeitura('os leads')}</div></section>`;
    leadsMin = Math.floor(Date.now() / 6e4);   // 17/11/2026 (A09): o laço de 30 s redesenha quando o minuto muda
    const lido = leadsLidoEm ? ` · lido às ${new Date(leadsLidoEm).toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit' })}, atualiza sozinho` : '';
    if (!leads.length) return `<section class="sis-card">${cabCard('Leads', lido ? `<span class="sis-card-sub solta">${lido.slice(3)}</span>` : '')}<p class="vazio">Nenhum lead ainda. Eles chegam pelo formulário do site e pelo WhatsApp dos anúncios.</p></section>`;
    const por = (k) => leads.filter((l) => l.etapa === k);
    const sete = Date.now() - 7 * 86400000;
    const n7 = leads.filter((l) => new Date(l.criado_em).getTime() >= sete).length;
    const parados = leads.filter(novoParado).length, esperam = leads.filter(esperaNossa).length;
    const nWa = leads.filter((l) => canalDe(l) === 'whatsapp').length, comVoce = leads.filter((l) => l.com_quem === 'operador' && !['ganho', 'perdido', 'descartado'].includes(l.etapa)).length;
    const canais = nWa ? ` · ${nWa} pelo WhatsApp${comVoce ? ` · ${comVoce} com você` : ''}` : '';
    const topo = `<section class="sis-card">${cabCard('Leads', `<span class="sis-card-sub solta">${n7} nos últimos 7 dias · ${leads.length} no total${canais}${lido}</span>`)}<p class="pj-meta">${ETAPAS_LEAD.map(([k, n]) => `${n} <b>${por(k).length}</b>`).join(' · ')}${esperam ? ` · <b style="color:var(--bad)">${esperam} ${esperam === 1 ? 'espera' : 'esperam'} resposta nossa há mais de ${ESPERA_RESPOSTA_MIN} min</b>` : ''}${parados ? ` · <b style="color:var(--fg)">${parados} ${parados === 1 ? 'novo espera' : 'novos esperam'} há mais de um dia</b>` : ''}</p></section>`;
    const coluna = ([k, nome]) => {
      const aqui = por(k), recolhida = RECOLHIDAS_LEAD.includes(k) && !leadColAbertas.has(k);
      const alterna = RECOLHIDAS_LEAD.includes(k) && aqui.length ? `<button type="button" class="pj-link lead-col-b" data-lead-col="${k}" aria-expanded="${!recolhida}">${recolhida ? 'mostrar' : 'recolher'}</button>` : '';
      const corpo = !aqui.length ? '<div class="sis-vazio-col">nenhum</div>' : recolhida ? `<div class="sis-vazio-col">${aqui.length} ${aqui.length === 1 ? 'recolhido' : 'recolhidos'}</div>` : aqui.map(leadKCard).join('');
      return `<div class="sis-col${recolhida ? ' recolhida' : ''}" data-lead-etapa="${k}"><div class="sis-col-h"><span>${nome}</span>${chip(`<span class="n">${aqui.length}</span>`)}${alterna}</div>${corpo}</div>`;
    };
    const kanban = `<section class="sis-card">${cabCard('Funil de leads', '<span class="sis-card-sub solta">arraste o cartão para mudar a etapa · o clique abre a ficha</span>')}<div class="sis-kanban lead-kanban" data-etapas="leads" aria-label="Etapas do funil de leads">${ETAPAS_LEAD.map(coluna).join('')}</div></section>`;
    return topo + kanban;
  }
  // a ficha do lead num dialog; salvar não fecha: "✓ salvo" por 2 s e a ficha se repinta com o que gravou
  function leadModalEl() {
    let m = document.getElementById('lead-modal');
    if (m) return m;
    m = document.createElement('dialog');
    m.id = 'lead-modal'; m.className = 'sis-modal pj-modal-ficha'; m.setAttribute('aria-labelledby', 'lead-modal-t');
    document.body.appendChild(m);
    m.addEventListener('click', (ev) => {
      if (ev.target.closest('[data-lead-modal-fechar]')) { m.close(); return; }
      if (ev.target !== m) return;
      const r = m.getBoundingClientRect();
      if (ev.clientX < r.left || ev.clientX > r.right || ev.clientY < r.top || ev.clientY > r.bottom) m.close();
    });
    m.addEventListener('close', () => {
      const id = leadModal; leadModal = null;
      document.querySelectorAll('.lead-k.aberto').forEach((el) => el.classList.remove('aberto'));
      const q = m._abriu; m._abriu = null;
      if (q && document.contains(q)) q.focus(); else if (id) document.querySelector(`.lead-k[data-lead-abre="${CSS.escape(id)}"]`)?.focus();
    });
    return m;
  }
  function pintarLeadModal(o = {}) {
    const m = document.getElementById('lead-modal'); if (!m || !m.open || !leadModal) return;
    const l = leads.find((x) => x.id === leadModal); if (!l) { m.close(); return; }
    // o que se digita no formulário não se perde numa leitura de fundo; só o salvar repinta por cima
    const campos = [...m.querySelectorAll('[data-lead-campo]')];
    if (!o.forcar && campos.some((c) => c.dataset.lead0 != null && c.value !== c.dataset.lead0)) return;
    const antes = o.manter ? Object.fromEntries(campos.map((c) => [c.dataset.leadCampo, [c.value, c.dataset.lead0]])) : null;
    const foco = focoDe(document.activeElement, m);
    trocarCorpo(m, `<div class="sis-modal-corpo">${leadFichaHTML(l)}<div class="sis-modal-acoes"><button type="button" class="sis-btn secundario" data-lead-modal-fechar>Fechar</button></div></div>`);
    m.querySelectorAll('[data-lead-campo]').forEach((c) => { c.dataset.lead0 = c.value; if (antes && antes[c.dataset.leadCampo]) { c.value = antes[c.dataset.leadCampo][0]; c.dataset.lead0 = antes[c.dataset.leadCampo][1]; } });
    let f = null; try { f = foco && m.querySelector(foco); } catch (e) {}
    if (f) f.focus({ preventScroll: true });
  }
  function abrirLeadModal(id) {
    if (!leads.some((x) => x.id === id)) return false;
    const m = leadModalEl();
    if (!m.open) m._abriu = document.activeElement;
    leadModal = id;
    document.querySelectorAll('.lead-k').forEach((el) => el.classList.toggle('aberto', el.dataset.leadAbre === id));
    if (!m.open) m.showModal();
    pintarLeadModal({ forcar: true });
    (m.querySelector('[data-lead-campo="proximo"]') || m.querySelector('[data-lead-modal-fechar]')).focus({ preventScroll: true });
    return true;
  }
  // a busca chega no lead (I25.4): vai a Leads e abre a ficha dele
  function abrirLead(id) { if (aba === 'leads') abrirLeadModal(id); else { depois = () => abrirLeadModal(id); location.hash = 'leads'; } }
  // 17/11/2026 (A23, parte de Leads; 028-editar.sql): valor, produto, temperatura e o prazo apagado vão pelo lead_editar, que
  // grava só o que mudou e aceita apagar a data; o resto segue pelo lead_atualizar do 016. Sem o 028 no banco, os campos novos
  // somem na primeira recusa e a tela diz que não está ligado; o que já funcionava continua igual.
  let leadEditarOk = true;
  async function salvarLead(botao) {
    const art = botao.closest('[data-lead]'), id = botao.dataset.leadSalvar, campo = (c) => art.querySelector(`[data-lead-campo="${c}"]`);
    const v = (c) => (campo(c) ? campo(c).value : ''), mudou = (c) => !!campo(c) && campo(c).value !== (campo(c).dataset.lead0 ?? '');
    const msg = art.querySelector('[data-lead-msg]');
    botao.disabled = true; msg.textContent = 'salvando…';
    const editar = leadEditarOk && ((mudou('prazo') && !v('prazo')) || ['valor', 'produto', 'temperatura'].some(mudou));
    let error = null;
    if (editar) {
      const campos = {};
      if (mudou('proximo')) campos.proximo_passo = v('proximo');
      if (mudou('prazo')) campos.proximo_prazo = v('prazo') || null;
      ['valor', 'produto', 'temperatura'].forEach((c) => { if (mudou(c)) campos[c] = v(c) || null; });
      if (v('nota').trim()) campos.nota = v('nota');
      ({ error } = await sb.rpc('lead_editar', { p_id: id, p_campos: campos }));
      if (error && faltaNoBanco(error)) {
        leadEditarOk = false;
        pintarLeadModal({ forcar: true, manter: true });
        const m2 = document.querySelector(`#lead-modal [data-lead="${CSS.escape(id)}"] [data-lead-msg]`);
        if (m2) m2.textContent = 'Valor, produto, temperatura e apagar a data ainda não estão ligados no banco. O resto salva como antes.';
        return;
      }
      if (!error && mudou('etapa')) ({ error } = await sb.rpc('lead_atualizar', { p_id: id, p_etapa: v('etapa'), p_nota: null, p_proximo: null, p_prazo: null }));
    } else {
      ({ error } = await sb.rpc('lead_atualizar', { p_id: id, p_etapa: v('etapa'), p_nota: v('nota') || null, p_proximo: v('proximo'), p_prazo: v('prazo') || null }));
    }
    if (error) { botao.disabled = false; msg.textContent = 'Não salvou: ' + motivoErro(error) + '. Tente de novo.'; return; }
    leadSalvoEm[id] = Date.now();
    await carregarLeads();
    desenhar();
    pintarLeadModal({ forcar: true });
    setTimeout(() => { const s = document.querySelector(`#lead-modal [data-lead="${CSS.escape(id)}"] [data-lead-msg]`); if (s && s.textContent === '✓ salvo') s.textContent = ''; }, 2000);
  }
  // arrastar entre etapas (I25.2): só a etapa vai ao lead_atualizar; o cartão muda de coluna na hora e volta se não salvou
  async function moverLead(id, etapa, desfazendo) {
    const l = leads.find((x) => x.id === id); if (!l || l.etapa === etapa || !ETAPAS_LEAD.some((e) => e[0] === etapa)) return;
    const antes = l.etapa;
    l.etapa = etapa; desenhar();
    const { error } = await sb.rpc('lead_atualizar', { p_id: id, p_etapa: etapa, p_nota: null, p_proximo: null, p_prazo: null });
    if (error) { l.etapa = antes; desenhar(); sis.toast(`Não moveu ${l.nome}: ${motivoErro(error)}. Tente de novo.`, { ms: 7000 }); return; }
    if (desfazendo) { sis.toast('Desfeito'); return; }
    sis.toast(`${l.nome}: ${nomeEtapaLead(etapa)}${RECOLHIDAS_LEAD.includes(etapa) && !leadColAbertas.has(etapa) ? ' (coluna recolhida)' : ''}`, { acao: 'Desfazer', aoClicar: () => moverLead(id, antes, true) });
  }
  const leadArrasto = sis.arrastar({ item: '.lead-k[data-lead-arrasta]', alvo: '[data-lead-etapa]', rolar: '.lead-kanban', ignorar: 'a, input, select, textarea, label',
    aoSoltar: (el, col) => moverLead(el.dataset.leadAbre, col.dataset.leadEtapa) });
  // o único cartão tracejado do sistema (3.6): abre o formulário do novo entregável; sem conta no filtro, a conta se escolhe nele
  function novoEntHTML() {
    if (!novoAberto) return `<button type="button" class="sis-add" data-novo-ent aria-expanded="false"><span class="mais" aria-hidden="true">+</span><span><b>Novo entregável</b>: o rascunho vira task e a esteira da nuvem produz na próxima rodada</span></button>`;
    const pend = rascEnt.filter((r) => !r.task_id && (!conta || r.conta === conta) && !r.aplicado_em);
    const feitos = rascEnt.filter((r) => !r.task_id && (!conta || r.conta === conta) && r.aplicado_em && r.task_criada).slice(0, 5);
    const contas = (dados.contas || []).filter((c) => c.ativa).map((c) => c.conta);
    return `<section class="sis-card pj-novo">${cabCard(`Novo entregável${conta ? ' para ' + esc(conta) : ''}`, '<button type="button" class="sis-btn fantasma" data-novo-ent aria-expanded="true">Fechar</button>')}
      ${rascOk ? `<div class="pj-novo-l${conta ? '' : ' tres'}">
          ${conta ? '' : `<label class="sis-campo">Conta<select id="novo-ent-conta"><option value="">escolha…</option>${contas.map((c) => `<option value="${esc(c)}">${esc(c)}</option>`).join('')}</select></label>`}
          <label class="sis-campo">O que é<input id="novo-ent-tit" maxlength="200" placeholder="vira o título da task"></label>
          <label class="sis-campo">Prometido para<input id="novo-ent-prazo" type="date"></label></div>
        <label class="sis-campo">Rascunho<textarea id="novo-ent-txt" maxlength="20000" placeholder="O que deve conter, de onde vem, para quem é. Vira insumo e a esteira da nuvem produz na próxima rodada."></textarea></label>
        <div class="acao-botoes"><button type="button" class="sis-btn primario" data-rasc-novo="${esc(conta)}">Criar com este rascunho</button></div>
        <p class="acao-msg" id="novo-ent-msg"></p>` : `<div class="pj-meta">${naoLigado('Criar entregável pela tela', '013-rascunhos.sql')}</div>`}
      ${pend.map((r) => `<p role="status" class="ent-envio${r.erro ? ' erro' : ''}">${r.erro ? `não foi: ${esc(r.erro)}` : '✓ salvando (até 2 min)'} · <b>${esc(r.titulo || '')}</b>${conta ? '' : ' · ' + esc(r.conta || '')} ${r.erro ? '' : `<button type="button" data-rasc-desfazer="${r.id}">desfazer</button>`}</p>`).join('')}
      ${feitos.map((r) => `<p role="status" class="ent-envio ok">criado ${esc(r.task_criada)} · ${esc(r.titulo || '')}</p>`).join('')}
    </section>`;
  }
  // ── triagem dos prontos (16/11/2026, PLANO-ITERACAO-SISTEMA I04) ─────────────────────────────────────────────
  // "Prontos" é uma lista curta, agrupada por conta e ordenada por atraso: Enviar (o modal de sempre, nada sai sem o
  // clique de confirmação) · Já enviei · Não vale mais (segundo clique) · Adiar. Clicar na linha abre o cartão no lugar.
  // Em lote: uma chamada registrar_acao por item (registrarLote). Adiar = nova_data na task.
  const entSel = new Set(), entAbertos = new Set();
  let entFiltro = { atrasados: false, semArquivo: false, forma: '' };
  const alvoEnt = (e) => alvoDe('task', e.conta, e.id, null, e.titulo);
  const atrasoEnt = (e) => (e.folga_dias != null && e.folga_dias < 0 ? -e.folga_dias : 0);
  // unslop D5 (Entregáveis, 04/12/2026): o número cola no substantivo (espaço que não quebra, U+00A0): '1' nunca fica sozinho no fim da linha
  const plural = (n, um, varios) => `${n}\u00a0${n === 1 ? um : varios}`;
  const folgaTxt = (e) => e.folga_dias == null ? 'sem data prometida' : e.folga_dias < 0 ? `${plural(-e.folga_dias, 'dia', 'dias')} atrasado`
    : e.folga_dias === 0 ? 'vence hoje' : `${plural(e.folga_dias, 'dia', 'dias')} de folga`;
  const semArquivoEnt = (e) => !e.arquivo && !!e.forma && e.forma !== 'mensagem';
  const ROT_ENT = { feito: 'enviado', descartar: 'não vale mais', nova_data: 'adiado', nota: 'nota', refazer: 'refazer pedido' };
  // ── Refazer: um botão na tela para o operador mandar refazer; registrar_acao
  // task · refazer, com o que está ruim na nota (025-acao-refazer.sql); a VPS (acoes_do_painel.py) guarda a versão anterior,
  // escreve o pedido no topo da task e a devolve à fila, na frente. Até o payload novo chegar, a página já a mostra em Produzindo.
  let refazerOk = true;
  const refazerAcao = (e) => (acoesOk ? acoes.find((a) => a.alvo === 'task' && a.ref === e.id && a.acao === 'refazer') : null);
  // o pedido feito por aqui que o payload ainda não mostra (pendente, ou aplicado depois de o payload ser gerado)
  const refazerDe = (e) => { const a = refazerAcao(e); return a && !a.erro && (!a.aplicado_em || Date.parse(a.aplicado_em) > (geradoMs() || 0)) ? a : null; };   // geradoMs: o do núcleo
  const refazerAberto = (e) => !!refazerDe(e) || !!(e.refazer && e.refazer.estado === 'aberto');
  const envioPreso = (e) => { const x = envioDe(e.id); return !!(x && ['pedido', 'na_fila', 'enviado'].includes(x.estado)); };
  // Produzindo (1), Com você (2) e Pronto (3); o que já foi enviado ou está saindo pelo WhatsApp não volta
  const podeRefazer = (e) => acoesOk && e.grupo !== 'enviados' && e.etapa >= 1 && e.etapa <= 3 && !envioPreso(e) && !(refazerDe(e) && !refazerDe(e).aplicado_em);
  const refazerBotao = (e) => !podeRefazer(e) ? '' : refazerOk
    ? `<button type="button" class="sis-btn fantasma" data-ent-refazer="${esc(e.id)}" aria-label="Refazer: dizer o que está ruim e devolver à produção">Refazer</button>`
    : '<button type="button" class="sis-btn fantasma" disabled title="Falta atualizar o banco para o Refazer funcionar">Refazer: ainda não está ligado no banco</button>';
  // o pedido no cartão: o texto dele, quando foi, e o estado (salvando, na fila)
  function refazerHTML(e) {
    const a = refazerAcao(e), rf = refazerDe(e), p = e.refazer && e.refazer.estado === 'aberto' ? e.refazer : null;
    if (a && a.erro && !rf && !p) return `<p class="acao-msg" role="status">O pedido de refazer não salvou: ${esc(a.erro)}. Tente de novo.</p>`;
    const txt = rf ? rf.nota : p ? p.motivo : '';
    if (!txt) return '';
    const est = rf && !rf.aplicado_em ? `<span class="acao-estado" role="status">✓ salvando (até 2 min) <button type="button" data-desfazer-acao="${rf.id}">desfazer</button></span>`
      : `<span class="acao-estado" role="status">✓ na fila da produção, na frente${p && p.quando ? ' · pedido em ' + esc(p.quando) : ''}</span>`;
    return `<div class="ent-refazer-p"><b>Você pediu para refazer:</b><p>${esc(txt)}</p>${est}</div>`;
  }
  function refazerModal() {
    let m = document.getElementById('ent-refazer');
    if (m) return m;
    m = document.createElement('dialog');
    m.id = 'ent-refazer'; m.className = 'sis-modal'; m.setAttribute('aria-labelledby', 'ent-refazer-t');
    m.innerHTML = `<div class="sis-modal-corpo">
      <h3 id="ent-refazer-t">Refazer</h3>
      <p class="sis-modal-sub" id="ent-refazer-sub"></p>
      <label class="sis-campo">O que está ruim e como deve ficar<textarea id="ent-refazer-txt" maxlength="2000" required aria-required="true" placeholder="Ex.: a letra está pequena e os slides estão cheios. Um slide por ideia, fonte grande, e a taxa no slide 3."></textarea></label>
      <p class="sis-modal-nota">A peça volta para a produção, na frente da fila, e quem refaz lê isto primeiro. A versão de agora fica guardada. Nada é enviado a ninguém.</p>
      <div class="sis-modal-msg" id="ent-refazer-msg" role="status"></div>
      <div class="sis-modal-acoes"><button type="button" class="sis-btn secundario" id="ent-refazer-cancelar">Cancelar</button><button type="button" class="sis-btn primario" id="ent-refazer-ok">Mandar refazer</button></div>
    </div>`;
    document.body.appendChild(m);
    const fechar = () => { if (m.open) m.close(); };
    m.addEventListener('click', (ev) => {
      if (ev.target !== m) return;
      const r = m.getBoundingClientRect();
      if (ev.clientX < r.left || ev.clientX > r.right || ev.clientY < r.top || ev.clientY > r.bottom) fechar();
    });
    m.addEventListener('close', () => { m.dataset.task = ''; const q = m._abriu; m._abriu = null; if (q && document.contains(q)) q.focus(); });
    m.querySelector('#ent-refazer-cancelar').addEventListener('click', fechar);
    m.querySelector('#ent-refazer-txt').addEventListener('input', () => { m.querySelector('#ent-refazer-msg').textContent = ''; });
    m.querySelector('#ent-refazer-txt').addEventListener('keydown', (ev) => { if (ev.key === 'Enter' && (ev.ctrlKey || ev.metaKey)) { ev.preventDefault(); confirmarRefazer(m, fechar); } });
    m.querySelector('#ent-refazer-ok').addEventListener('click', () => confirmarRefazer(m, fechar));
    return m;
  }
  function abrirRefazer(id, quem) {
    const e = entPorId[id]; if (!e) return;
    const m = refazerModal();
    m._abriu = quem || document.activeElement;
    if (m.dataset.task !== id) m.querySelector('#ent-refazer-txt').value = '';
    m.dataset.task = id;
    m.querySelector('#ent-refazer-sub').textContent = `${e.titulo} · ${e.conta}`;
    m.querySelector('#ent-refazer-msg').innerHTML = refazerOk ? '' : naoLigado('Refazer pela tela', '025-acao-refazer.sql');
    m.querySelector('#ent-refazer-ok').disabled = !refazerOk;
    if (!m.open) m.showModal();
    m.querySelector('#ent-refazer-txt').focus();
  }
  async function confirmarRefazer(m, fechar) {
    const e = entPorId[m.dataset.task];
    const msg = m.querySelector('#ent-refazer-msg'), ok = m.querySelector('#ent-refazer-ok'), campo = m.querySelector('#ent-refazer-txt');
    if (!e) { fechar(); return; }
    if (ok.disabled) return;
    const texto = campo.value.trim();
    if (!texto) { msg.textContent = 'Escreva o que está ruim e como deve ficar: é a primeira coisa que a produção vai ler.'; campo.focus(); return; }
    const x = alvoEnt(e);
    ok.disabled = true; ok.setAttribute('aria-busy', 'true'); msg.textContent = 'gravando…';
    let r;
    try { r = await sb.rpc('registrar_acao', { p_alvo: 'task', p_conta: x.pasta, p_ref: e.id, p_prazo: null, p_acao: 'refazer', p_valor: null, p_nota: texto }); } catch (er) { r = { error: er }; }
    ok.removeAttribute('aria-busy');
    if (!r || r.error || !r.data) {
      const er = r && r.error;
      if (recusaReabrir(er) || faltaNoBanco(er)) {   // o banco de antes do 025: a restrição recusa (23514)
        refazerOk = false;
        msg.innerHTML = naoLigado('Refazer pela tela', '025-acao-refazer.sql', { depois: 'O que você escreveu continua aqui; copie antes de fechar.' });
        desenhar();
        return;
      }
      ok.disabled = false; msg.textContent = 'Não salvou: ' + motivoErro(er) + '. Tente de novo.';
      return;
    }
    const d = r.data;
    acoes = [d, ...acoes.filter((a) => a.aplicado_em || a.erro || chaveAcao(a) !== x.k)];
    resolvidosSessao.add(x.k); delete errosLinha[x.k]; entAbertos.delete(e.id); entSel.delete(e.id);
    ok.disabled = false; msg.textContent = ''; campo.value = '';
    fechar(); desenhar();
    sis.toast('Voltou para a produção, na frente da fila', { acao: 'Desfazer', aoClicar: () => desfazerAcao(d.id), ms: 8000 });
  }
  // a última ação da linha: o que ficou (salvando, salvo, não salvou); nota sozinha não trata
  // um Refazer antigo, que o payload já mostra (a peça voltou pronta), não trata a linha nova
  const acaoEnt = (e) => { const a = acoesOk ? ultimaAcao(alvoEnt(e)) : null; return a && a.acao === 'refazer' && !refazerDe(e) ? null : a; };
  const tratadoEnt = (e) => { const a = acaoEnt(e); return !!(a && !a.erro && a.acao !== 'nota'); };
  function estadoLinhaHTML(x, rot) {
    const a = ultimaAcao(x); if (!a) return '';
    const o = (rot[a.acao] || ROT[a.acao] || a.acao) + (a.acao === 'nova_data' ? ' para ' + dataBR(a.valor) : '');
    if (a.erro) return `<span class="acao-estado erro" role="status">não salvou: ${esc(a.erro)} · <button type="button" data-acao-repetir="${a.id}">tentar de novo</button></span>`;
    if (!a.aplicado_em) return `<span class="acao-estado" role="status">✓ ${esc(o)} · salvando (até 2 min) <button type="button" data-desfazer-acao="${a.id}">desfazer</button></span>`;
    return `<span class="acao-estado" role="status">✓ ${esc(o)} · salvo</span>`;
  }
  function entLinhaHTML(e) {
    entPorId[e.id] = e;
    const x = alvoEnt(e);
    const versoes = (e.mensagem && e.mensagem.versoes) || [];
    versoes.forEach((v, i) => { textosEnt[e.id + '#' + i] = v.texto; });
    if (!versoes.length && e.texto) textosEnt[e.id] = e.texto.replace(/^[^\n]*\n\s*\n/, '').trim();
    const chaveEnvio = versoes.length ? e.id + '#0' : e.id;
    return comLinha(x.k, (id) => {
      const a = acaoEnt(e), trat = !!(a && !a.erro && a.acao !== 'nota');
      const risc = trat && (a.acao === 'feito' || a.acao === 'descartar');
      if (trat) entSel.delete(e.id);
      const env = envioDe(e.id), bloqueado = !!(env && ['pedido', 'na_fila', 'enviado'].includes(env.estado));
      const ab = entAbertos.has(e.id), atr = atrasoEnt(e);
      const envTxt = env ? (env.estado === 'pedido' && !env.processado_em ? 'envio pedido' : env.estado === 'na_fila' ? 'na fila do WhatsApp' : env.estado === 'enviado' ? 'enviado pelo WhatsApp' : env.estado === 'falhou' ? 'o envio falhou' : '') : '';
      const meta = [`para ${esc(e.destinatario || '?')}`, e.prometido_para ? `prometido ${dataBR(e.prometido_para)}` : '',
        `<span class="${atr ? 'ent-atraso' : ''}">${esc(folgaTxt(e))}</span>`, e.hipotese ? chip('data estimada', 'warn') : '',
        semArquivoEnt(e) ? '<span class="ent-atraso">sem o arquivo</span>' : '', envTxt ? esc(envTxt) : ''].filter(Boolean).join(' · ');
      let acoesH;
      if (!acoesOk) acoesH = `<button type="button" class="sis-btn secundario" data-ent-wa="${esc(chaveEnvio)}"${bloqueado ? ' disabled' : ''}>Enviar</button>`;
      else if (trat) acoesH = estadoLinhaHTML(x, ROT_ENT);
      else acoesH = `${errosLinha[x.k] ? `<span class="acao-estado erro" role="status">não salvou: ${esc(errosLinha[x.k])}</span>` : ''}
        <button type="button" class="sis-btn secundario" data-ent-wa="${esc(chaveEnvio)}"${bloqueado ? ' disabled' : ''} aria-label="Enviar pelo WhatsApp (abre a confirmação)">Enviar</button>
        <button type="button" class="sis-btn fantasma" data-ent-ja="${esc(e.id)}">Já enviei</button>
        <button type="button" class="sis-btn fantasma" data-ent-nao="${esc(e.id)}">Não vale mais</button>
        ${refazerBotao(e)}
        <details class="ent-adiar" data-k="ent|adiar|${esc(e.id)}"><summary aria-label="Adiar: escolher para quando">Adiar</summary><div class="ent-adiar-m">
          <button type="button" data-ent-adiar="3" data-ent="${esc(e.id)}">+3 dias</button><button type="button" data-ent-adiar="7" data-ent="${esc(e.id)}">+7 dias</button>
          <button type="button" data-data-chave="${esc(x.k)}">escolher a data…</button></div></details>`;
      return `<li class="ent-l${risc ? ' riscada' : ''}" data-linha="${id}" data-ent-linha="${esc(e.id)}">
        <label class="ent-sel-alvo"><input type="checkbox" class="ent-sel" data-ent-sel="${esc(e.id)}" aria-label="Selecionar ${esc(e.titulo)}"${entSel.has(e.id) ? ' checked' : ''}${trat || !acoesOk ? ' disabled' : ''}></label>
        <div class="ent-l-t" data-ent-abre="${esc(e.id)}" role="button" tabindex="0" aria-expanded="${ab}" title="${ab ? 'fechar o cartão' : 'abrir o cartão: mensagem, arquivo, progresso e rascunhos'}">
          <div class="pj-2l ent-tit">${esc(e.titulo)}</div><small>${chip(esc(FORMA_ENT[e.forma] || e.forma || 'peça'))} ${meta}</small></div>
        <div class="ent-l-a">${acoesH}</div>
        ${ab ? `<div class="ent-l-extra">${entCartao(e, { naLinha: true })}</div>` : ''}</li>`;
    });
  }
  function entregaveisHTML() {
    // o Refazer pedido aqui e ainda não visto no payload já aparece em Produzindo (refazerDe)
    const todos = (dados.entregaveis || []).map((e) => (refazerDe(e) && e.grupo !== 'enviados' ? Object.assign({}, e, { grupo: 'em_producao', etapa: 1 }) : e));
    const lista = todos.filter((e) => !conta || e.conta === conta);
    let resumoConta = '';
    if (conta) {
      const vivos = lista.filter((e) => e.etapa >= 0);
      const conta_ = (f) => vivos.filter(f).length;
      const pct = vivos.length ? Math.round(100 * vivos.reduce((s, e) => s + e.etapa, 0) / (4 * vivos.length)) : 0;
      const atras = conta_((e) => e.etapa < 4 && (e.atrasado || (e.folga_dias != null && e.folga_dias < 0)));
      resumoConta = `<section class="sis-card sis-stats pj-stats" aria-label="Andamento de ${esc(conta)}">
        <div><b>${pct}%</b><span>andamento de ${vivos.length} entregáveis</span><div class="sis-prog${pct >= 100 ? ' cheia' : ''}" aria-hidden="true"><i style="width:${pct}%"></i></div></div>
        <div><b>${conta_((e) => e.etapa <= 2)}</b><span>prometidos ou em produção</span></div>
        <div><b>${conta_((e) => e.etapa === 3)}</b><span>prontos para enviar</span></div>
        <div><b>${conta_((e) => e.etapa === 4)}</b><span>enviados (30 dias)</span></div>
        <div><b>${atras}</b>${atras ? chip('atrasados', 'bad ponto') : '<span>atrasados</span>'}</div></section>`;
    }
    // 1 · o resumo fixo e os filtros rápidos
    const prontos = lista.filter((e) => e.grupo === 'prontos');
    const nAtras = prontos.filter((e) => atrasoEnt(e) > 0).length, maisVelho = Math.max(0, ...prontos.map(atrasoEnt));
    const formas = [...new Set(prontos.map((e) => e.forma).filter(Boolean))].sort();
    const pill = (attr, on, txt) => `<button type="button" class="sis-pill" ${attr} aria-pressed="${on}">${txt}</button>`;
    const filtros = prontos.length ? `<div class="ent-filtros" role="group" aria-label="Filtrar os prontos">
        ${nAtras || entFiltro.atrasados ? pill('data-ent-filtro="atrasados"', entFiltro.atrasados, `atrasados ${chip(`<span class="n">${nAtras}</span>`)}`) : ''}
        ${prontos.some(semArquivoEnt) || entFiltro.semArquivo ? pill('data-ent-filtro="semArquivo"', entFiltro.semArquivo, `sem arquivo ${chip(`<span class="n">${prontos.filter(semArquivoEnt).length}</span>`)}`) : ''}
        ${formas.length > 1 ? formas.map((f) => pill(`data-ent-forma="${esc(f)}"`, entFiltro.forma === f, esc(FORMA_ENT[f] || f))).join('') : ''}</div>` : '';
    const resumo = `<section class="sis-card ent-resumo-c"><div class="ent-resumo">
        <h2>${prontos.length ? `${plural(prontos.length, 'pronto esperando você', 'prontos esperando você')}${nAtras ? ` <span class="r">· ${plural(nAtras, 'atrasado', 'atrasados')} · o mais atrasado há ${plural(maisVelho, 'dia', 'dias')}</span>` : ' <span class="r">· nenhum atrasado</span>'}` : 'Nenhum entregável pronto esperando você'}</h2>
        ${filtros}</div>
        ${prontos.length ? '<p class="ent-nota-p">Enviar manda pelo WhatsApp, do número da Continuum, depois de você confirmar. Se você mandou do seu número, marque Já enviei.</p>' : ''}</section>`;
    // 2 · os grupos por conta, o mais atrasado em cima
    const passa = (e) => (!entFiltro.atrasados || atrasoEnt(e) > 0) && (!entFiltro.semArquivo || semArquivoEnt(e)) && (!entFiltro.forma || e.forma === entFiltro.forma);
    const porConta = {};
    prontos.filter(passa).forEach((e) => { (porConta[e.conta] = porConta[e.conta] || []).push(e); });
    const ordemLinha = (a, b) => atrasoEnt(b) - atrasoEnt(a) || String(a.pronto_em || '').localeCompare(String(b.pronto_em || '')) || String(a.titulo).localeCompare(String(b.titulo));
    const grupos = Object.entries(porConta).map(([nome, es]) => ({ nome, es: es.sort(ordemLinha), pior: Math.max(0, ...es.map(atrasoEnt)) }))
      .sort((a, b) => b.pior - a.pior || b.es.length - a.es.length || a.nome.localeCompare(b.nome));
    const grupoHTML = (g) => {
      const idade = Math.max(0, ...g.es.map((e) => diasDesde(e.pronto_em) || 0));
      const livres = g.es.filter((e) => !tratadoEnt(e)), todosSel = livres.length > 0 && livres.every((e) => entSel.has(e.id));
      return `<section class="sis-card ent-g" data-ent-grupo="${esc(g.nome)}"><header class="ent-g-h"><h3>${esc(g.nome)}</h3>
          <span class="pj-meta">${plural(g.es.length, 'pronto', 'prontos')}${idade ? ` · o mais velho há ${plural(idade, 'dia', 'dias')}` : ''}${g.pior ? ` · ${plural(g.es.filter((e) => atrasoEnt(e) > 0).length, 'atrasado', 'atrasados')}` : ''}</span>
          ${acoesOk && livres.length > 1 ? `<button type="button" class="sis-btn fantasma ent-todos" data-ent-todos="${esc(g.nome)}" aria-pressed="${todosSel}">${todosSel ? 'tirar a seleção' : `selecionar todos de ${esc(g.nome)}`}</button>` : ''}</header>
        <ul class="ent-lista">${g.es.map(entLinhaHTML).join('')}</ul></section>`;
    };
    const lote = `<div id="ent-lote-w">${entLoteHTML()}</div>`;
    const listaProntos = grupos.length ? grupos.map(grupoHTML).join('') : prontos.length ? vazio('Nenhum pronto com este filtro.', 'Limpe o filtro para ver os prontos das outras contas.') : '';
    // 3 · o resto, recolhido, com a contagem
    const recolhido = (g, titulo, nota) => {
      const itens = lista.filter((e) => e.grupo === g && !(g === 'em_producao' && refazerAberto(e)));
      return `<section class="sis-card ent-sec"><details data-k="ent|sec|${g}"><summary><h2>${titulo}</h2>${chip(`<span class="n">${itens.length}</span>`)}${nota ? `<small>${nota}</small>` : ''}</summary>
        ${itens.length ? `<div class="pj-cartoes">${itens.map((e) => entCartao(e)).join('')}</div>` : vazio('Nada neste grupo agora.')}</details></section>`;
    };
    // o que você mandou refazer fica à vista, aberto, logo abaixo dos prontos
    const refeitos = lista.filter((e) => e.grupo === 'em_producao' && refazerAberto(e));
    const blocoRefazer = refeitos.length ? `<section class="sis-card ent-sec ent-refazer-sec" aria-label="Voltaram para refazer"><div class="ent-refazer-h"><h2>Voltaram para refazer</h2>${chip(`<span class="n">${refeitos.length}</span>`, 'warn')}<small>na frente da fila: a próxima rodada da produção pega estes primeiro</small></div>
        <div class="pj-cartoes">${refeitos.map((e) => entCartao(e)).join('')}</div></section>` : '';
    return resumoConta + resumo + listaProntos + lote + blocoRefazer + `<div class="${novoAberto ? '' : 'pj-cartoes'}">${novoEntHTML()}</div>` +
      recolhido('em_producao', 'Em produção e prometidos', 'a produção roda três vezes por dia: 04h30, 07h30 e 13h30') +
      recolhido('enviados', 'Enviados', 'últimos 30 dias');
  }
  // a barra de lote: só existe com seleção; marcar uma caixa troca só a barra e o botão do grupo, sem redesenhar a tela
  function entLoteHTML() {
    const sel = [...entSel].filter((id) => entPorId[id] && !tratadoEnt(entPorId[id]));
    return sel.length ? `<div class="ent-lote" role="region" aria-label="Ação em lote"><b>${plural(sel.length, 'selecionado', 'selecionados')}</b>
        <button type="button" class="sis-btn secundario" data-ent-lote="feito">Já enviei</button>
        <button type="button" class="sis-btn fantasma" data-ent-lote="descartar">Não vale mais</button>
        <button type="button" class="sis-btn fantasma" data-ent-lote="d7">Adiar 7 dias</button>
        <button type="button" class="sis-btn fantasma" data-ent-lote="limpar">Limpar a seleção</button></div>` : '';
  }
  function entSelMudou() {
    const w = document.getElementById('ent-lote-w'); if (!w) { desenhar(); return; }
    w.innerHTML = entLoteHTML();
    document.querySelectorAll('button[data-ent-todos]').forEach((b) => {
      const es = (dados.entregaveis || []).filter((e) => e.grupo === 'prontos' && e.conta === b.dataset.entTodos && !tratadoEnt(e));
      const todos = es.length > 0 && es.every((e) => entSel.has(e.id));
      b.setAttribute('aria-pressed', String(todos)); b.textContent = todos ? 'tirar a seleção' : 'selecionar todos de ' + b.dataset.entTodos;
    });
  }
  // as ações da triagem: linha (Já enviei, Não vale mais, Adiar), lote, filtro, seleção, abrir o cartão
  async function entAcao(b) {
    if (b.dataset.entJa) { entEnviado(b); return; }
    if (b.dataset.entRefazer) { abrirRefazer(b.dataset.entRefazer, b); return; }
    if (b.dataset.entNao) {
      const e = entPorId[b.dataset.entNao]; if (!e) return;
      if (!b.dataset.armado) { armar(b, 'Confirmar: não vale mais', 'Não vale mais', { campo: true, ms: 8000 }); const c = b.nextElementSibling; if (c && c.matches('input.ent-porque')) c.focus(); return; }
      const c = b.nextElementSibling, nota = c && c.matches('input.ent-porque') ? c.value.trim() : '';
      b.disabled = true;
      const r = await registrarDireto(alvoEnt(e).k, 'descartar', null, nota ? 'não vale mais: ' + nota : 'não vale mais', { fala: 'Marcado: não vale mais' });
      if (!r && document.contains(b)) b.disabled = false;
      return;
    }
    if (b.dataset.entAdiar) {
      const e = entPorId[b.dataset.ent]; if (!e) return;
      const n = Number(b.dataset.entAdiar), base = e.prometido_para && e.prometido_para > hoje() ? e.prometido_para : hoje();
      const v = sis.soma(base, n);
      await registrarDireto(alvoEnt(e).k, 'nova_data', v, null, { fala: 'Adiado para ' + dataBR(v) });
      return;
    }
    if (b.dataset.entLote) {
      const q = b.dataset.entLote;
      if (q === 'limpar') { entSel.clear(); document.querySelectorAll('input[data-ent-sel]').forEach((c) => { c.checked = false; }); entSelMudou(); return; }
      const es = [...entSel].map((id) => entPorId[id]).filter((e) => e && !tratadoEnt(e));
      if (!es.length) return;
      if (q === 'descartar' && !b.dataset.armado) { armar(b, `Confirmar: ${plural(es.length, 'não vale mais', 'não valem mais')}`, 'Não vale mais'); return; }
      b.closest('.ent-lote').querySelectorAll('button').forEach((x) => { x.disabled = true; });
      const v = sis.soma(hoje(), 7);
      const o = q === 'feito' ? { nota: 'entregável enviado', fala: (n) => `${plural(n, 'marcado', 'marcados')} como enviado${n === 1 ? '' : 's'}` }
        : q === 'descartar' ? { nota: 'não vale mais', fala: (n) => `${plural(n, 'marcado', 'marcados')}: não vale${n === 1 ? '' : 'm'} mais` }
        : { valor: v, fala: (n) => `${plural(n, 'adiado', 'adiados')} para ${dataBR(v)}` };
      await registrarLote(es.map((e) => alvoEnt(e).k), q === 'd7' ? 'nova_data' : q, o);
      return;
    }
    if (b.dataset.entFiltro) { entFiltro[b.dataset.entFiltro] = !entFiltro[b.dataset.entFiltro]; desenhar(); return; }
    if (b.dataset.entForma !== undefined) { entFiltro.forma = entFiltro.forma === b.dataset.entForma ? '' : b.dataset.entForma; desenhar(); return; }
    if (b.dataset.entTodos) {
      const es = (dados.entregaveis || []).filter((e) => e.grupo === 'prontos' && e.conta === b.dataset.entTodos && !tratadoEnt(e));
      const todos = es.every((e) => entSel.has(e.id));
      es.forEach((e) => (todos ? entSel.delete(e.id) : entSel.add(e.id)));
      document.querySelectorAll('input[data-ent-sel]').forEach((c) => { c.checked = entSel.has(c.dataset.entSel); });
      entSelMudou(); return;
    }
  }
  function entAlternar(id) {
    if (entAbertos.has(id)) entAbertos.delete(id); else entAbertos.add(id);
    const e = entPorId[id]; if (e) atualizarLinhas(alvoEnt(e).k);
    const t = document.querySelector(`[data-ent-abre="${CSS.escape(id)}"]`); if (t) t.focus({ preventScroll: true });
  }
  async function rascAdicionar(contaR, taskId, titulo, texto, prazo, msgEl, btn) {
    if (!taskId && !contaR) { if (msgEl) msgEl.textContent = 'Escolha a conta.'; return false; }
    if (!texto.trim()) { if (msgEl) msgEl.textContent = 'O rascunho está vazio.'; return false; }
    if (!taskId && !titulo.trim()) { if (msgEl) msgEl.textContent = 'Dê um título ao entregável novo.'; return false; }
    btn.disabled = true; if (msgEl) { msgEl.classList.add('neutra'); msgEl.textContent = 'gravando…'; }
    const { data, error } = await sb.rpc('adicionar_rascunho', { p_conta: contaR, p_task_id: taskId || null, p_titulo: titulo || null, p_texto: texto, p_prazo: prazo || null });
    btn.disabled = false;
    if (error) { if (msgEl) { msgEl.classList.remove('neutra'); if (/does not exist|não existe|PGRST202|404/i.test(error.message + (error.code || ''))) msgEl.innerHTML = naoLigado('Adicionar rascunho pela tela', '013-rascunhos.sql'); else msgEl.textContent = 'Não gravou: ' + motivoErro(error) + '. Tente de novo.'; } return false; }
    rascEnt = [data, ...rascEnt]; desenhar(); return true;
  }
  if (!window.__entRascLigado) {
    window.__entRascLigado = true;
    // Despachante (I12): Aprovar, Descartar, Tentar de novo e o lote de "Em revisão"
    document.addEventListener('click', (ev) => {
      const b = ev.target.closest('button[data-dp-aprovar],button[data-dp-descartar],button[data-dp-reabrir],button[data-dp-velhas],button[data-dp-lote],button[data-dp-limpar]');
      if (b && !b.disabled) dpAcao(b);
    });
    // triagem (I04): as pílulas de conta saíram; o seletor do topo leva a contagem de prontos
    document.addEventListener('click', (ev) => {
      const b = ev.target.closest('button[data-ent-ja],button[data-ent-nao],button[data-ent-refazer],button[data-ent-adiar],button[data-ent-lote],button[data-ent-filtro],button[data-ent-forma],button[data-ent-todos]');
      if (b) { if (!b.disabled) entAcao(b); return; }
      const t = ev.target.closest('[data-ent-abre]');
      if (t && !ev.target.closest('a, button, input, select, textarea, summary')) entAlternar(t.dataset.entAbre);
    });
    document.addEventListener('keydown', (ev) => {
      const t = ev.target.closest && ev.target.closest('[data-ent-abre]');
      if (t && ev.target === t && (ev.key === 'Enter' || ev.key === ' ')) { ev.preventDefault(); entAlternar(t.dataset.entAbre); }
    });
    document.addEventListener('change', (ev) => {
      const c = ev.target.closest && ev.target.closest('input[data-ent-sel], input[data-dp-sel]');
      if (!c) return;
      const s = c.dataset.entSel ? entSel : dpSel, id = c.dataset.entSel || c.dataset.dpSel;
      if (c.checked) s.add(id); else s.delete(id);
      if (c.dataset.entSel) entSelMudou(); else dpSelMudou();
    });
    document.addEventListener('click', async (ev) => {
      const b = ev.target.closest('[data-rasc-add],[data-rasc-novo],[data-rasc-desfazer],[data-novo-ent]');
      if (!b) return;
      if (b.dataset.novoEnt !== undefined) {
        novoAberto = !novoAberto; desenhar();
        if (novoAberto) (document.getElementById('novo-ent-conta') || document.getElementById('novo-ent-tit'))?.focus(); else document.querySelector('[data-novo-ent]')?.focus();
        return;
      }
      if (b.dataset.rascAdd) {
        const id = b.dataset.rascAdd, ta = document.getElementById('rasc-' + id);
        await rascAdicionar(b.dataset.conta, id, null, ta ? ta.value : '', null, document.getElementById('rasc-msg-' + id), b); return;
      }
      if (b.dataset.rascNovo !== undefined) {
        const contaR = b.dataset.rascNovo || ($('#novo-ent-conta') ? $('#novo-ent-conta').value : '');
        await rascAdicionar(contaR, null, $('#novo-ent-tit').value, $('#novo-ent-txt').value, $('#novo-ent-prazo').value, $('#novo-ent-msg'), b); return;
      }
      if (b.dataset.rascDesfazer) {
        b.disabled = true;
        const { data, error } = await sb.rpc('desfazer_rascunho', { p_id: Number(b.dataset.rascDesfazer) });
        if (!error && data !== false) { rascEnt = rascEnt.filter((r) => String(r.id) !== b.dataset.rascDesfazer); sis.toast('Desfeito'); }
        else { b.disabled = false; sis.toast('Não desfez: ' + (error ? motivoErro(error) : 'a VPS já tinha aplicado') + '.', { ms: 7000 }); }
        desenhar();
      }
    });
  }
  // "Já enviei" (antes "Enviado"): a mesma ação de sempre (task · feito, nota "entregável enviado"); o acoes_do_painel.py grava
  // enviado_em e move a task para entregue/. Agora com o aviso e o Desfazer do I07
  async function entEnviado(btn) {
    const e = entPorId[btn.dataset.entEnviado || btn.dataset.entJa]; if (!e) return;
    btn.disabled = true;
    const r = await registrarDireto(alvoEnt(e).k, 'feito', null, 'entregável enviado', { fala: 'Marcado como enviado' });
    if (!r && document.contains(btn)) btn.disabled = false;
  }

  // I39 (16/11/2026): os cliques e as teclas que só existem nas telas desta parte (Comercial, Leads, Onboarding, Entregáveis)
  // se ligam quando a parte é baixada; os da Com você, Decisões, Mensagens e Prazos ficam no núcleo (cliqueGeral)
  document.addEventListener('click', (ev) => {
    const ls = ev.target.closest('button[data-lead-salvar]');
    if (ls && !ls.disabled) { salvarLead(ls); return; }
    const lv = ev.target.closest('button[data-lead-ver]');
    if (lv) { leadsAbertos[lv.dataset.leadVer] = !leadsAbertos[lv.dataset.leadVer]; pintarLeadModal({ forcar: true, manter: true }); return; }
    const ca = ev.target.closest('button[data-com-acao]');
    if (ca) { const f = ca.closest('.com-acao'); moverEtapa(f.dataset.nome, f.querySelector('.com-etapa').value); return; }
    // I24 · I25: o cartão do funil abre a ficha numa janela (o clique que vem junto do soltar de um arrasto não conta)
    const cc = ev.target.closest('button[data-com]');
    if (cc) { if (comArrasto.soltouHa() > 350) abrirFichaModal(cc.dataset.com); return; }
    const ct2 = ev.target.closest('button[data-com-toque]');
    if (ct2 && !ct2.disabled) { const i = comItem(ct2.dataset.comToque); if (i) { ct2.disabled = true; registrarDireto(alvoCom(i, 'toque').k, 'nota', hoje(), 'Conversei hoje', { fala: `Conversa de hoje com ${i.nome} registrada` }).then((r) => { if (!r && document.contains(ct2)) ct2.disabled = false; }); } return; }
    const cpx = ev.target.closest('button[data-com-prox]');
    if (cpx) { abrirProximo(cpx); return; }
    const cpo = ev.target.closest('button[data-com-prox-ok]');
    if (cpo && !cpo.disabled) { gravarProximo(cpo.closest('.com-prox-f')); return; }
    if (ev.target.closest('button[data-com-prox-sair]')) { desenhar(); pintarFichaModal({ forcar: true }); return; }
    const lk = ev.target.closest('button[data-lead-abre]');
    if (lk) { if (leadArrasto.soltouHa() > 350) abrirLeadModal(lk.dataset.leadAbre); return; }
    const lc = ev.target.closest('button[data-lead-col]');
    if (lc) { const k = lc.dataset.leadCol; if (leadColAbertas.has(k)) leadColAbertas.delete(k); else leadColAbertas.add(k); desenhar(); return; }
    const oc = ev.target.closest('button[data-onb]');
    if (oc) { rolarAte(document.getElementById('onb-' + oc.dataset.onb)); return; }
    const ct = ev.target.closest('button[data-copiar-texto]');
    if (ct) { copiar(textosEnt[ct.dataset.copiarTexto] || '', ct); return; }
    const wa = ev.target.closest('button[data-ent-wa]');
    if (wa && !wa.disabled) { abrirEnvio(wa.dataset.entWa); return; }
    const ee = ev.target.closest('button[data-ent-enviado]');
    if (ee && !ee.disabled) { entEnviado(ee); return; }
    const oi = ev.target.closest('[data-onb-ir]');
    if (oi) { ev.preventDefault(); const nome = oi.dataset.onbIr; const ir = () => rolarAte(document.getElementById('onb-' + nome)); if (aba === 'onboarding') ir(); else { depois = ir; location.hash = 'onboarding'; } return; }
    const oe = ev.target.closest('li[data-onb-etapa]');
    if (oe && !ev.target.closest('a, button, input, select, textarea, .pj-etapa-acao')) { const k = oe.dataset.onbEtapa; if (onbAbertos.has(k)) onbAbertos.delete(k); else onbAbertos.add(k); desenhar(); return; }
  });
  document.addEventListener('keydown', (ev) => {
    const oe = ev.target.matches && ev.target.matches('li[data-onb-etapa]') ? ev.target : null;
    if (oe && (ev.key === 'Enter' || ev.key === ' ')) { ev.preventDefault(); const k = oe.dataset.onbEtapa; if (onbAbertos.has(k)) onbAbertos.delete(k); else onbAbertos.add(k); desenhar(); return; }
    // I24: o próximo passo no lugar — Enter grava, Esc volta (sem fechar a janela da ficha)
    const cpf = ev.target.closest && ev.target.closest('.com-prox-f');
    if (cpf && ev.key === 'Enter' && ev.target.matches('input')) { ev.preventDefault(); gravarProximo(cpf); return; }
    if (cpf && ev.key === 'Escape') { ev.preventDefault(); ev.stopPropagation(); desenhar(); pintarFichaModal({ forcar: true }); document.querySelector(`#com-modal [data-com-prox="${CSS.escape(cpf.dataset.nome)}"]`)?.focus(); return; }
    // I24 · I25: com o cartão do funil em foco, Alt+← → leva à etapa vizinha (o mesmo caminho do arrasto)
    if (ev.altKey && (ev.key === 'ArrowLeft' || ev.key === 'ArrowRight') && ev.target.matches) {
      const passo = ev.key === 'ArrowRight' ? 1 : -1;
      if (ev.target.matches('.sis-kcard[data-com-arrasta]')) {
        const i = comItem(ev.target.dataset.com), j = i ? ETAPAS_COM.findIndex((e) => e[0] === etapaVista(i)) + passo : -1;
        if (j >= 0 && j < ETAPAS_COM.length) { ev.preventDefault(); const nome = i.nome; moverEtapa(nome, ETAPAS_COM[j][0]).then(() => document.querySelector(`.sis-kcard[data-com="${CSS.escape(nome)}"]`)?.focus()); }
        return;
      }
      if (ev.target.matches('.lead-k[data-lead-arrasta]')) {
        const id = ev.target.dataset.leadAbre, l = leads.find((x) => x.id === id), j = l ? ETAPAS_LEAD.findIndex((e) => e[0] === l.etapa) + passo : -1;
        if (j >= 0 && j < ETAPAS_LEAD.length) { ev.preventDefault(); const k = ETAPAS_LEAD[j][0]; if (RECOLHIDAS_LEAD.includes(k)) leadColAbertas.add(k); moverLead(id, k).then(() => document.querySelector(`.lead-k[data-lead-abre="${CSS.escape(id)}"]`)?.focus()); }
        return;
      }
    }
  });

  // ── DESPACHANTE (11/11/2026) ───────────────────────────
  // as tarefas do despachante aparecem no Continuum Analytics, numa tela à parte.
  // O dado vem pronto do repo (payload.despachante, 40-operacao-rotinas/ferramentas/despachante_painel.py, que usa as
  // regras do despachar.py). Aqui só se desenha; a próxima rodada é a única conta feita na página (pelo relógio de agora).
  const quandoBR = (s) => { if (!s) return ''; const [d, h] = String(s).replace('T', ' ').split(' '); return `${dataBR(d)}${h ? ' ' + h.slice(0, 5) : ''}`; };
  const tok = (n) => n == null ? '—' : n >= 1e6 ? UM.format(n / 1e6) + ' mi' : n >= 1e3 ? Math.round(n / 1e3) + ' mil' : String(n);
  const duracao = (s) => s == null ? '' : s < 60 ? `${s} s` : s < 3600 ? `${Math.round(s / 60)} min` : `${UM.format(s / 3600)} h`;
  const DEST_ROT = { revisao: 'em revisão', entregue: 'entregue', falhou: 'falhou', decisao: 'para sua decisão' };
  const destRot = (d) => DEST_ROT[d] || String(d || '').replace(/\(orçamento\)/, '(orçamento)');
  const destTom = (d) => d === 'falhou' ? 'bad' : d === 'decisao' || /decisão/.test(d || '') ? 'warn' : d === 'entregue' ? 'ok' : /fica|adiada/.test(d || '') ? 'warn' : '';
  const REC_ROT = { diaria: 'todo dia', semanal: 'toda semana', horaria: 'toda hora' };
  function horasDesde(s) { if (!s) return null; const t = new Date(String(s).replace(' ', 'T') + ':00-03:00'); return (Date.now() - t) / 36e5; }
  function proximaRodada(d) {
    // Agendador do Windows: a cada ritmo_horas a partir de 00h; o despachar.py não roda nas horas de `pula` (02h e 04h)
    // I40.h (16/11/2026): no relógio de Brasília (UTC-3, sem horário de verão), em qualquer aparelho; a data devolvida
    // tem nos campos UTC a hora de Brasília (getUTCHours, getUTCDate), e é assim que se lê
    const ag = d.agendador || {}, passo = ag.ritmo_horas || 2, pula = ag.pula || [2, 4];
    const t = new Date(Math.floor((Date.now() - BSB_MS) / 36e5) * 36e5);
    for (let i = 0; i < 48; i++) { t.setTime(t.getTime() + 36e5); const h = t.getUTCHours(); if (h % passo === 0 && !pula.includes(h)) return t; }
    return null;
  }
  const BSB_MS = 3 * 36e5;
  // 16/11/2026 (I12): a linha fala "<conta> · roda com Opus · todo dia"; o id e o nível em código ficam só no title.
  // o.acoes: 'revisao' (Aprovar · Descartar · ⋯) · 'falhou' (Tentar de novo · Descartar · ⋯) · 'decisao' (Decidir);
  // o.sel: caixa de seleção para o lote de "Em revisão"
  const ROT_DESP = { feito: 'aprovada', descartar: 'descartada', reabrir: 'volta para a fila', nova_data: 'nova data', nota: 'nota' };
  const dpSel = new Set();
  const alvoDesp = (t) => alvoDe('task', t.conta, t.id, null, t.titulo);
  const tratadaDesp = (t) => acoesOk && tratado(alvoDesp(t));
  function despItem(t, o = {}) {
    const dd = t.prazo ? diasAte(t.prazo) : null;
    const cls = dd != null && dd < 0 ? 'venc' : dd != null && dd <= 2 ? 'perto' : '';
    let sit = '';
    if (t.da_nuvem) sit = chip({ fila: 'na fila da nuvem', revisao: 'em revisão', decisao: 'aguardando sua decisão', entregue: 'entregue', falhou: 'falhou', executando: 'executando' }[t.pasta] || t.pasta);
    else if (t.pasta === 'fila') {
      sit = t.elegivel
        ? (t.vez <= 3 ? chip('na vez da próxima rodada', 'ok ponto') : chip(`pronta para rodar · ${t.vez}ª da fila`)) + (t.cabe_na_fatia === false ? chip('não cabe no limite da rodada', 'warn') : '')
        : chip(/sua decisão/.test((t.motivos || []).join(' ')) ? 'aguardando sua decisão' : 'parada', /sua decisão/.test((t.motivos || []).join(' ')) ? 'warn' : '');
    }
    const rec = t.recorrencia ? ' · ' + (REC_ROT[t.recorrencia] || t.recorrencia) : '';
    const reg = t.resultado || t.ultimo_log;
    const mot = t.pasta === 'fila' && (t.motivos || []).length && !t.da_nuvem ? `<p class="pj-meta dp-mot">${t.motivos.map(esc).join(' · ')}</p>` : '';
    const nomeConta = t.conta === 'casa' ? 'Casa' : t.conta;
    const tecnico = `${t.id} · ${t.nivel || '?'} · prioridade ${t.prioridade}`;
    const desenho = (id) => {
      const x = o.acoes ? alvoDesp(t) : null;
      const a = x && acoesOk ? ultimaAcao(x) : null, trat = !!(a && !a.erro && a.acao !== 'nota');
      const risc = trat && (a.acao === 'feito' || a.acao === 'descartar');
      if (trat) dpSel.delete(t.id);
      let acoesH = '';
      if (x && acoesOk) {
        if (trat) acoesH = estadoLinhaHTML(x, ROT_DESP);
        else {
          const k = esc(x.k), err = errosLinha[x.k] ? `<span class="acao-estado erro" role="status">não salvou: ${esc(errosLinha[x.k])}</span>` : '';
          const descartar = `<button type="button" class="sis-btn fantasma" data-dp-descartar="${k}">Descartar</button>`;
          const mais = `<button type="button" class="sis-btn fantasma acao-b mais" data-acao-mais="${k}" aria-expanded="${aberto === x.k}" aria-label="Mais: nota, outra data">⋯</button>`;
          if (o.acoes === 'revisao') acoesH = `${err}<button type="button" class="sis-btn secundario" data-dp-aprovar="${k}">Aprovar</button>${descartar}${mais}`;
          else if (o.acoes === 'falhou') acoesH = `${err}${reabrirOk ? `<button type="button" class="sis-btn secundario" data-dp-reabrir="${k}">Tentar de novo</button>` : ''}${descartar}${mais}`;
          else if (o.acoes === 'decisao') acoesH = err + (t.decisao_id ? `<button type="button" class="sis-btn secundario" data-abrir-dec="${esc(t.decisao_id)}">Decidir</button>`
            : `<button type="button" class="sis-btn secundario" data-acao-mais="${k}" aria-expanded="${aberto === x.k}" title="sem cartão em Decisões: deixe a nota ou marque o que fazer">Decidir</button>`);
        }
      }
      const sel = o.sel && x && acoesOk ? `<input type="checkbox" class="ent-sel" data-dp-sel="${esc(t.id)}" aria-label="Selecionar ${esc(t.titulo)}"${dpSel.has(t.id) ? ' checked' : ''}${trat ? ' disabled' : ''}>` : '';
      const extra = x && aberto === x.k ? `<div class="cv-extra">${formHTML(x)}</div>` : '';
      return `<li class="sis-item dp-item ${cls}${sel ? ' dp-sel' : ''}${risc ? ' riscada' : ''}"${id ? ` data-linha="${id}"` : ''}>${sel}${circulo(nomeConta)}
      <div class="sis-item-t">${texto2(t.titulo, null, 'dp|' + t.id)}
        <small title="${esc(tecnico)}">${esc(nomeConta)} · ${esc(t.nivel_falado || 'modelo não dito')}${rec}</small>
        <div class="pj-tags">${sit}${t.prazo_duro ? chip('não pode atrasar') : ''}</div>${mot}
        ${reg ? `<p class="pj-meta dp-reg" title="${esc(reg)}">${t.ultimo_log_em ? `<b>${esc(quandoBR(t.ultimo_log_em))}</b> · ` : ''}${esc(reg)}</p>` : ''}
        ${acoesH ? `<div class="dp-acoes">${acoesH}</div>` : ''}</div>
      <div class="sis-item-v"><b class="q">${t.prazo ? dataBR(t.prazo) : '—'}</b><small>${t.prazo ? relativo(dd) : 'sem prazo'}</small></div>${extra}</li>`;
    };
    return o.acoes ? comLinha(alvoDesp(t).k, desenho) : desenho(null);
  }
  const revisaoDesp = () => (((dados.despachante || {}).tasks) || []).filter((t) => t.pasta === 'revisao' && !t.da_nuvem);
  function dpLoteHTML() {
    const rev = revisaoDesp(), sel = rev.filter((t) => dpSel.has(t.id) && !tratadaDesp(t));
    const velhas = rev.filter((t) => !tratadaDesp(t) && (horasDesde(t.ultimo_log_em) || 0) > 7 * 24).length;
    return `<div class="dp-lote" role="group" aria-label="Aprovar em lote">
        ${velhas ? `<button type="button" class="sis-btn fantasma" data-dp-velhas>selecionar as de mais de 7 dias (${velhas})</button>` : ''}
        ${sel.length ? `<span>${plural(sel.length, 'selecionada', 'selecionadas')}</span><button type="button" class="sis-btn secundario" data-dp-lote>Aprovar ${plural(sel.length, 'selecionada', 'selecionadas')}</button><button type="button" class="sis-btn fantasma" data-dp-limpar>limpar</button>` : '<span>marque as caixas para aprovar várias de uma vez</span>'}</div>`;
  }
  function dpSelMudou() {
    const w = document.getElementById('dp-lote-w'); if (!w) { desenhar(); return; }
    w.innerHTML = dpLoteHTML();
    document.querySelectorAll('input[data-dp-sel]').forEach((c) => { c.checked = dpSel.has(c.dataset.dpSel); });
  }
  // as ações do Despachante: Aprovar, Descartar (segundo clique), Tentar de novo, e o lote de "Em revisão" (segundo clique)
  async function dpAcao(b) {
    if (b.dataset.dpAprovar) { b.disabled = true; const r = await registrarDireto(b.dataset.dpAprovar, 'feito', null, 'aprovada no Despachante', { fala: 'Aprovada' }); if (!r && document.contains(b)) b.disabled = false; return; }
    if (b.dataset.dpDescartar) {
      if (!b.dataset.armado) { armar(b, 'Confirmar descarte', 'Descartar'); return; }
      b.disabled = true; const r = await registrarDireto(b.dataset.dpDescartar, 'descartar', null, null, { fala: 'Descartada' }); if (!r && document.contains(b)) b.disabled = false; return;
    }
    if (b.dataset.dpReabrir) { b.disabled = true; const r = await registrarDireto(b.dataset.dpReabrir, 'reabrir', null, null); if (!r && document.contains(b)) b.disabled = false; return; }
    if (b.dataset.dpVelhas !== undefined) {
      const ts = ((dados.despachante || {}).tasks || []).filter((t) => t.pasta === 'revisao' && !t.da_nuvem && !tratadaDesp(t) && (horasDesde(t.ultimo_log_em) || 0) > 7 * 24);
      ts.forEach((t) => dpSel.add(t.id)); dpSelMudou(); return;
    }
    if (b.dataset.dpLimpar !== undefined) { dpSel.clear(); dpSelMudou(); return; }
    if (b.dataset.dpLote !== undefined) {
      const ts = ((dados.despachante || {}).tasks || []).filter((t) => dpSel.has(t.id) && !tratadaDesp(t));
      if (!ts.length) return;
      if (!b.dataset.armado) { armar(b, `Confirmar: aprovar ${ts.length}`, `Aprovar ${plural(ts.length, 'selecionada', 'selecionadas')}`); return; }
      b.closest('.dp-lote').querySelectorAll('button').forEach((x) => { x.disabled = true; });
      await registrarLote(ts.map((t) => alvoDesp(t).k), 'feito', { nota: 'aprovada no Despachante', fala: (n) => `${plural(n, 'aprovada', 'aprovadas')}` });
    }
  }
  function despachanteHTML() {
    const d = dados.despachante;
    if (!d || d.erro) return `<section class="sis-card">${cabCard('Despachante')}<p class="vazio">Não consegui ler o despachante${d && d.erro ? ': ' + esc(d.erro) : ''}. O resto do sistema segue.</p></section>`;
    const todas = d.tasks || [], nuvem = todas.filter((t) => t.da_nuvem), minhas = todas.filter((t) => !t.da_nuvem);
    const em = (p) => minhas.filter((t) => t.pasta === p);
    // na fila com estado aguardando_operador é decisão sua também: vai para o mesmo cartão das que estão em decisao/
    const esperaVoce = (t) => (t.motivos || []).some((m) => /sua decisão/.test(m));
    const fila = em('fila'), prontas = fila.filter((t) => t.elegivel), paradas = fila.filter((t) => !t.elegivel && !esperaVoce(t));
    const executando = em('executando'), decisao = em('decisao').concat(fila.filter((t) => !t.elegivel && esperaVoce(t))), falhou = em('falhou');
    const porRecente = (a, b) => String(b.ultimo_log_em || '').localeCompare(String(a.ultimo_log_em || ''));
    const revisao = em('revisao').sort(porRecente), entregues = em('entregue').sort(porRecente);
    const aguardando = decisao.length;
    const u = d.ultima_rodada, o = d.orcamento || {};
    const prox = d.pausa ? null : proximaRodada(d);
    const p2 = (n) => String(n).padStart(2, '0');
    // I40.i: outro dia é a data inteira de Brasília, não só o dia do mês (a virada do mês errava)
    const proxTxt = prox ? `${prox.toISOString().slice(0, 10) !== hojeBSB() ? `${p2(prox.getUTCDate())}/${p2(prox.getUTCMonth() + 1)} ` : ''}${p2(prox.getUTCHours())}:00` : '—';
    const desde = u ? horasDesde(u.quando) : null;
    const nVez = prontas.filter((t) => t.vez <= 3);
    // 1 · aviso: o estado do despachante numa frase
    let estado = 'saudavel', rot = 'ligado', msg, ato = '';
    if (d.pausa) { estado = 'critica'; rot = 'pausado'; msg = 'Pausa ligada: nenhuma rodada roda enquanto a pausa estiver ligada.'; ato = 'Para voltar, peça à sessão: tirar a pausa do despachante.'; }
    else if (desde != null && desde > 6) { estado = 'atencao'; rot = 'sem rodada recente'; msg = `A última rodada registrada foi há ${Math.round(desde)} h (${quandoBR(u.quando)}).`; ato = 'O despachante só roda com o PC ligado e você logado; o registro da rodada chega aqui na sincronia seguinte.'; }
    else msg = nVez.length ? `Próxima rodada prevista às ${proxTxt}. Na vez: ${nVez.map((t) => `<strong title="${esc(t.id)}">${esc(t.titulo)}</strong>`).join(' · ')}.` : `Próxima rodada prevista às ${proxTxt}. Nada pronto para rodar na fila.`;
    if (!d.pausa && estado === 'saudavel') ato = 'A previsão vale com o PC ligado e você logado; rodada perdida sai quando o PC volta.';
    const aviso = `<section class="sis-aviso ${estado} pj-aviso" aria-label="Estado do despachante">
        <span class="sis-estado"><span>${esc(rot)}</span></span>
        <div><div class="sis-aviso-m">${estado === 'saudavel' ? msg : esc(msg)}</div>${ato ? `<div class="sis-aviso-a">→ ${esc(ato)}</div>` : ''}</div>
      </section>`;
    // 2 · faixa de números
    const pct = o.pct != null ? o.pct : null;
    const faixa = `<section class="sis-card sis-stats pj-stats" aria-label="Despachante em números">
        ${st(d.pausa ? 'pausado' : 'ligado', d.pausa ? 'pausa ligada' : 'a cada 2 h, sem 02h e 04h', d.pausa ? 'bad' : '')}
        ${st(u ? quandoBR(u.quando) : '—', u ? `última rodada · ${u.executadas} executada${u.executadas === 1 ? '' : 's'}` : 'nenhuma rodada registrada')}
        ${st(proxTxt, 'próxima rodada prevista (PC ligado)')}
        ${st(pct != null ? UM.format(pct) + '%' : '—', 'do limite semanal do automático', pct != null && pct >= 90 ? 'bad' : pct != null && pct >= 70 ? 'warn' : '')}
        ${st(prontas.length, 'prontas para rodar')}
        ${st(aguardando, 'aguardando sua decisão', aguardando ? 'warn' : '')}
      </section>`;
    // 3 · as filas
    const listaT = (ts, vazio, o) => ts.length ? `<ul class="sis-lista">${ts.map((t) => despItem(t, o)).join('')}</ul>` : `<p class="vazio">${vazio}</p>`;
    // n: a contagem verdadeira quando a lista vem cortada (os entregues chegam só os 20 mais recentes, I21)
    const recolhida = (tit, ts, tom, n, nota, o, topo = '') => ts.length ? `<section class="sis-card pj-sec"><details data-k="despachante|${esc(tit)}"><summary><h2>${tit}</h2>${chip(`<span class="n">${n != null ? n : ts.length}</span>`, tom || '')}</summary>${nota ? `<p class="pj-meta" style="margin:10px 0 0">${nota}</p>` : ''}${topo}${listaT(ts, '', o)}</details></section>` : '';
    // lote em "Em revisão" (I12.2): selecionar, "as de mais de 7 dias", aprovar com segundo clique
    const loteRev = acoesOk && revisao.length ? `<div id="dp-lote-w">${dpLoteHTML()}</div>` : '';
    const esquerda = `
        ${executando.length ? bloco('Executando agora', executando.length, listaT(executando, ''), 'warn') : ''}
        ${bloco('Na fila · prontas para rodar', prontas.length, `<p class="pj-meta" style="margin-bottom:6px">na ordem do despachante: prioridade, depois prazo · até 3 por rodada</p>` + listaT(prontas, 'Nada pronto para rodar. A próxima rodada pega o que entrar na fila.'))}
        ${bloco('Aguardando sua decisão', decisao.length, listaT(decisao, 'Nenhuma tarefa esperando decisão sua.', { acoes: 'decisao' }), 'warn')}
        ${falhou.length ? bloco('Falhou', falhou.length, (reabrirOk ? '' : '<p class="pj-meta" style="margin-bottom:6px">Tentar de novo ainda não está ligado: o banco ainda não aceita essa ação.</p>') + listaT(falhou, '', { acoes: 'falhou' }), 'bad') : ''}
        ${bloco('Na fila · paradas', paradas.length, `<p class="pj-meta" style="margin-bottom:6px">o motivo é o mesmo que o despachante lê na rodada</p>` + listaT(paradas, 'Nenhuma tarefa parada na fila.'))}
        ${recolhida('Em revisão', revisao, '', null, 'aprovar marca a tarefa como entregue; descartar tira da revisão', { acoes: 'revisao', sel: true }, loteRev)}
        ${recolhida(`Entregues nos últimos ${d.entregues_dias || 7} dias`, entregues, 'ok', d.contagem_entregues_janela != null ? d.contagem_entregues_janela : null,
          d.contagem_entregues_janela != null && d.contagem_entregues_janela > entregues.length ? `as ${entregues.length} mais recentes de ${d.contagem_entregues_janela}` : '')}`;
    // 4 · orçamento
    const ori = o.por_origem || {};
    const barra = pct == null ? '' : `<div class="sis-prog ${pct >= 90 ? 'cheio' : pct >= 70 ? 'alto' : ''}" role="img" aria-label="${UM.format(pct)}% usado"><i style="width:${Math.min(100, pct)}%"></i></div>`;
    const orc = o.erro ? `<section class="sis-card">${cabCard('Orçamento da semana')}<p class="vazio">${esc(o.erro)}</p></section>`
      : `<section class="sis-card dp-orc">${cabCard('Orçamento da semana', `<span class="sis-card-sub solta">desde ${esc(dataBR(o.semana_desde))}</span>`)}
        <div class="dp-num"><b>${tok(o.gasto_semana)}</b><span>de ${tok(o.fatia_semana)} tokens do limite semanal do automático (${Math.round((o.agendado_pct || 0) * 100)}% do teto de ${tok(o.teto_semanal)})</span></div>
        ${barra}
        <ul class="dp-comp">
          <li><span>tarefas do despachante</span><b>${tok(ori.despachante || 0)}</b></li>
          <li><span>rotina na nuvem (entregáveis)</span><b>${tok(ori.nuvem || 0)}</b></li>
          <li><span>contexto do WhatsApp, no servidor</span><b>${tok(ori.contexto || 0)}</b></li>
          ${ori.outro ? `<li><span>outros</span><b>${tok(ori.outro)}</b></li>` : ''}
          <li><span>cabe por rodada agora</span><b>${tok(o.fatia_rodada)}</b></li>
        </ul>
        <p class="pj-meta" style="margin-top:10px">A conta é a do despachante: tokens novos (entrada, cache novo e saída), sem o cache lido. A semana conta desde quarta: o limite do plano zera na terça à noite.</p></section>`;
    // 5 · rodadas
    const rods = d.rodadas || [];
    const rodHTML = rods.length ? `<ul class="dp-rod">${rods.map((r) => `<li><div class="dp-rod-h"><b>${esc(quandoBR(r.quando))}</b><small>${r.executadas} executada${r.executadas === 1 ? '' : 's'}${r.tokens ? ' · ' + tok(r.tokens) + ' tokens' : ''}${r.segundos ? ' · ' + duracao(r.segundos) : ''}</small></div>
        ${r.itens.length ? `<ul class="dp-rod-i">${r.itens.map((i) => { const dest = i.destino_falado || destRot(i.destino), tom = destTom(i.destino); return `<li><span title="${esc(i.task)}">${esc(i.titulo || 'outra tarefa')}${i.nivel_falado ? ' · ' + esc(i.nivel_falado) : ''}</span><span>${dest.length <= 18 ? chip(esc(dest), tom) : `<span class="dp-dest ${tom}">${esc(dest)}</span>`}${i.tokens ? ' ' + tok(i.tokens) : ''}${i.segundos != null ? ' · ' + duracao(i.segundos) : ''}</span></li>`; }).join('')}</ul>` : '<p class="pj-meta" style="margin-top:4px">nada executado</p>'}</li>`).join('')}</ul>` : '<p class="vazio">nenhuma rodada registrada</p>';
    const rodadas = `<section class="sis-card">${cabCard('Últimas rodadas', chip(`<span class="n">${rods.length}</span>`))}${rodHTML}</section>`;
    // 6 · o que é da rotina na nuvem, separado
    // recolhida: são entregáveis (a tela Entregáveis é a casa deles); aqui só para não sumirem da conta das tasks
    const nuv = nuvem.length ? `<section class="sis-card pj-sec"><details data-k="despachante|nuvem"><summary><h2>Da rotina na nuvem</h2>${chip(`<span class="n">${nuvem.length}</span>`)}</summary><p class="pj-meta" style="margin:10px 0 6px">entregáveis: quem produz é a rotina na nuvem (3 vezes por dia), não o despachante</p>${listaT(nuvem, '')}</details></section>` : '';
    return aviso + faixa + `<div class="pj-grid">
        <div class="pj-col g7">${esquerda}</div>
        <div class="pj-col g5">${orc}${rodadas}${nuv}</div>
      </div>`;
  }

  // ── GASTO DE API (13/11/2026) ──────────────────────────
  // os agentes têm contador e verificação de quanto se gasta em cada um, numa aba do Continuum Analytics. O dado vem pronto do repo (payload.gasto_api,
  // 40-operacao-rotinas/ferramentas/gasto_api.py: o livro tokens/GASTO-API.jsonl, uma linha por chamada ao modelo com o
  // total_cost_usd do próprio claude -p, e o teto tokens/ORCAMENTO-API.json). Aqui só se desenha. A assinatura (Max) fica
  // separada do dinheiro: tokens e o equivalente em API, sem custo por chamada.
  let gaDia = null;   // estado só de tela: o dia aceso na série
  const ROT_AG = { ponte: 'Ponte', cliente: 'Atendente · cliente', nao_cliente: 'Atendente · não cliente', trafego: 'Atendente · tráfego', fabricante: 'Produção de peças', atendente: 'Atendente', comparativo: 'Avaliador das peças' };
  const ROT_PV = { anthropic: 'Anthropic (Claude)', google: 'Google (Gemini)' };
  const usd = (v, c = 2) => v == null ? '—' : 'US$ ' + Number(v).toLocaleString('pt-BR', { minimumFractionDigits: c, maximumFractionDigits: c });
  const usdP = (v) => v == null ? '—' : (v > 0 && v < 0.1 ? usd(v, 3) : usd(v, 2));
  // 16/11/2026 (I28): a resposta primeiro (o mês em real, o teto e onde ele fecha no ritmo de hoje), depois "Por dia" e
  // "Por agente" abertos; provedor, modelo, comparativo, conversa, assinatura e a origem do número ficam recolhidos.
  // Real primeiro em toda a tela, o dólar em letra pequena; conversa de teste ("teste…", "Ensaio…") soma numa linha só.
  // As tabelas são a sis.tabela: no celular viram lista (I37.4).
  const TESTE_CV = /^\s*(teste|ensaio)\b/i;
  function gastoHTML() {
    const g = dados.gasto_api;
    if (!g || g.erro) return `<section class="sis-card">${cabCard('Gasto de API')}<p class="vazio">Não consegui ler o livro de gasto${g && g.erro ? ': ' + esc(semCodigo(g.erro)) : ''}. O resto do sistema segue.</p></section>`;
    const P = g.periodos || {}, T = g.total || {}, O = g.orcamento || {}, H = g.historico || {}, A = g.assinatura || {};
    const cb = g.cambio && g.cambio.brl_por_usd;
    // real primeiro: R$ grande, US$ pequeno; sem câmbio, só o dólar
    const rs = (v) => (cb && v != null ? brl(v * cb, 2) : usd(v));
    const rsU = (v, c) => (cb && v != null ? `${brl(v * cb, 2)}<small class="ga-usd">${usd(v, c)}</small>` : usd(v, c));
    const rsP = (v) => (v == null ? '—' : cb ? `${brl(v * cb, 2)}<small class="ga-usd">${usdP(v)}</small>` : usdP(v));
    const av = g.avisos || [];
    const pctTxt = (p) => p == null ? '' : UM.format(p) + '%';
    const tomPct = (p) => p == null ? '' : p >= 100 ? 'bad' : p >= 80 ? 'warn' : '';
    const barra = (p, rot) => p == null ? '' : `<div class="sis-prog ${p >= 100 ? 'cheio' : p >= 80 ? 'alto' : ''}" role="img" aria-label="${esc(rot || UM.format(p) + '% do teto')}"><i style="width:${Math.min(100, p)}%"></i></div>`;
    const M = P.mes || {}, D = P.hoje || {}, S = P['7d'] || {};
    // 1 · a resposta numa frase: o mês, o teto, a parte usada e onde fecha no ritmo de hoje (gasto ÷ dia do mês × dias do mês)
    const hj = hojeBSB(), [ano, mes, dia] = hj.split('-').map(Number), diasMes = new Date(Date.UTC(ano, mes, 0)).getUTCDate();
    const doMes = String(g.mes || '') === hj.slice(0, 7);
    const proj = doMes && M.custo_usd != null && dia ? (M.custo_usd / dia) * diasMes : null;
    const projPct = proj != null && T.teto_mes ? (proj / T.teto_mes) * 100 : null;
    const estado = av.some((a) => a.limiar >= 100) || (projPct != null && projPct >= 100) ? 'critica' : av.length || (projPct != null && projPct >= 80) ? 'atencao' : 'saudavel';
    const rot = av.some((a) => a.limiar >= 100) ? 'teto passado' : projPct != null && projPct >= 100 ? 'vai passar do teto' : av.length ? 'perto do teto' : 'dentro do teto';
    const frase = `No mês: <strong>${rs(M.custo_usd)}</strong>${T.teto_mes ? ` de ${rs(T.teto_mes)} (${pctTxt(T.pct_mes)})` : ''}.`
      + (proj != null ? ` No ritmo de hoje, fecha o mês em <strong>${rs(proj)}</strong>${projPct != null ? ` (${pctTxt(projPct)} do teto)` : ''}.` : '');
    const avTxt = (a) => `${esc(ROT_AG[a.escopo] || a.rotulo || a.escopo)}: ${rs(a.gasto_usd)} ${a.periodo === 'dia' ? 'hoje' : 'no mês'}, ${pctTxt(a.pct)} do teto de ${rs(a.teto_usd)}`;
    const cartaoAberto = O.cartao && (dados.decisoes || []).some((d) => d.id === O.cartao);
    const decidir = O.hipotese ? `${chip('limite provisório', 'warn')}${cartaoAberto ? ` <button type="button" class="sis-btn secundario acao-b" data-abrir-dec="${esc(O.cartao)}">Decidir</button>` : ''}` : '';
    const aviso = `<section class="sis-aviso ${estado} pj-aviso ga-topo" aria-label="Gasto de API no mês">
        <span class="sis-estado"><span>${esc(rot)}</span></span>
        <div><div class="sis-aviso-m">${frase}</div>${barra(T.pct_mes, `${pctTxt(T.pct_mes)} do teto do mês`)}
          ${av.length ? `<div class="sis-aviso-a">${av.slice(0, 3).map(avTxt).join(' · ')}</div>` : ''}
          <div class="sis-aviso-a ga-decidir">${decidir}<span>Em 80% e 100% o aviso vai a você uma vez por dia; nada é cortado.</span></div></div>
      </section>`;
    // 2 · faixa de números
    const faixa = `<section class="sis-card sis-stats pj-stats" aria-label="Gasto de API em números">
        ${st(rs(D.custo_usd), `hoje · ${D.respostas || 0} respostas`, tomPct(T.pct_dia), usd(D.custo_usd))}
        ${st(rs(S.custo_usd), 'últimos 7 dias', '', usd(S.custo_usd))}
        ${st(rs(M.custo_usd), T.teto_mes ? `no mês · ${pctTxt(T.pct_mes)} do teto` : 'no mês', tomPct(T.pct_mes), usd(M.custo_usd))}
        ${proj != null ? st(rs(proj), 'no fim do mês, no ritmo de hoje', projPct != null && projPct >= 100 ? 'bad' : '', usd(proj)) : ''}
        ${st(M.respostas || 0, `respostas no mês · ${M.chamadas || 0} chamadas`)}
        ${st(rs(M.media_resposta), 'custo médio por resposta', '', usdP(M.media_resposta))}
      </section>`;
    // tabela: host vazio + sis.tabela depois do desenho (no celular, lista)
    const tabela = (id, rows, cols, lista, vazio) => {
      montar.push(() => { const h = document.querySelector(`[data-ga-tab="${id}"]`); if (h) sis.tabela(h, rows, cols, { chave: 'gasto|' + id, lista, vazio }); });
      return `<div class="ga-tabw" data-ga-tab="${id}"></div>`;
    };
    const recolhida = (id, tit, n, corpo, extra = '') => `<section class="sis-card pj-sec ga-sec"><details data-k="gasto|${id}" aria-label="${esc(tit)}${n != null ? ', ' + n : ''}"><summary><h2>${tit}</h2>${n != null ? chip(`<span class="n">${n}</span>`) : ''}${extra}</summary><div class="ga-sec-c">${corpo}</div></details></section>`;
    const modelos = (m) => Object.keys(m || {}).map((k) => esc(k.replace(/^(claude|gemini)-/, ''))).join(', ') || '—';
    const tetoCel = (x) => (x.teto_mes ? `<span>${pctTxt(x.pct_mes)} de ${rs(x.teto_mes)}</span>${barra(x.pct_mes)}` : '<span>sem teto</span>');
    // 3 · por agente (aberto)
    const ags = (g.agentes || []).filter((a) => a.tudo.chamadas || a.teto_mes);
    const nomeAg = (a) => ROT_AG[a.agente] || a.rotulo || a.agente;
    const colsAg = [
      ['Agente', (a) => `<b>${esc(nomeAg(a))}</b><small class="ga-t">${modelos(a.modelos)}${a.mes.respostas ? ` · ${a.mes.respostas} resposta${a.mes.respostas === 1 ? '' : 's'}` : ''}${a.revisoes ? ` · ${a.revisoes} revis${a.revisoes === 1 ? 'ão' : 'ões'} da trava` : ''}</small>`, '', (a) => nomeAg(a)],
      ['Hoje', (a) => `${rsU(a.hoje.custo_usd)}${a.pct_dia != null && a.pct_dia >= 80 ? ' ' + chip(pctTxt(a.pct_dia), tomPct(a.pct_dia)) : ''}`, 'n', (a) => a.hoje.custo_usd],
      ['Mês', (a) => rsU(a.mes.custo_usd), 'n', (a) => a.mes.custo_usd],
      ['Teto do mês', tetoCel, 'ga-teto', (a) => a.pct_mes],
      ['Por resposta', (a) => rsP(a.mes.media_resposta), 'n', (a) => a.mes.media_resposta],
    ];
    const listaAg = (a) => ({ t: `<b>${esc(nomeAg(a))}</b>`, s: `hoje ${rs(a.hoje.custo_usd)} · 7 dias ${rs(a.d7.custo_usd)}${a.teto_mes ? ` · ${pctTxt(a.pct_mes)} do teto` : ''}`, v: rs(a.mes.custo_usd), q: `no mês · ${a.mes.respostas} resp.`, vcls: tomPct(a.pct_mes) });
    const tabAg = `<section class="sis-card">${cabCard('Por agente', '<span class="sis-card-sub solta">dinheiro: só o que passa pela chave de API</span>')}${tabela('agente', ags, colsAg, listaAg, 'nenhuma chamada registrada')}</section>`;
    // 4 · recolhidos: por provedor, por modelo, comparativo, por conversa, assinatura, de onde vem o número
    const PR = g.precos || {}, CP = g.comparativo || {};
    const pct1 = (p) => p == null ? '—' : UM.format(p) + '%';
    const nota = (v) => v == null ? '—' : UM.format(v);
    const pvs = (g.provedores || []).filter((p) => p.tudo.chamadas || p.teto_mes);
    const nomePv = (p) => ROT_PV[p.provedor] || p.rotulo || p.provedor;
    const colsPv = [
      ['Provedor', (p) => `<b>${esc(nomePv(p))}</b><small class="ga-t">${modelos(p.modelos)}</small>`, '', nomePv],
      ['Hoje', (p) => rsU(p.hoje.custo_usd), 'n', (p) => p.hoje.custo_usd], ['7 dias', (p) => rsU(p.d7.custo_usd), 'n', (p) => p.d7.custo_usd],
      ['Mês', (p) => rsU(p.mes.custo_usd), 'n', (p) => p.mes.custo_usd], ['Teto do mês', tetoCel, 'ga-teto', (p) => p.pct_mes],
      ['Por resposta', (p) => `${rsP(p.mes.media_resposta)}<small class="ga-t">${p.mes.respostas} resposta${p.mes.respostas === 1 ? '' : 's'}</small>`, 'n', (p) => p.mes.media_resposta],
    ];
    const listaPv = (p) => ({ t: `<b>${esc(nomePv(p))}</b>`, s: `hoje ${rs(p.hoje.custo_usd)} · 7 dias ${rs(p.d7.custo_usd)}`, v: rs(p.mes.custo_usd), q: 'no mês' });
    const secPv = recolhida('provedor', 'Por provedor', pvs.length, tabela('provedor', pvs, colsPv, listaPv, 'nenhuma chamada registrada')
      + '<p class="pj-meta" style="margin-top:8px">Anthropic: custo devolvido pela própria API. Google: custo calculado pela tabela de preço dos modelos.</p>', PR.hipotese_formula ? chip('fórmula em conferência', 'warn') : '');
    const mos = (g.modelos || []).filter((m) => m.tudo.chamadas);
    const nomeMo = (m) => m.modelo.replace(/^(claude|gemini)-/, '');
    const colsMo = [
      ['Modelo', (m) => `<b>${esc(nomeMo(m))}</b><small class="ga-t">${esc(ROT_PV[m.provedor] || m.provedor)}</small>`, '', nomeMo],
      ['Mês', (m) => rsU(m.mes.custo_usd), 'n', (m) => m.mes.custo_usd], ['Chamadas', (m) => m.mes.chamadas, 'n', (m) => m.mes.chamadas],
      ['Por resposta', (m) => rsP(m.custo_por_resposta), 'n', (m) => m.custo_por_resposta],
    ];
    const secMo = recolhida('modelo', 'Por modelo', mos.length, tabela('modelo', mos, colsMo, (m) => ({ t: `<b>${esc(nomeMo(m))}</b>`, s: `${esc(ROT_PV[m.provedor] || m.provedor)} · ${m.mes.chamadas} chamadas`, v: rs(m.mes.custo_usd), q: 'no mês' }), 'nenhuma chamada registrada'));
    const cms = CP.modelos || [];
    const barato = cms.filter((m) => m.rodadas >= 5 && m.custo_por_aprovada != null).sort((a, b) => a.custo_por_aprovada - b.custo_por_aprovada)[0];
    const marcasCm = (m) => `${m.rodadas < 10 ? chip('amostra pequena (n&lt;10)', 'warn') + ' ' : ''}${barato && barato.modelo === m.modelo ? chip('mais barato por aprovada', 'ok') : ''}`;
    const colsCm = [
      ['Modelo', (m) => `<b>${esc(nomeMo(m))}</b><small class="ga-t">${marcasCm(m)}</small>`, '', nomeMo],
      ['Rodadas', (m) => m.rodadas, 'n', (m) => m.rodadas],
      ['Aprovadas', (m) => `${m.aprovadas}<small class="ga-t">${pct1(m.pct_aprovadas)}</small>`, 'n', (m) => m.pct_aprovadas],
      ['1ª tentativa', (m) => `${m.aprovadas_1a}<small class="ga-t">${pct1(m.pct_aprovadas_1a)}</small>`, 'n', (m) => m.pct_aprovadas_1a],
      ['Juiz Claude', (m) => nota(m.nota_claude_media), 'n', (m) => m.nota_claude_media], ['Juiz Gemini', (m) => nota(m.nota_gemini_media), 'n', (m) => m.nota_gemini_media],
      ['Enviaria', (m) => pct1(m.enviaria_pct), 'n', (m) => m.enviaria_pct], ['Custo médio', (m) => rsP(m.custo_medio), 'n', (m) => m.custo_medio],
      ['Por aprovada', (m) => rsP(m.custo_por_aprovada), 'n', (m) => m.custo_por_aprovada],
      ['Tempo', (m) => (m.segundos_medio == null ? '—' : duracao(m.segundos_medio)), 'n', (m) => m.segundos_medio],
    ];
    const listaCm = (m) => ({ t: `<b>${esc(nomeMo(m))}</b> ${marcasCm(m)}`, s: `${m.rodadas} rodadas · ${pct1(m.pct_aprovadas)} aprovadas · nota ${nota(m.nota_claude_media)}`, v: rs(m.custo_por_aprovada), q: 'por aprovada' });
    const tipos = [...new Set(cms.flatMap((m) => Object.keys(m.por_tipo || {})))].sort();
    const porTipo = tipos.length ? `<p class="pj-meta" style="margin:10px 0 4px">Por tipo de peça (rodadas · aprovadas · nota média · custo por aprovada)</p>`
      + tabela('tipo', tipos, [['Tipo', (t) => `<b>${esc(t)}</b>`, '', (t) => t], ...cms.map((m) => [esc(nomeMo(m)), (t) => { const x = (m.por_tipo || {})[t]; return x ? `${x.rodadas} · ${x.aprovadas} · ${nota(x.nota_media)} · ${rs(x.custo_por_aprovada)}` : '—'; }, 'n'])],
        (t) => ({ t: `<b>${esc(t)}</b>`, s: cms.map((m) => { const x = (m.por_tipo || {})[t]; return `${esc(nomeMo(m))}: ${x ? `${x.rodadas} · ${x.aprovadas} · ${nota(x.nota_media)}` : '—'}`; }).join(' · '), v: '', q: '' })) : '';
    const explicaCm = 'As peças de um grupo podem sair por outro modelo, escolhido por pedido; cada peça entregue recebe a nota de um juiz cego (Claude). Os outros grupos seguem no Claude.';
    const secCm = recolhida('comparativo', 'Comparativo de qualidade', CP.rodadas || null, cms.length ? tabela('comparativo', cms, colsCm, listaCm) + porTipo
      + `<p class="pj-meta" style="margin-top:8px">${explicaCm} Notas de 0 a 10; "enviaria" é a parcela de votos em que o juiz mandaria a peça ao cliente.${CP.briefs && Object.keys(CP.briefs).length ? ' Briefs: ' + Object.entries(CP.briefs).map(([m, n]) => `${esc(m.replace(/^(claude|gemini)-/, ''))} ${n}`).join(' · ') + '.' : ''}</p>`
      : `<p class="vazio">${explicaCm}</p>`);
    // por conversa: as de teste somam numa linha só
    const cvs = g.conversas || [], testes = cvs.filter((c) => TESTE_CV.test(c.conversa || '')), reais = cvs.filter((c) => !TESTE_CV.test(c.conversa || ''));
    const somaP = (k) => ({ custo_usd: testes.reduce((s, c) => s + ((c[k] || {}).custo_usd || 0), 0), respostas: testes.reduce((s, c) => s + ((c[k] || {}).respostas || 0), 0) });
    const linhasCv = reais.concat(testes.length ? [{ conversa: 'testes internos', teste: testes.length, agente: '', hoje: somaP('hoje'), d7: somaP('d7'), mes: { ...somaP('mes'), media_resposta: null, max_resposta: null } }] : []);
    const subCv = (c) => c.teste ? `${c.teste} conversa${c.teste === 1 ? '' : 's'} de teste do fabricante e do atendente` : `${esc(ROT_AG[c.agente] || c.agente)}${c.ultima ? ' · última ' + esc(quandoBR(String(c.ultima).slice(0, 16))) : ''}`;
    const colsCv = [
      ['Conversa', (c) => `<b>${esc(c.conversa)}</b><small class="ga-t">${subCv(c)}</small>`, '', (c) => c.conversa],
      ['Hoje', (c) => rsU(c.hoje.custo_usd), 'n', (c) => c.hoje.custo_usd], ['7 dias', (c) => rsU(c.d7.custo_usd), 'n', (c) => c.d7.custo_usd],
      ['Mês', (c) => rsU(c.mes.custo_usd), 'n', (c) => c.mes.custo_usd], ['Respostas', (c) => c.mes.respostas, 'n', (c) => c.mes.respostas],
      ['Por resposta', (c) => c.teste ? '—' : `${rsP(c.mes.media_resposta)}<small class="ga-t">máx ${rs(c.mes.max_resposta)}</small>`, 'n', (c) => c.mes.media_resposta],
    ];
    const listaCv = (c) => ({ t: `<b>${esc(c.conversa)}</b>`, s: subCv(c), v: rs(c.mes.custo_usd), q: `no mês · ${c.mes.respostas} resp.` });
    const nCv = g.conversas_total != null ? g.conversas_total : cvs.length;
    const secCv = recolhida('conversa', 'Por conversa', nCv, tabela('conversa', linhasCv, colsCv, listaCv, 'nenhuma conversa com gasto')
      + (nCv > cvs.length ? `<p class="pj-meta" style="margin-top:8px">As ${cvs.length} de maior gasto no mês, de ${nCv}.</p>` : ''));
    // 5 · por dia (aberto): o dia aceso mostra a divisão por agente
    const serie = (g.serie || []).slice(-14);
    let ia = serie.findIndex((s) => s.dia === gaDia); if (ia < 0) ia = serie.length - 1;
    const detalheDia = (s) => !s ? '' : `<b>${esc(dataBR(s.dia))}</b> · ${rs(s.custo_usd)} em ${s.chamadas} chamada${s.chamadas === 1 ? '' : 's'}`
      + (Object.keys(s.por_agente || {}).length ? ' · ' + Object.entries(s.por_agente).map(([k, v]) => `${esc(ROT_AG[k] || k)} ${rs(v)}`).join(' · ') : '')
      + (Object.keys(s.por_provedor || {}).length ? ' · por provedor: ' + Object.entries(s.por_provedor).map(([k, v]) => `${esc(ROT_PV[k] || k)} ${rs(v)}`).join(' · ') : '')
      + (s.sem_custo ? ` · ${s.sem_custo} sem custo registrado` : '');
    const serieHTML = `<section class="sis-card ga-serie">${cabCard('Por dia', `<span class="sis-card-sub solta">últimos 14 dias, em ${cb ? 'R$' : 'US$'}</span>`)}
        <div data-montar="ga-serie"></div><p class="pj-meta" id="ga-dia" role="status" style="margin-top:8px">${detalheDia(serie[ia])}</p></section>`;
    if (serie.length) montar.push(() => {
      document.querySelector('[data-montar="ga-serie"]')?.replaceWith(sis.barras(serie.map((s) => ({ rot: dataBR(s.dia).slice(0, 2), valor: s.custo_usd, txt: s.custo_usd ? (cb ? UM.format(s.custo_usd * cb) : UM.format(s.custo_usd)) : '', aria: `${dataBR(s.dia)}: ${rs(s.custo_usd)}` })),
        { ativo: ia, trilho: 96, onClick: (i) => { gaDia = serie[i].dia; document.querySelectorAll('.ga-serie .sis-barra').forEach((b, j) => b.setAttribute('aria-pressed', String(j === i))); const el = $('#ga-dia'); if (el) el.innerHTML = detalheDia(serie[i]); } }));
    });
    // 6 · teto e avisos (aberto, sem tabela)
    const tetos = `<section class="sis-card dp-orc">${cabCard('Teto do mês', decidir)}
        <div class="dp-num"><b>${rs(M.custo_usd)}</b><span>de ${rs(T.teto_mes)} no total · hoje ${rs(D.custo_usd)} de ${rs(T.teto_dia)}</span></div>
        ${barra(T.pct_mes)}
        ${av.length ? `<ul class="sis-alertas">${av.map((a) => `<li class="sis-alerta${a.limiar >= 100 ? ' bad' : ''}"><div class="pj-al"><strong>${a.limiar >= 100 ? 'passou' : '80%'}</strong> · ${avTxt(a)}</div></li>`).join('')}</ul>` : '<p class="pj-meta">Nenhum teto passou de 80%.</p>'}
        <p class="pj-meta" style="margin-top:10px">O teto só avisa: cortar, desligar um agente ou pôr limite no Console é decisão sua.${O.hipotese ? ' O limite de hoje é provisório, até você decidir o seu.' : ''}</p></section>`;
    // 7 · assinatura, separada do dinheiro (recolhida)
    const am = A.mes || {};
    const secAs = recolhida('assinatura', 'Assinatura (sem custo por chamada)', null, `<div class="dp-num"><b>${tok(am.tokens)}</b><span>tokens no mês · equivalente em API ${rs(am.equivalente_usd)}, que não sai do caixa</span></div>
        <ul class="dp-comp">${(A.por_origem || []).map((o) => `<li><span>${esc(o.origem)}</span><b>${tok(o.tokens)} · ${rs(o.equivalente_usd)}</b></li>`).join('') || '<li><span>nada no mês</span><b>—</b></li>'}
          <li><span>hoje</span><b>${tok((A.hoje || {}).tokens)}</b></li></ul>
        <p class="pj-meta" style="margin-top:10px">Max: contexto do WhatsApp, ordens, despachante e rotina na nuvem. Tokens novos (entrada, cache novo e saída), sem o cache lido.</p>`);
    // 8 · de onde vem o número (recolhido)
    const secOr = recolhida('origem', 'De onde vem o número', null, `<p class="pj-meta">Cada chamada ao modelo do atendente, da Ponte e do fabricante grava uma linha no livro de gasto, com o custo que o próprio Claude devolve e os tokens (entrada, saída, cache). O custo do Gemini (Google) não vem pronto: é calculado pela tabela de preço dos modelos${PR.hipotese_formula ? ', e a fórmula ainda está em conferência' : ''}.</p>
        ${O.fonte ? `<p class="pj-meta" style="margin-top:6px">${esc(semCodigo(O.fonte))}</p>` : ''}
        ${H.ao_vivo_desde ? `<p class="pj-meta" style="margin-top:6px">Ao vivo desde ${esc(quandoBR(String(H.ao_vivo_desde).slice(0, 16)))}.</p>` : ''}
        ${H.reconstruidas ? `<p class="pj-meta" style="margin-top:6px">Antes disso: ${H.reconstruidas} trocas reconstruídas dos registros das conversas (${esc(dataBR(H.desde))} a ${esc(dataBR(H.ate))}), ${H.com_custo} com custo gravado (${rs(H.custo_usd)}); ${H.reconstruidas - H.com_custo} só contadas, sem custo.</p>` : ''}
        ${cb ? `<p class="pj-meta" style="margin-top:6px">Real a ${brl(cb, 2)} por dólar${g.cambio.hipotese ? ' (hipótese)' : ''}.</p>` : ''}${O.erro ? `<p class="pj-meta">${esc(semCodigo(O.erro))}</p>` : ''}`);
    return aviso + faixa + `<div class="pj-grid">
        <div class="pj-col g7">${tabAg}${secPv}${secMo}${secCm}${secCv}</div>
        <div class="pj-col g5">${serieHTML}${tetos}${secAs}${secOr}</div>
      </div>`;
  }

  // ── CYBERSECURITY (16/11/2026) ─────────────────────────
  // A postura de segurança da casa. O dado vem pronto do repo (payload.seguranca, 40-operacao-rotinas/ferramentas/seguranca.py:
  // os controles de seguranca/CONTROLES.json e os sinais que a máquina relê todo dia em seguranca/SINAIS.json). Aqui só se
  // desenha: o que está aberto na mão do operador e com a casa, por superfície, os sinais do dia, o plano, os exercícios de
  // ataque, os incidentes e o que já está de pé (recolhido).
  const SG_SEV = { critico: ['crítico', 'bad'], alto: ['alto', 'warn'], medio: ['médio', ''] };
  const sgSev = (s) => (SG_SEV[s] ? chip(SG_SEV[s][0], SG_SEV[s][1]) : '');
  const sgTom = (n) => (n == null ? '' : n < 50 ? 'mau' : n < 80 ? 'meio' : 'bom');
  const sgBarra = (pct, rot, extra = '') => (pct == null ? '' : `<div class="sis-prog sg-prog ${sgTom(pct)}${extra}" role="img" aria-label="${esc(rot)}"><i style="width:${Math.max(0, Math.min(100, pct))}%"></i></div>`);
  const sgDias = (n) => (n > 0 ? `há ${n} ${n === 1 ? 'dia' : 'dias'}` : '');
  function sgItem(c) {
    const meta = [esc(c.superficie_nome || ''), sgDias(c.dias), c.dono === 'casa' && c.fase != null ? `etapa ${esc(c.fase)}` : ''].filter(Boolean).join(' · ');
    return `<li class="sis-item sg-item">
        <div class="sg-l1">${sgSev(c.sev)}<b class="sg-tit">${esc(c.titulo)}</b></div>
        ${c.porque ? `<p class="sg-pq">${esc(c.porque)}</p>` : ''}
        ${c.ato ? `<p class="sg-ato"><span>O que fecha:</span> ${esc(c.ato)}</p>` : ''}
        <div class="sg-meta"><span>${meta}</span>${c.estado === 'nao_conferido' ? chip('não conferido') : ''}</div>
      </li>`;
  }
  function segurancaHTML() {
    const s = dados.seguranca;
    if (!s || s.erro || !s.contagem) return `<section class="sis-card">${cabCard('Cybersecurity')}<p class="vazio">Não consegui ler a postura de segurança${s && s.erro ? ': ' + esc(semCodigo(s.erro)) : ''}. O resto do sistema segue.</p></section>`;
    const C = s.contagem;
    if (!C.total) return `<section class="sis-card">${cabCard('Cybersecurity')}<p class="vazio">Nenhum controle de segurança registrado ainda. Quando a conferência rodar, a postura aparece aqui.</p></section>`;
    const pend = s.pendentes || [], sin = s.sinais || {}, regr = sin.regressoes || [];
    // 1 · aviso: o estado numa frase, a nota em barra e o que caiu desde a última leitura
    const nota = s.nota;
    const aviso = `<section class="sis-aviso ${esc(s.estado || 'atencao')} pj-aviso sg-topo" aria-label="Postura de segurança">
        <span class="sis-estado"><span>${esc(s.rotulo || '')}</span></span>
        <div><div class="sis-aviso-m">${esc(s.frase || '')}</div>${sgBarra(nota, `nota ${nota} de 100`)}
          ${regr.length ? `<div class="sis-aviso-a sg-regr">Caiu o que estava de pé: ${regr.map((r) => `<strong>${esc(r.titulo)}</strong>`).join(' · ')}.</div>` : ''}
          <div class="sis-aviso-a">Conferido em ${esc(dataBR(s.conferido_em, 'data não registrada'))}. A máquina relê os sinais todo dia.</div></div>
      </section>`;
    // 2 · faixa de números
    const faixa = `<section class="sis-card sis-stats pj-stats" aria-label="Segurança em números">
        ${st(nota == null ? '—' : nota, 'nota, de 0 a 100', nota != null && nota < 50 ? 'bad' : nota != null && nota < 80 ? 'warn' : '')}
        ${st(C.critico, 'críticos abertos', C.critico ? 'bad' : '')}
        ${st(C.alto, 'altos abertos', C.alto ? 'warn' : '')}
        ${st(C.do_operador, 'na tua mão')}
        ${st(C.nao_conferido, 'não conferidos')}
        ${st(`${C.ok} de ${C.total}`, 'de pé')}
      </section>`;
    // 3 · os pendentes, na ordem que o seguranca.py dá (severidade, etapa)
    const lista = (cs) => (cs.length ? `<ul class="sis-lista sg-lista">${cs.map(sgItem).join('')}</ul>` : '<p class="vazio">Nada pendente aqui.</p>');
    const tomDe = (cs) => (cs.some((c) => c.sev === 'critico') ? 'bad' : cs.some((c) => c.sev === 'alto') ? 'warn' : '');
    const doOperador = pend.filter((c) => c.dono === 'operador'), daCasa = pend.filter((c) => c.dono === 'casa');
    const secao = (tit, cs, nota2) => `<section class="sis-card sg-sec">${cabCard(tit, chip(`<span class="n">${cs.length}</span>`, cs.length ? tomDe(cs) : ''))}${nota2 ? `<p class="pj-meta" style="margin-bottom:6px">${nota2}</p>` : ''}${lista(cs)}</section>`;
    const esquerda = secao('Na tua mão', doOperador, 'o que depende de um ato seu, do mais grave ao menos grave')
      + secao('Com a casa', daCasa, 'o que a casa fecha, etapa por etapa do plano');
    // 4 · por superfície
    const PIOR = { critico: ['crítico', 'bad'], alto: ['alto', 'warn'], medio: ['médio', ''] };
    const sup = (s.superficies || []).map((x) => {
      const p = PIOR[x.pior];
      return `<li><div class="sg-sup-h"><b>${esc(x.nome)}</b>${p ? chip(p[0], p[1]) : chip('em ordem', 'ok')}</div>
          ${sgBarra(x.nota, `${x.nome}: nota ${x.nota} de 100`)}
          <small>${x.abertos ? `${x.abertos} ${x.abertos === 1 ? 'pendente' : 'pendentes'} de ${x.total}` : `tudo de pé, ${x.total} ${x.total === 1 ? 'controle' : 'controles'}`}${x.nota != null ? ` · nota ${x.nota}` : ''}</small></li>`;
    }).join('');
    const secSup = `<section class="sis-card">${cabCard('Por superfície')}${sup ? `<ul class="sg-sup">${sup}</ul>` : '<p class="vazio">Nenhuma superfície registrada.</p>'}</section>`;
    // 5 · sinais de hoje (o que a máquina conferiu sozinha)
    const emBSB = (iso) => { const t = new Date(iso); if (isNaN(t)) return ''; const b = new Date(t.getTime() - 3 * 36e5).toISOString(); return `${dataBR(b.slice(0, 10))} ${b.slice(11, 16)}`; };
    const SIN = { ok: ['ok', 'em ordem'], aberto: ['aberto', 'aberto'], nao_conferido: ['nc', 'não conferido'] };
    const itensS = sin.itens || [];
    const secSin = `<section class="sis-card">${cabCard('Sinais de hoje', sin.em ? `<span class="sis-card-sub solta">lidos em ${esc(emBSB(sin.em))}</span>` : '')}
        ${!sin.em ? '<p class="vazio">Ainda sem leitura automática.</p>' : itensS.length ? `<ul class="sg-sin">${itensS.map((i) => { const k = SIN[i.estado] || SIN.nao_conferido; return `<li><span class="sg-ponto ${k[0]}" role="img" aria-label="${k[1]}"></span><div><b>${esc(i.onde)}</b><span>${esc(i.frase)}</span></div></li>`; }).join('')}</ul>` : '<p class="vazio">A leitura de hoje não trouxe sinal.</p>'}</section>`;
    // 6 · o plano, por etapa
    const fases = s.fases || [];
    const secPlano = `<section class="sis-card">${cabCard('Plano')}${fases.length ? `<ul class="sg-sup">${fases.map((f) => { const pct = f.total ? Math.round((100 * f.feitos) / f.total) : null; return `<li><div class="sg-sup-h"><b>${esc(f.nome)}</b><small>${f.feitos} de ${f.total}</small></div>${sgBarra(pct, `${f.nome}: ${f.feitos} de ${f.total} feitos`)}</li>`; }).join('')}</ul>` : '<p class="vazio">Nenhuma etapa registrada.</p>'}</section>`;
    // 7 · exercícios de ataque
    const EX = { 'em dia': ['em dia', 'ok'], atrasado: ['atrasado', 'bad'], nunca: ['nunca feito', 'warn'] };
    const exs = s.exercicios || [];
    const secEx = `<section class="sis-card">${cabCard('Exercícios de ataque', chip(`<span class="n">${exs.length}</span>`))}${exs.length ? `<ul class="sg-ex">${exs.map((e) => { const k = EX[e.estado] || [e.estado, '']; return `<li><div class="sg-sup-h"><b>${esc(e.nome)}</b>${chip(esc(k[0]), k[1])}</div>
          ${e.ultimo ? `<p class="pj-meta">Último em ${esc(dataBR(e.ultimo))}${e.resultado ? `: ${esc(e.resultado)}` : ''}.</p>` : ''}
          ${e.proximo ? `<p class="pj-meta">Próximo em ${esc(dataBR(e.proximo))}.</p>` : e.cadencia_dias ? `<p class="pj-meta">A cada ${e.cadencia_dias} dias, a partir do primeiro.</p>` : ''}</li>`; }).join('')}</ul>` : '<p class="vazio">Nenhum exercício registrado.</p>'}</section>`;
    // 8 · incidentes registrados (até 8)
    const inc = s.incidentes || [];
    const secInc = `<section class="sis-card">${cabCard('Incidentes registrados', chip(`<span class="n">${inc.length}</span>`))}${inc.length ? `<ul class="dp-comp sg-inc">${inc.slice(0, 8).map((i) => `<li><span>${esc(i.titulo)}</span><b>${esc(dataBR(i.data))}</b></li>`).join('')}</ul>${inc.length > 8 ? `<p class="pj-meta" style="margin-top:6px">e mais ${inc.length - 8}</p>` : ''}` : '<p class="vazio">Nenhum incidente registrado.</p>'}</section>`;
    // 9 · de pé (recolhido): o que já cumpre, com o aceito marcado
    const dp = s.de_pe || [];
    const secDePe = dp.length ? `<section class="sis-card pj-sec sg-sec"><details data-k="seguranca|de-pe" aria-label="De pé, ${dp.length}"><summary><h2>De pé</h2>${chip(`<span class="n">${dp.length}</span>`, 'ok')}</summary>
        <ul class="sis-lista sg-lista">${dp.map((c) => `<li class="sis-item sg-item sg-ok"><div class="sg-l1"><b class="sg-tit">${esc(c.titulo)}</b>${c.estado === 'aceito' ? chip('aceito', 'warn') : ''}</div>
          <div class="sg-meta"><span>${esc(c.superficie_nome || '')}${c.fechado_em ? ` · fechado em ${esc(dataBR(c.fechado_em))}` : ''}</span></div></li>`).join('')}</ul></details></section>` : '';
    return aviso + faixa + `<div class="pj-grid">
        <div class="pj-col g7">${esquerda}</div>
        <div class="pj-col g5">${secSup}${secSin}${secPlano}${secEx}${secInc}${secDePe}</div>
      </div>`;
  }
