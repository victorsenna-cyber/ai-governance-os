// Continuum-Analytics · Projetos — o núcleo (I39, 16/11/2026, PLANO-ITERACAO-SISTEMA.md lote 9).
// Estado, leitura, desenho, entrada e as telas Com você, Decisões, Mensagens e Prazos; baixa projetos-telas.js e
// projetos-agenda.js quando a tela pedida mora numa delas (parte(), comPartes()). Script comum, sem módulo e sem etapa de
// build: o que se declara no topo daqui as outras duas partes enxergam (e o contrário). Edita-se aqui; o publicar.py sobe
// com o nome com hash. Até 16/11/2026 este código morava em linha no index.html, dentro de um (() => { … })().
  const $ = (s) => document.querySelector(s);
  const cfg = window.PAINEL_CONFIG;
  // o aviso com desfazer mora no sistema.js (I07); se a raiz ainda servir o sistema.js antigo, a tela segue sem ele
  if (!sis.toast) Object.assign(sis, { toast: () => ({ fechar() {} }), toastFechar() {}, toastDesfazer: () => false });
  const sb =window.supabase.createClient(cfg.supabaseUrl, cfg.supabaseKey, { auth: { persistSession: true, detectSessionInUrl: true } });
  let dados = null, aba = 'comvoce', soAtivas = true, conta = '', dono = '';   // dono (I14): '' tudo · 'nos' comigo · 'fora' com o cliente
  let escolhas = {}, escolhasOk = true, enviando = false;   // decisões: a letra clicada, lida de public.decisoes_escolhas
  const rascunhos = {};                                     // ajuste digitado e ainda não enviado, por decisão
  let acoes = [], acoesOk = true, aberto = null;            // 06/11/2026: feito · descartar · nova data · nota · fase (public.painel_acoes)
  const alvos = {};                                         // chave → o que o botão resolve
  // as nove telas desta página (D7: os grupos da barra lateral são por intenção; a Operação abre primeiro)
  // 16/11/2026 (I02): "Com você" abre o sistema e substitui a Hoje; #hoje vira apelido dela
  const ABAS = ['comvoce', 'operacao', 'comercial', 'projetos', 'decisoes', 'mensagens', 'prazos', 'agenda', 'onboarding', 'entregaveis', 'despachante', 'gasto', 'seguranca', 'leads', 'trafego', 'whatsapp'];   // 21/11/2026: WhatsApp (QR e quedas), grupo Agir · 16/11/2026: Cybersecurity, grupo Automação · 15/11/2026: Leads (CRM da página de vendas), grupo Contas ·  11/11/2026: Despachante, grupo Automação · Agenda, grupo Agir · 13/11/2026: Gasto de API, grupo Automação
  const COM_FILTRO = ['comvoce', 'projetos', 'decisoes', 'mensagens', 'prazos', 'onboarding', 'entregaveis'];   // as telas que leem Ativas · Todas · conta
  const COM_DONO = ['prazos', 'projetos'];   // as telas que leem Tudo · Comigo · Com o cliente (I14)
  const COM_TEXTO = ['prazos', 'projetos', 'entregaveis', 'despachante', 'seguranca', 'comercial', 'leads'];   // "filtrar nesta tela" (I14.2, tecla F)
  const apelido = (h) => (h === 'hoje' ? 'comvoce' : h);
  // ── partes da página (I39, 16/11/2026) ─────────────────
  // O núcleo (projetos-nucleo.js) desenha Com você, Decisões, Mensagens e Prazos; Operação, Projetos, Comercial, Onboarding,
  // Entregáveis, Leads, Despachante e Gasto moram em projetos-telas.js, e a Agenda em projetos-agenda.js, baixados quando a
  // tela é pedida. Os três são scripts comuns (sem módulo): o que um declara no topo o outro enxerga. O publicar.py troca os
  // nomes pelos com hash (cache longo); aqui ficam os nomes da fonte.
  const PARTES = { telas: 'projetos-telas.js', agenda: 'projetos-agenda.js', whatsapp: 'projetos-whatsapp.js', trafego: 'projetos-trafego.js' };
  const PARTE_DA_TELA = { operacao: 'telas', comercial: 'telas', projetos: 'telas', onboarding: 'telas', entregaveis: 'telas', despachante: 'telas', gasto: 'telas', seguranca: 'telas', leads: 'telas', agenda: 'agenda', whatsapp: 'whatsapp', trafego: 'trafego' };
  const parteOk = {}, partes = {};
  function parte(p) {
    if (parteOk[p]) return Promise.resolve();
    if (!partes[p]) partes[p] = new Promise((ok, falha) => {
      const s = document.createElement('script'); s.src = PARTES[p];
      s.onload = () => { parteOk[p] = true; ok(); };
      s.onerror = () => { delete partes[p]; s.remove(); falha(new Error('não baixou ' + PARTES[p])); };
      document.head.append(s);
    });
    return partes[p];
  }
  // o clique (ou a busca) que cai num nome de uma parte ainda não baixada: baixa a parte e repete; sem rede, avisa
  function comPartes(fn) {
    const tenta = (n) => {
      try { return fn(); } catch (e) {
        const falta = ['telas', 'agenda', 'whatsapp'].find((p) => !parteOk[p]);
        if (!(e instanceof ReferenceError) || !falta || n > 2) throw e;
        return parte(falta).then(() => tenta(n + 1), () => sis.toast('Não consegui abrir agora: confira a conexão e tente de novo.'));
      }
    };
    return tenta(0);
  }
  // 09/11/2026: aba Mensagens — espelho da fila do mensageiro (public.mensagens_fila) e o clique (public.mensagens_escolhas)
  let mensagens = [], msgEscolhas = {}, msgOk = true, msgEnviando = false;
  const msgRascunho = {}, msgNum = {};
  let caixa = null;                                         // kpis, dre, projeção e contrapartes do Caixa (rpc painel_dados), para a Operação e a busca
  // estado só de tela (nada disso grava): dia escolhido no calor, ficha aberta no funil, mês aceso na previsão, formulário do novo entregável
  let prazoDia = null, fichaAberta = null, prevAtivo = null, novoAberto = false, depois = null, ultimaAba = null;
  // 16/11/2026 (lote 6): a vista de Projetos (I13), o filtro de texto por tela (I14, não grava), os tipos ligados em Prazos
  // (I23), o "+ prazo" aberto (I30: 'cv' na Com você ou o nome da conta) e as etapas da régua abertas no lugar (I27)
  let vistaProj = 'cartoes', tabAberta = null, novoPrazo = null;
  const textos = {}, tiposPrazo = new Set(), onbAbertos = new Set();
  // I14.3: conta, dono e vista se guardam neste aparelho; a aba não (abre sempre pela Com você ou pelo endereço)
  try { const p = JSON.parse(localStorage.getItem('projetos.ui') || 'null'); if (p) { soAtivas = p.soAtivas !== false; if (['', 'nos', 'fora'].includes(p.dono)) dono = p.dono; if (typeof p.conta === 'string') conta = p.conta; if (p.vista === 'tabela') vistaProj = 'tabela'; } } catch (e) {}
  if (location.hash && ABAS.includes(apelido(location.hash.slice(1)))) aba = apelido(location.hash.slice(1));
  // vindo da busca do Caixa (F6): ?conta=, ?dec=, ?ficha= (a URL se limpa no primeiro desenho)
  const QS = new URLSearchParams(location.search);
  if (QS.get('conta')) { conta = QS.get('conta'); soAtivas = false; }
  if (QS.get('ficha')) fichaAberta = QS.get('ficha');
  if (QS.get('dec')) depois = () => rolarAte(document.querySelector(`article[data-dec="${CSS.escape(QS.get('dec'))}"]`));
  if (QS.get('ficha')) depois = () => { if (aba !== 'comercial' || !abrirFichaModal(QS.get('ficha'))) rolarAte(document.getElementById('com-' + QS.get('ficha'))); };
  window.addEventListener('hashchange', () => { const h = apelido(location.hash.slice(1)); if (ABAS.includes(h) && h !== aba) { aba = h; window.scrollTo(0, 0); desenhar(); } });

  // ── utilidades ─────────────────────────────────────────
  // 16/11/2026 (I33): as peças comuns das duas páginas moram no sistema.js (bloco "I33"); aqui não há cópia delas
  const { esc, brl, dataBR, chip, kpi, stat: st, cab: cabCard } = sis;
  const diaSemana = ['dom', 'seg', 'ter', 'qua', 'qui', 'sex', 'sáb'];
  const MES = ['jan', 'fev', 'mar', 'abr', 'mai', 'jun', 'jul', 'ago', 'set', 'out', 'nov', 'dez'];
  const relativo = (dias) => dias == null ? 'sem data' : dias < 0 ? `venceu há ${-dias}d` : dias === 0 ? 'hoje' : dias === 1 ? 'amanhã' : `em ${dias}d`;
  const classeDias = (dias) => dias == null ? '' : dias < 0 ? 'venc' : dias <= 7 ? 'perto' : '';
  // 16/11/2026 (I35): "hoje" é o dia de Brasília de verdade, não o dia em que o dado foi gerado (dados.hoje); se a
  // publicação parou, os prazos seguem contando pelo calendário e o topo avisa "dado de ontem"
  const hojeReal = () => new Date(Date.now() - 3 * 36e5).toISOString().slice(0, 10);
  const hoje = () => hojeReal();
  const entreDias = (a, b) => Math.round((Date.parse(b + 'T12:00:00Z') - Date.parse(a + 'T12:00:00Z')) / 864e5);
  const diasAte = (iso) => { if (!iso) return null; const a = new Date(iso + 'T00:00:00'), b = new Date(hoje() + 'T00:00:00'); return Math.round((a - b) / 86400000); };
  // o gerador manda "dias" já contados a partir do dia em que rodou; com o dado de outro dia, reconta-se aqui pelo dia real:
  // pela data, quando ela vem junto; senão, deslocando pelo atraso (prazo: menos; idade: mais)
  function ajustarDias(d) {
    if (!d || !d.hoje) return d;
    const delta = entreDias(String(d.hoje).slice(0, 10), hojeReal());
    if (!(delta > 0)) return d;
    const h = hojeReal();
    const ate = (o, k, data) => { if (o && o[k] != null) o[k] = data ? diasAte(data) : o[k] - delta; else if (o && data && k in o) o[k] = diasAte(data); };
    const desde = (o, k) => { if (o && o[k] != null) o[k] += delta; };
    (d.contas || []).forEach((c) => {
      (c.marcos || []).forEach((m) => { ate(m, 'dias', m.prazo); if (m.prazo && !m.feito) m.vencido = m.prazo < h; });
      (c.tasks || []).forEach((t) => { ate(t, 'dias', t.prazo); if (t.prazo) t.vencido = t.prazo < h; });
      (c.a_receber || []).forEach((r) => ate(r, 'dias', r.vencimento));
      if (c.marco_prazo) c.marco_dias = diasAte(c.marco_prazo);
      desde(c, 'sem_toque_dias');
      if (c.sem_resposta) desde(c.sem_resposta, 'dias');
      const o = c.onboarding;
      if (o) {
        desde(o, 'dias_desde_d0');
        (o.regua || []).forEach((r) => { ate(r, 'dias', r.prazo); if (!r.feito && r.prazo && r.dias < 0 && ['aberto', 'vence_logo'].includes(r.estado)) r.estado = 'vencido'; });
        (o.pendencias_cliente || []).forEach((p) => { if (p.prazo) p.vencido = p.prazo < h; });
      }
    });
    (d.tasks_casa || []).forEach((t) => { ate(t, 'dias', t.prazo); if (t.prazo) t.vencido = t.prazo < h; });
    ((d.comercial || {}).itens || []).forEach((i) => desde(i, 'sem_toque_dias'));
    (d.sem_resposta || []).forEach((s) => desde(s, 'dias'));
    (d.entregaveis || []).forEach((e) => { ate(e, 'folga_dias'); if (e.folga_dias != null) e.atrasado = e.folga_dias < 0; });
    return d;
  }
  const FASES = { prospecto: 'prospecto', proposta: 'proposta', fundar: 'fundar', construir: 'construir', operar: 'operar', pausada: 'pausada', encerrada: 'encerrada', arquivada: 'arquivada' };
  const UM = new Intl.NumberFormat('pt-BR', { minimumFractionDigits: 1, maximumFractionDigits: 1 });
  const inicial = (s) => esc(String(s || '·').trim().charAt(0).toUpperCase());
  const circulo = (s) => `<span class="sis-ic" aria-hidden="true">${inicial(s)}</span>`;
  const ponto = (cor, rot) => `<span class="sis-ponto ${esc(cor || '')}" role="img" aria-label="${esc(rot || cor || '')}"></span>`;
  const tomFaixa = (f) => ({ verde: 'ok', amarelo: 'warn', vermelho: 'bad' }[f] || '');
  const ICO = {
    caixa: '<path d="M3 7h15a3 3 0 0 1 3 3v7a3 3 0 0 1-3 3H6a3 3 0 0 1-3-3z"/><path d="M3 7V6a2 2 0 0 1 2-2h11"/><path d="M16 14h2"/>',
    receber: '<path d="M17 7 7 17M15 17H7V9"/>',
    pipeline: '<path d="M3 5h18l-7 8v6l-4 2v-8z"/>',
    onboarding: '<path d="M5 21V4h11l-2 4 2 4H5"/>',
    saude: '<path d="M3 12h4l3-7 4 14 3-7h4"/>',
    ttfv: '<circle cx="12" cy="12" r="8.5"/><path d="M12 7.5V12l3 2"/>',
    ativacao: '<path d="M5 12.5l4.5 4.5L19 7.5"/>',
    prazos: '<rect x="3.5" y="5" width="17" height="15.5" rx="2.5"/><path d="M3.5 9.5h17M8 3v4M16 3v4"/>',
    ficha: '<path d="M6 3.5h9l3 3v14H6z"/><path d="M9 10h6M9 14h6"/>',
    alerta: '<path d="M12 4 3 19.5h18z"/><path d="M12 10v4.5M12 17h.01"/>',
    proposta: '<path d="M6 3.5h12v17H6z"/><path d="M9 8h6M9 12h6M9 16h3"/>',
    vivos: '<circle cx="9" cy="9" r="3.5"/><path d="M3 20c0-3.3 2.7-6 6-6s6 2.7 6 6M16 5.5a3.5 3.5 0 0 1 0 7M18 14c2 .8 3 2.6 3 6"/>',
  };
  sis.icones(ICO);   // os ícones desta página entram no registro do sis.ic, que o sis.kpi usa
  const ic = (k) => sis.ic(k);
  // marcação de fonte do payload (3.2 · 16/11/2026, I19.3 e I35): "atualizando…" enquanto lê; depois há quanto tempo o dado
  // foi gerado; dado de outro dia fica âmbar ("dado de ontem") e ganha a linha de aviso sobre a tela (#velho)
  let lendo = false, lidoEm = 0;
  function geradoMs() {
    const g = String((dados && dados.gerado_em) || '').trim();
    if (!g) return null;
    const t = /[zZ]|[+-]\d\d:?\d\d$/.test(g) ? Date.parse(g.replace(' ', 'T')) : Date.parse(g.replace(' ', 'T') + (/T?\d\d:\d\d$/.test(g) ? ':00' : '') + '-03:00');
    return isFinite(t) ? t : null;
  }
  const atrasoDado = () => (dados && dados.hoje ? Math.max(0, entreDias(String(dados.hoje).slice(0, 10), hojeReal())) : 0);
  function fonteDados() {
    if (lendo) return { txt: 'atualizando…', cls: 'sem' };
    if (!dados) return { txt: 'não lido', cls: 'sem' };
    const atraso = atrasoDado();
    if (atraso >= 1) return { txt: atraso === 1 ? 'dado de ontem' : `dado de ${atraso} dias atrás`, cls: 'velho' };
    const t = geradoMs();
    if (t == null) return { txt: 'sem a hora do dado', cls: 'velho' };
    const min = Math.max(0, Math.round((Date.now() - t) / 6e4));
    const txt = min < 1 ? 'atualizado agora' : min < 60 ? `atualizado há ${min} min` : `atualizado há ${Math.floor(min / 60)} h${min % 60 ? ' ' + (min % 60) + ' min' : ''}`;
    return { txt, cls: min > 24 * 60 ? 'velho' : '' };
  }
  function pintarSinc() {
    const f = fonteDados(), sinc = document.querySelector('[data-sis-sinc]');
    if (sinc) {
      sinc.className = 'sis-src ' + f.cls; sinc.querySelector('span').textContent = f.txt;
      const g = dados && dados.gerado_em ? String(dados.gerado_em) : '';
      sinc.title = [g ? `dado gerado em ${dataBR(g.slice(0, 10))} às ${g.slice(11, 16)}` : '', lidoEm ? `lido às ${new Date(lidoEm).toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit' })}` : ''].filter(Boolean).join(' · ');
    }
    const v = document.getElementById('velho'), atraso = atrasoDado();
    if (v) {
      v.hidden = !(dados && atraso >= 1);
      if (!v.hidden) {
        const g = String(dados.gerado_em || dados.hoje || '');
        v.innerHTML = `<i></i><span><b>${atraso === 1 ? 'Dado de ontem' : `Dado de ${atraso} dias atrás`}</b> · gerado em ${esc(dataBR(g.slice(0, 10)))}${g.length > 10 ? ' às ' + esc(g.slice(11, 16)) : ''}. Os prazos contam a partir de hoje, ${esc(dataBR(hojeReal()))}; o que mudou depois disso ainda não está aqui.</span>`;
      }
    }
  }
  const fonteHTML = () => { const f = fonteDados(); return `<p class="sis-src ${f.cls}"><i></i>${esc(f.txt)}</p>`; };
  function rolarAte(el) {
    if (!el) return;
    el.scrollIntoView({ behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth', block: 'start' });
    el.classList.add('alvo'); setTimeout(() => el.classList.remove('alvo'), 2400);
  }
  // 16/11/2026 (I18): erro, vazio e "ainda não ligado" na língua de quem usa; nome de arquivo e mensagem do banco só no
  // "detalhe técnico", recolhido. naoLigado devolve HTML (vai num div, nunca num p); o: { a: feminino, depois: a frase seguinte }
  const tecnico = (html) => `<details class="pj-tec"><summary>detalhe técnico</summary><span>${html}</span></details>`;
  const naoLigado = (oQue, arquivo, o = {}) => `<span class="pj-nao-ligado">${esc(oQue)} ainda não está ligad${o.a ? 'a' : 'o'} no banco.${o.depois ? ' ' + esc(o.depois) : ''}</span>${tecnico(`Falta rodar o <code>${esc(arquivo)}</code> no SQL Editor do Supabase.`)}`;
  const vazio = (frase, proximo) => `<p class="vazio">${esc(frase)}${proximo ? ` <span class="vazio-prox">${esc(proximo)}</span>` : ''}</p>`;
  // a leitura que falhou agora (rede, servidor) não é a peça que falta no banco: a primeira pede "tentar de novo", a segunda, o SQL
  const faltaNoBanco = (e) => !!e && (/^(PGRST20[02]|PGRST205|42P01|42883)$/.test(String(e.code || '')) || /does not exist|não existe|could not find|schema cache/i.test(String(e.message || '')));
  const falhaLeitura = (oQue) => `<span>Não consegui ler ${esc(oQue)} agora.</span> <button type="button" class="pj-link" data-recarregar>Tentar de novo</button>`;
  const motivoErro = (e) => (/failed to fetch|network|load failed/i.test(String((e && e.message) || '')) ? 'sem conexão com o servidor' : 'o servidor recusou');

  // ── ações sobre prazos e contas (06/11/2026 · 16/11/2026: um toque e desfazer, I07) ───────────
  const ROT = { feito: 'feito', descartar: 'descartado', nova_data: 'nova data', nota: 'nota', fase: 'fase', reabrir: 'volta para a fila' };
  // 11/11/2026: subprojeto (conta_mae) e parceiro (parceiros/…) vão pelo NOME da conta; o servidor resolve por contas_da_casa.pasta_da_conta.
  // Conta comum de clientes/ segue pela pasta (segundo segmento do caminho).
  function pastaDe(c) { const p = (c.arquivos && c.arquivos.painel) || ''; return (c.conta_mae || p.startsWith('parceiros/')) ? c.conta : (p.split('/')[1] || c.conta); }
  function alvoDe(alvo, pasta, ref, prazo, rotulo) {
    const k = [alvo, pasta || '', ref || '', prazo || ''].join('|');
    return (alvos[k] = { k, alvo, pasta, ref: ref || '', prazo: prazo || null, rotulo });
  }
  // a ação mais recente sobre o alvo
  const chaveAcao = (a) => [a.alvo, a.conta || '', a.ref || '', a.prazo || ''].join('|');
  const ultimaAcao = (x) => acoes.find((a) => chaveAcao(a) === x.k);
  const riscado = (x) => { const a = x && ultimaAcao(x); return !!(a && !a.erro && (a.acao === 'feito' || a.acao === 'descartar' || (a.acao === 'fase' && ['pausada', 'encerrada', 'arquivada'].includes(a.valor)))); };
  // tratado: a última ação mexeu no alvo (feito, descartado, outra data, fase) e não falhou; nota sozinha não trata
  const tratado = (x) => { const a = x && ultimaAcao(x); return !!(a && !a.erro && a.acao !== 'nota'); };
  // de quem é o próximo passo (I03, I14): o gerador manda de_quem; sem ele, a mesma regra do gerador sobre o dono
  const deQuem = (dq, dono) => dq || (/operador|continuum|claude|fable|sess[aã]o|n[oó]s|opera[cç][aã]o/i.test(dono || '') ? 'nos' : 'fora');

  // I20: depois de uma ação, só a linha se redesenha (data-linha → a função que a desenhou); o resto da tela fica onde está
  let linhasReg = {}, linhaSeq = 0;
  function comLinha(k, desenho) { const id = 'L' + (++linhaSeq); linhasReg[id] = { k, fn: () => desenho(id) }; return desenho(id); }
  function atualizarLinhas(k) {
    const els = [...document.querySelectorAll('[data-linha]')].filter((el) => linhasReg[el.dataset.linha] && linhasReg[el.dataset.linha].k === k);
    if (!els.length) { desenhar(); return; }
    const foco = document.activeElement;
    let focar = null;
    els.forEach((el) => {
      const tinha = foco && el.contains(foco);
      const t = document.createElement('template'); t.innerHTML = linhasReg[el.dataset.linha].fn().trim();
      const novo = t.content.firstElementChild;
      el.replaceWith(...t.content.childNodes);
      if (tinha && novo) focar = novo;
    });
    if (focar) { const b = focar.querySelector('.acao-form .acao-nota, [data-desfazer-acao], [data-acao-ja], button, [tabindex="0"]'); if (b) b.focus(); }
    if ((textos[aba] || '').trim()) aplicarTexto();
  }

  // a linha de ação (I07): Feito · +1 dia · +7 dias · ⋯ (o formulário de antes: nota, descartar, data livre)
  function acaoUI(x, opc = {}) {
    if (!x || !acoesOk) return '';
    const a = ultimaAcao(x), k = esc(x.k);
    const botoes = `<span class="acao-linha"><button type="button" class="sis-btn fantasma acao-b" data-acao-ja="feito" data-chave="${k}">Feito</button><button type="button" class="sis-btn fantasma acao-b" data-acao-ja="d1" data-chave="${k}" aria-label="Adiar um dia">${opc.curto ? '+1' : '+1 dia'}</button><button type="button" class="sis-btn fantasma acao-b" data-acao-ja="d7" data-chave="${k}" aria-label="Adiar sete dias">${opc.curto ? '+7' : '+7 dias'}</button><button type="button" class="sis-btn fantasma acao-b mais" data-acao-mais="${k}" aria-expanded="${aberto === x.k}" aria-label="Mais: nota, descartar, outra data">⋯</button></span>`;
    if (!a) return botoes;
    const o = ROT[a.acao] + (a.acao === 'nova_data' ? ' → ' + dataBR(a.valor) : '') + (a.acao === 'fase' ? ' → ' + (FASES[a.valor] || a.valor) : '');
    if (a.erro) return `<span class="acao-estado erro" role="status">não salvou: ${esc(a.erro)} · <button type="button" data-acao-repetir="${a.id}">tentar de novo</button></span>${botoes}`;
    if (!a.aplicado_em) return `<span class="acao-estado" role="status">${esc(o)} · salvando (até 2 min) <button type="button" data-desfazer-acao="${a.id}">desfazer</button></span>${a.acao === 'nota' ? botoes : ''}`;
    return `<span class="acao-estado" role="status">✓ ${esc(o)} · salvo</span>${a.acao === 'nota' ? botoes : ''}`;
  }
  // a data da linha se clica: vira um campo de data e grava nova_data (I07.3)
  function dataUI(x, prazo, cls = '') {
    const txt = prazo ? dataBR(prazo) : '—';
    if (!x || !acoesOk || tratado(x)) return `<b class="q ${cls}">${txt}</b>`;
    return `<button type="button" class="pj-data q ${cls}" data-data-chave="${esc(x.k)}" aria-label="Prazo ${prazo ? dataBR(prazo) : 'sem data'}: mudar a data">${prazo ? txt : 'pôr data'}</button>`;
  }
  // o chip da fase abre o menu das fases e grava direto (I07.4); o botão "conta" saiu
  function faseUI(c, x) {
    const a = acoesOk ? ultimaAcao(x) : null, pend = a && a.acao === 'fase' && !a.erro;
    const atual = pend ? a.valor : c.fase, txt = esc(FASES[atual] || atual || '?');
    if (!acoesOk) return chip(txt);
    const est = !a || a.acao !== 'fase' ? '' : a.erro ? `<span class="acao-estado erro" role="status">não salvou: ${esc(a.erro)}</span>`
      : !a.aplicado_em ? `<span class="acao-estado" role="status">salvando (até 2 min) <button type="button" data-desfazer-acao="${a.id}">desfazer</button></span>` : '<span class="acao-estado">✓ salvo</span>';
    return `<span class="pj-fase-w"><button type="button" class="sis-chip pj-fase" data-fase-chave="${esc(x.k)}" data-fase-atual="${esc(atual || '')}" aria-haspopup="menu" aria-expanded="false" aria-label="Fase: ${txt}. Mudar a fase">${txt} ▾</button></span>${est}`;
  }
  function formHTML(x) {
    if (!x || aberto !== x.k || x.alvo === 'conta') return '';
    return `<div class="acao-form" data-chave="${esc(x.k)}">
      <textarea class="acao-nota sis-input baixo" maxlength="2000" aria-label="Nota" placeholder="O que aconteceu ou mudou (opcional). Vai literal para o registro da conta, com a data."></textarea>
      <div class="acao-botoes"><button type="button" class="sis-btn fantasma so-cel" data-acao-ja="d1" data-chave="${esc(x.k)}">+1 dia</button><button type="button" class="sis-btn fantasma so-cel" data-acao-ja="d7" data-chave="${esc(x.k)}">+7 dias</button><button type="button" class="sis-btn fantasma" data-acao="feito">Feito</button><button type="button" class="sis-btn fantasma" data-acao="descartar">Descartar</button><input type="date" class="acao-data sis-input" aria-label="Nova data" value="${esc(x.prazo && x.prazo >= hoje() ? x.prazo : hoje())}"><button type="button" class="sis-btn fantasma" data-acao="nova_data">Nova data</button><button type="button" data-acao="nota" class="sis-btn fantasma sec">Só a nota</button></div>
      <p class="acao-msg"></p></div>`;
  }
  async function carregarAcoes() {
    const { data, error } = await sb.from('painel_acoes').select('*').order('id', { ascending: false }).limit(300);
    if (error) { acoesOk = false; return; }
    acoesOk = true; acoes = data || [];
  }
  const FALA_ACAO = { feito: () => 'Marcado como feito', descartar: () => 'Descartado', nova_data: (v) => 'Nova data: ' + dataBR(v), nota: () => 'Nota salva', fase: (v) => 'Fase: ' + (FASES[v] || v), reabrir: () => 'Volta para a fila: roda na próxima rodada' };
  const resolvidosSessao = new Set();   // o que se resolveu nesta sessão: na Com você fica riscado até a próxima leitura
  function aposAcao(k, data, acao, valor, fala) {
    acoes = [data, ...acoes.filter((a) => a.aplicado_em || a.erro || chaveAcao(a) !== k)];
    aberto = null; resolvidosSessao.add(k); delete errosLinha[k];
    atualizarLinhas(k);
    if (aba === 'comvoce') sis.contador('comvoce', filaOperador({ padrao: true }).filter((i) => !i.feito && blocoDe(i) === 'agora').length, 'bad');
    sis.toast(fala || (FALA_ACAO[acao] ? FALA_ACAO[acao](valor) : 'Salvo'), { acao: 'Desfazer', aoClicar: () => desfazerAcao(data.id) });
  }
  // "Tentar de novo" (I12) pede o 021-acao-reabrir.sql no banco; enquanto ele não roda, a restrição recusa e a página
  // esconde o botão nesta sessão, com a frase de por quê
  let reabrirOk = true;
  const errosLinha = {};   // a ação em lote que não salvou fica marcada na linha (I04.2)
  const recusaReabrir = (error) => !!error && (error.code === '23514' || /painel_acoes_acao_check|check constraint/i.test(error.message || ''));
  function falaErro(error, acao) {
    if (acao === 'reabrir' && recusaReabrir(error)) { reabrirOk = false; return 'O banco ainda não aceita tentar de novo. A sessão precisa aplicar a atualização do banco; até lá, o botão fica escondido.'; }
    return 'Não salvou: ' + (error ? error.message : 'sem resposta') + '. Tente de novo.';
  }
  // um toque = uma chamada (I07): feito, +1 dia, +7 dias, nova data e fase gravam direto; o.fala troca a frase do aviso
  async function registrarDireto(k, acao, valor, nota, o = {}) {
    const x = alvos[k]; if (!x || !acoesOk) return null;
    const bs = [...document.querySelectorAll('[data-chave], [data-fase-chave]')].filter((b) => b.dataset.chave === k || b.dataset.faseChave === k);
    bs.forEach((b) => { b.disabled = true; });
    const { data, error } = await sb.rpc('registrar_acao', { p_alvo: x.alvo, p_conta: x.pasta, p_ref: x.ref || null, p_prazo: x.prazo, p_acao: acao, p_valor: valor == null ? null : valor, p_nota: nota || null });
    if (error || !data) {
      bs.forEach((b) => { b.disabled = false; });
      sis.toast(falaErro(error, acao), { ms: 7000 });
      if (acao === 'reabrir' && !reabrirOk) desenhar();
      return null;
    }
    aposAcao(k, data, acao, valor, o.fala);
    return data;
  }
  // em lote (I04.2, I12.2): uma chamada registrar_acao por item, todas juntas; a que falha fica marcada na linha, as outras
  // seguem; um aviso só, e o Desfazer desfaz todas as que salvaram (até a VPS aplicar)
  async function registrarLote(ks, acao, o = {}) {
    ks = ks.filter((k) => alvos[k]);
    if (!ks.length || !acoesOk) return { ok: [], ko: [] };
    const res = await Promise.all(ks.map(async (k) => {
      const x = alvos[k];
      const { data, error } = await sb.rpc('registrar_acao', { p_alvo: x.alvo, p_conta: x.pasta, p_ref: x.ref || null, p_prazo: x.prazo, p_acao: acao, p_valor: o.valor == null ? null : o.valor, p_nota: o.nota || null });
      return { k, data, error };
    }));
    const ok = res.filter((r) => r.data && !r.error), ko = res.filter((r) => r.error || !r.data);
    ok.forEach((r) => { acoes = [r.data, ...acoes.filter((a) => a.aplicado_em || a.erro || chaveAcao(a) !== r.k)]; resolvidosSessao.add(r.k); delete errosLinha[r.k]; });
    ko.forEach((r) => { errosLinha[r.k] = r.error ? r.error.message : 'sem resposta'; });
    (o.aposSalvar || (() => {}))(ok.map((r) => r.k));
    desenhar();
    const ids = ok.map((r) => r.data.id);
    const frase = (ok.length ? o.fala(ok.length) : 'Nenhuma salvou') + (ko.length ? ` · ${ko.length} não ${ko.length === 1 ? 'salvou' : 'salvaram'} (marcada${ko.length === 1 ? '' : 's'} na lista)` : '');
    sis.toast(frase, ids.length ? { acao: 'Desfazer', aoClicar: () => desfazerVarias(ids), ms: 10000 } : { ms: 7000 });
    return { ok, ko };
  }
  async function desfazerVarias(ids) {
    const res = await Promise.all(ids.map((id) => sb.rpc('desfazer_acao', { p_id: Number(id) })));
    const falhas = res.filter((r) => r.error).length;
    const desfeitos = new Set(ids.filter((id, i) => !res[i].error).map(String));
    acoes = acoes.filter((a) => !desfeitos.has(String(a.id)));
    desenhar();
    sis.toast(falhas ? `Desfeito, menos ${falhas}: a VPS já tinha aplicado` : 'Desfeito');
  }
  // o segundo clique (3.9): o primeiro arma o botão de perigo, o segundo grava; o.campo põe "por quê (opcional)" ao lado
  function armar(b, confirma, volta, o = {}) {
    b.dataset.armado = '1'; b.dataset.volta = volta; b.dataset.tom = b.classList.contains('secundario') ? 'secundario' : 'fantasma';
    b.classList.remove('fantasma', 'secundario'); b.classList.add('perigo'); b.textContent = confirma;
    let campo = null;
    if (o.campo && !b.nextElementSibling?.matches('input.ent-porque')) {
      campo = document.createElement('input');
      campo.type = 'text'; campo.className = 'sis-input ent-porque'; campo.maxLength = 300; campo.placeholder = 'por quê (opcional)'; campo.setAttribute('aria-label', 'Por que não vale mais (opcional; Enter confirma)');
      campo.addEventListener('keydown', (ev) => { if (ev.key === 'Enter') { ev.preventDefault(); b.click(); } else if (ev.key === 'Escape') { ev.preventDefault(); desarmar(b); b.focus(); } });
      b.after(campo);
    }
    const tempo = () => { clearTimeout(b._t); b._t = setTimeout(() => { const c = b.nextElementSibling; if (c && c.matches('input.ent-porque') && (c === document.activeElement || c.value)) return tempo(); desarmar(b); }, o.ms || 6000); };
    tempo();
  }
  function desarmar(b) {
    if (!document.contains(b) || !b.dataset.armado) return;
    clearTimeout(b._t); delete b.dataset.armado;
    b.classList.remove('perigo'); b.classList.add(b.dataset.tom || 'fantasma'); b.textContent = b.dataset.volta || b.textContent;
    const c = b.nextElementSibling; if (c && c.matches('input.ent-porque')) c.remove();
  }
  async function registrarAcao(k, acao, form) {
    const x = alvos[k]; if (!x) return;
    const nota = form.querySelector('.acao-nota').value.trim();
    let valor = null;
    if (acao === 'nova_data') valor = form.querySelector('.acao-data').value;
    const msg = form.querySelector('.acao-msg');
    if (acao === 'nota' && !nota) { msg.textContent = 'Escreva a nota primeiro.'; return; }
    if (acao === 'nova_data' && !valor) { msg.textContent = 'Escolha a data.'; return; }
    const trava = (sim) => form.querySelectorAll('button, input, select, textarea').forEach((el) => { el.disabled = sim; });
    trava(true);
    const { data, error } = await sb.rpc('registrar_acao', { p_alvo: x.alvo, p_conta: x.pasta, p_ref: x.ref || null, p_prazo: x.prazo, p_acao: acao, p_valor: valor, p_nota: nota || null });
    if (error) { trava(false); msg.textContent = 'Não salvou: ' + error.message + '. Tente de novo.'; return; }
    aposAcao(k, data, acao, valor);
  }
  // desfazer: até a VPS aplicar; falha avisa (nunca muda)
  async function desfazerAcao(id) {
    const a = acoes.find((x) => String(x.id) === String(id));
    const { error } = await sb.rpc('desfazer_acao', { p_id: Number(id) });
    if (error) { sis.toast('Não desfez: ' + error.message); return false; }
    acoes = acoes.filter((x) => String(x.id) !== String(id));
    const k = a ? chaveAcao(a) : null;
    if (k && alvos[k]) atualizarLinhas(k); else { await carregarAcoes(); desenhar(); }
    if (aba === 'comvoce') sis.contador('comvoce', filaOperador({ padrao: true }).filter((i) => !i.feito && blocoDe(i) === 'agora').length, 'bad');
    sis.toast('Desfeito');
    return true;
  }
  async function repetirAcao(id) {
    const a = acoes.find((x) => String(x.id) === String(id)); if (!a) return;
    const k = chaveAcao(a); if (!alvos[k]) return;
    await registrarDireto(k, a.acao, a.valor, a.nota);
  }
  function abrirData(btn) {
    const k = btn.dataset.dataChave, x = alvos[k]; if (!x) return;
    const inp = document.createElement('input');
    inp.type = 'date'; inp.className = 'sis-input pj-data-in'; inp.setAttribute('aria-label', 'Nova data (Enter grava, Esc cancela)');
    inp.value = x.prazo && x.prazo >= hoje() ? x.prazo : hoje();
    btn.replaceWith(inp); inp.focus();
    try { if (inp.showPicker) inp.showPicker(); } catch (e) {}
    let foi = false;
    const gravar = () => { if (foi || !inp.value) return; foi = true; registrarDireto(k, 'nova_data', inp.value); };
    inp.addEventListener('change', gravar);
    inp.addEventListener('keydown', (ev) => { if (ev.key === 'Enter') { ev.preventDefault(); gravar(); } else if (ev.key === 'Escape') { ev.preventDefault(); foi = true; atualizarLinhas(k); } });
    inp.addEventListener('blur', () => setTimeout(() => { if (!foi && document.contains(inp)) atualizarLinhas(k); }, 200));
  }
  let faseAberta = null;
  function fecharFase(focar) {
    if (!faseAberta) return;
    const { btn, m } = faseAberta; faseAberta = null; m.remove();
    btn.setAttribute('aria-expanded', 'false'); if (focar && document.contains(btn)) btn.focus();
  }
  function abrirFase(btn) {
    const ja = faseAberta && faseAberta.btn === btn; fecharFase();
    if (ja) return;
    const k = btn.dataset.faseChave, atual = btn.dataset.faseAtual;
    const m = document.createElement('div');
    m.className = 'pj-fase-menu'; m.setAttribute('role', 'menu'); m.setAttribute('aria-label', 'Fase da conta');
    m.innerHTML = Object.keys(FASES).map((f) => `<button type="button" role="menuitemradio" aria-checked="${f === atual}" data-fase-valor="${f}">${esc(FASES[f])}</button>`).join('');
    btn.parentNode.append(m); btn.setAttribute('aria-expanded', 'true');
    faseAberta = { btn, m, k, atual };
    (m.querySelector('[aria-checked="true"]') || m.querySelector('button')).focus();
  }

  // ── texto que quebra em duas linhas e abre inteiro no clique (I08): campo ausente = igual ao base ──
  const txtAbertos = new Set();
  function texto2(curto, completo, k, tag = 'div') {
    const c = String(curto || completo || ''), t = String(completo || curto || '');
    const ab = txtAbertos.has(k), mais = t !== c;
    const attrs = mais || c.length > 90 ? ` data-txt="${esc(k)}" tabindex="0" role="button" aria-expanded="${ab}"` : '';
    return `<${tag} class="pj-2l${ab ? ' aberto' : ''}"${attrs}>${mais ? `<span class="c">${esc(c)}</span><span class="t">${esc(t)}</span>` : esc(c)}</${tag}>`;
  }
  function alternarTexto(el) {
    const ab = !el.classList.contains('aberto');
    el.classList.toggle('aberto', ab); el.setAttribute('aria-expanded', String(ab));
    if (ab) txtAbertos.add(el.dataset.txt); else txtAbertos.delete(el.dataset.txt);
  }

  const contasVisiveis = () => (dados.contas || []).filter((c) => (!soAtivas || c.ativa) && (!conta || c.conta === conta));

  // ── filtros à vista (16/11/2026, I14): o texto da tela, sem acento, esconde as linhas que não casam; o chip ao lado do
  // título diz o que está filtrado e limpa tudo ─────────────────────────────────────────────
  // [o que se filtra, os grupos que somem quando ficam sem nada]
  const ALVOS_TEXTO = {
    prazos: ['.pj-dia li.sis-item, .pj-atras-g li.sis-item', '.pj-dia, .pj-atras-g, .pj-atras'],
    projetos: ['.pj-cartoes > .pj-conta, .pj-tab-host tbody tr, .pj-tab-host .sis-lista-t > li.sis-item'],
    entregaveis: ['li.ent-l, .ent-sec .pj-cartoes > *', '.ent-g'],
    despachante: ['.dp-item'],
    seguranca: ['.sg-item', '.sg-sec'],
    comercial: ['.sis-kanban .sis-kcard, .pj-cartoes > .pj-ficha, .sis-alertas > li'],
    leads: ['.lead-card, .lead-kanban .sis-kcard'],
  };
  function filtroPartes() {
    const p = [];
    if (COM_FILTRO.includes(aba) && conta) p.push(conta);
    if (COM_DONO.includes(aba) && dono) p.push(dono === 'nos' ? 'comigo' : 'com o cliente');
    if (aba === 'prazos' && tiposPrazo.size) p.push([...tiposPrazo].map(tipoRot).join(', '));
    const q = (textos[aba] || '').trim();
    if (COM_TEXTO.includes(aba) && q) p.push(`“${q}”`);
    return p;
  }
  function pintarFiltro() {
    const b = $('#f-chip'); if (!b) return;
    const p = dados ? filtroPartes() : [];
    b.hidden = !p.length;
    if (!p.length) return;
    b.innerHTML = `filtrado: ${esc(p.join(' · '))} <span aria-hidden="true">✕</span>`;
    b.setAttribute('aria-label', `Filtrado por ${p.join(', ')}. Limpar o filtro`); b.title = 'Limpar o filtro';
  }
  function limparFiltros() {
    if (COM_FILTRO.includes(aba)) conta = '';
    if (COM_DONO.includes(aba)) dono = '';
    if (aba === 'prazos') tiposPrazo.clear();
    textos[aba] = '';
    desenhar();
  }
  function aplicarTexto() {
    const el = $('#conteudo'); if (!el) return;
    el.querySelectorAll('.pj-fora-texto').forEach((x) => x.classList.remove('pj-fora-texto'));
    el.querySelector('#f-texto-n')?.remove();
    pintarFiltro();
    const bruto = (textos[aba] || '').trim(), q = sis.semAcento(bruto), cfg = ALVOS_TEXTO[aba];
    if (!q || !cfg || !COM_TEXTO.includes(aba)) return;
    const itens = [...el.querySelectorAll(cfg[0])];
    let n = 0;
    itens.forEach((it) => { if (sis.semAcento(it.textContent).includes(q)) n++; else it.classList.add('pj-fora-texto'); });
    if (cfg[1]) el.querySelectorAll(cfg[1]).forEach((g) => {
      const vivos = [...g.querySelectorAll(cfg[0])].filter((x) => !x.classList.contains('pj-fora-texto'));
      if (!vivos.length) g.classList.add('pj-fora-texto');
      else if (g.tagName === 'DETAILS' && !g.open) g.open = true;   // o que casa dentro de um bloco recolhido aparece
    });
    const p = document.createElement('p');
    p.id = 'f-texto-n'; p.className = 'pj-ftexto-n'; p.setAttribute('role', 'status');
    p.innerHTML = `${n ? `${n} de ${itens.length} com` : 'Nada nesta tela com'} “${esc(bruto)}”. <button type="button" class="pj-link" data-limpar-texto>limpar</button>`;
    el.prepend(p);
  }

  // tudo o que tem prazo, numa lista só; o: { semDono } ignora o filtro Tudo · Comigo · Com o cliente (a Operação conta tudo)
  function prazos(contas, o = {}) {
    const out = [], cf = o.semConta ? '' : conta;
    contas.forEach((c) => {
      const pc = pastaDe(c);
      (c.marcos || []).forEach((m) => out.push({ tipo: 'marco', conta: c.conta, o_que: m.o_que, curto: m.o_que_curto || m.o_que, prazo: m.prazo, dias: m.prazo ? diasAte(m.prazo) : null, dono: m.dono, de_quem: deQuem(m.de_quem, m.dono), duro: m.duro, alvo: 'marco', dono_pasta: pc, ref: m.o_que }));
      (c.tasks || []).forEach((t) => out.push({ tipo: 'task', conta: c.conta, o_que: t.titulo, prazo: t.prazo, dias: t.prazo ? diasAte(t.prazo) : null, dono: 'sessão', de_quem: 'nos', duro: t.duro, pasta: t.pasta, alvo: 'task', dono_pasta: pc, ref: t.id }));
      (c.decisoes || []).forEach((d) => out.push({ tipo: 'decisao', conta: c.conta, o_que: d.titulo || 'decisão', prazo: d.prazo, dias: d.prazo ? diasAte(d.prazo) : null, dono: 'operador', de_quem: 'nos', id: d.id }));
      (c.a_receber || []).forEach((r) => out.push({ tipo: 'receber', conta: c.conta, o_que: `${brl(r.valor)} · ${r.descricao || ''}`, prazo: r.vencimento, dias: r.vencimento ? diasAte(r.vencimento) : null, dono: 'cliente', de_quem: 'fora', certeza: r.certeza }));
      if (c.marco_prazo && !(c.marcos || []).some((m) => m.prazo === c.marco_prazo)) out.push({ tipo: 'marco', conta: c.conta, o_que: c.proximo_marco_completo || c.proximo_marco, curto: c.proximo_marco, prazo: c.marco_prazo, dias: diasAte(c.marco_prazo), dono: c.marco_dono, de_quem: deQuem(c.proximo_marco_de_quem, c.marco_dono), alvo: 'proximo', dono_pasta: pc, ref: c.proximo_marco });
    });
    if (!cf) (dados.tasks_casa || []).forEach((t) => out.push({ tipo: 'task', conta: 'casa', o_que: t.titulo, prazo: t.prazo, dias: t.prazo ? diasAte(t.prazo) : null, dono: 'sessão', de_quem: 'nos', duro: t.duro, pasta: t.pasta, alvo: 'task', dono_pasta: 'casa', ref: t.id }));
    if (!cf) (dados.decisoes || []).filter((d) => d.conta === 'casa').forEach((d) => out.push({ tipo: 'decisao', conta: 'casa', o_que: d.titulo || 'decisão', prazo: d.prazo, dias: d.prazo ? diasAte(d.prazo) : null, dono: 'operador', de_quem: 'nos', id: d.id }));
    return o.semDono || !dono ? out : out.filter((p) => p.de_quem === dono);
  }

  const tipoRot = (t) => (t === 'receber' ? 'a receber' : t === 'decisao' ? 'decisão' : t === 'task' ? 'tarefa' : t);
  // linha de prazo (3.10): a inicial da conta no círculo, o tipo em chip neutro, a ação do I07 embaixo do texto, a data que se clica
  function linhaPrazoHTML(p, venc) {
    const x = p.alvo ? alvoDe(p.alvo, p.dono_pasta, p.ref, p.prazo, p.o_que) : null;
    const desenho = (id) => `<li class="sis-item cv-linha${venc ? ' venc' : ''}${x && riscado(x) ? ' riscada' : ''}"${id ? ` data-linha="${id}" data-chave-acao="${esc(x.k)}"` : ''}>${circulo(p.conta)}
      <div class="sis-item-t"><div class="cv-t">${texto2(p.curto || p.o_que, p.o_que, 'pz|' + (x ? x.k : p.conta + '|' + p.o_que))}</div><small>${esc(p.conta === 'casa' ? 'Casa' : p.conta)}${p.dono && !/^sess[aã]o$/i.test(p.dono) ? ' · ' + esc(p.dono) : ''}</small>
        <div class="pj-tags">${chip(tipoRot(p.tipo))}${p.duro ? chip('não pode atrasar') : ''}${x ? acaoUI(x) : ''}${p.tipo === 'decisao' && p.id ? `<button type="button" class="sis-btn secundario acao-b" data-abrir-dec="${esc(p.id)}">Decidir</button>` : ''}${p.tipo === 'receber' ? '<a class="sis-btn fantasma acao-b" href="/index.html#receber">Abrir no Caixa</a>' : ''}</div></div>
      <div class="sis-item-v">${x ? dataUI(x, p.prazo) : `<b class="q">${p.prazo ? dataBR(p.prazo) : '—'}</b>`}</div>${x && aberto === x.k ? `<div class="cv-extra">${formHTML(x)}</div>` : ''}</li>`;
    return x ? comLinha(x.k, desenho) : desenho(null);
  }
  const bloco = (tit, n, corpo, tom) => `<section class="sis-card">${cabCard(tit, chip(`<span class="n">${n}</span>`, n && tom ? tom : ''))}${corpo}</section>`;
  // o bloco recolhido do fim da tela (I09): o que a sessão resolve na ficha, longe do que pede ato
  function arrumacaoHTML(itens, k) {
    if (!itens.length) return '';
    return `<section class="sis-card pj-sec"><details data-k="${esc(k)}"><summary><h2>Arrumação das fichas</h2>${chip(`<span class="n">${itens.length}</span>`)}<span class="sis-card-sub solta">a sessão resolve</span></summary>
      <ul class="sis-alertas">${itens.map((i) => `<li class="sis-alerta"><div class="pj-al"><strong>${esc(i.conta)}</strong> · ${esc(i.texto)}${i.ato ? `<small class="ato">${esc(i.ato)}</small>` : ''}</div></li>`).join('')}</ul></details></section>`;
  }
  const ehAto = (a) => (a.classe || 'ato') === 'ato';

  // ── COM VOCÊ (16/11/2026 · PLANO-ITERACAO-SISTEMA I02, I07, I10) ─────────────
  // a fila única do que depende do operador, por peso: decisão 100 (+50 vencida) · mensagem esperando o ok 90 · quem espera
  // resposta 85 + dias · entregáveis prontos, uma linha por conta, 70 + atraso · prazo dele 60 + atraso · tarefa esperando a
  // decisão dele 50 · alerta comercial que pede ato 40. Substitui a Hoje: o que não é ato dele foi para a Operação.
  const OCULTO_K = 'comvoce.oculto', OCULTO_MS = 48 * 36e5;
  let ocultos = {};
  try { ocultos = JSON.parse(localStorage.getItem(OCULTO_K) || '{}') || {}; } catch (e) { ocultos = {}; }
  const gravarOcultos = () => { try { localStorage.setItem(OCULTO_K, JSON.stringify(ocultos)); } catch (e) {} };
  const oculto = (k) => !!(ocultos[k] && Date.now() - ocultos[k] < OCULTO_MS);
  const REGRAS_FILA_COM = ['proposta_vencida', 'proposta_vence', 'passo_atrasado', 'sem_conversa', 'aceite_sem_conta', 'sdr_respondeu', 'sdr_falta_fato', 'sdr_sem_ok', 'sdr_terminou', 'sdr_parado'];   // PP:620 passou a filtrar por regra (I09) · sdr_* (S25): o follow-up
  // S25 · S26 (16/11/2026): a mensagem do follow-up (origem sdr:<pasta>:<toque>) se diz "mensagem N de T"; o resto mora em projetos-telas.js
  const ehSdr = (m) => /^sdr(-resposta)?:/.test((m && m.origem) || '');   // lote 5: a resposta do S33/S34 também (o número é o da cadência)
  const sdrN = (m) => { if (/^sdr-r/.test(m.origem)) return 'resposta'; const p = 'sdr:' + String(m.origem).split(':')[1] + ':', i = ((dados.comercial || {}).itens || []).find((x) => x.cadencia && String(x.cadencia.origem_fila || '').startsWith(p)), c = i && i.cadencia; return c ? `mensagem ${Math.min(c.toque + 1, c.total)} de ${c.total}` : ''; };
  const numTxt = (v) => NUMERO[v === 'automacao' ? 'continuum' : v] || v || '';
  const cap = (s) => String(s || '').charAt(0).toUpperCase() + String(s || '').slice(1);
  const ORDEM_TIPO = ['decisao', 'mensagem', 'resposta', 'entregaveis', 'prazo', 'tarefa', 'comercial'];
  const ROT_TIPO = { decisao: 'decisão', mensagem: 'mensagem', resposta: 'espera resposta', entregaveis: 'entregáveis', prazo: 'prazo seu', tarefa: 'tarefa parada', comercial: 'comercial' };
  const ehOperador = (d) => /operador/i.test(d || '');
  const diasDesde = (s) => { if (!s) return null; const n = -diasAte(String(s).slice(0, 10)); return n > 0 ? n : 0; };
  const chaveSR = (s) => 'sr|' + (s.pasta || s.conta || s.quem || '') + '|' + (s.desde || s.ultima || '');
  const waDe = (chat) => (/@s\.whatsapp\.net$/.test(chat || '') ? 'https://wa.me/' + String(chat).split('@')[0].replace(/\D/g, '') : '');
  const decAbertaFila = {};
  // o: { padrao } conta com o filtro padrão (contas ativas, todas), para o contador da barra lateral não mudar com o filtro
  function filaOperador(o = {}) {
    const out = [], cf = o.padrao ? '' : conta;
    const daConta = (nome) => !cf || nome === cf;
    const contas = o.padrao ? (dados.contas || []).filter((c) => c.ativa) : contasVisiveis();
    const ficar = (k, feito) => !feito || resolvidosSessao.has(k);
    // 1 · decisões abertas
    (dados.decisoes || []).filter((d) => daConta(d.conta)).forEach((d) => {
      const k = 'dec|' + d.id, feito = !!escolhas[d.id]; if (!ficar(k, feito)) return;
      const dd = d.prazo ? diasAte(d.prazo) : null;
      out.push({ tipo: 'decisao', chave: k, conta: d.conta === 'casa' ? 'Casa' : d.conta, titulo: d.titulo, peso: 100 + (dd != null && dd < 0 ? 50 : 0), espera: diasDesde(d.aberta), prazo: d.prazo, dias: dd, atraso: dd != null && dd < 0 ? -dd : 0, feito, d });
    });
    // 2 · mensagens esperando o ok
    if (msgOk) mensagens.filter((m) => m.estado === 'aguardando' && daConta(m.conta ? String(m.conta).split('/').pop() : '')).forEach((m) => {
      const k = 'msg|' + m.id, e = msgEscolhas[m.id], feito = !!(e && !e.erro); if (!ficar(k, feito)) return;
      const quem = m.nome || String(m.para || '').replace(/@.*$/, '') || 'contato sem nome';
      out.push({ tipo: 'mensagem', chave: k, conta: m.conta && !ehSdr(m) ? String(m.conta).split('/').pop() : (m.nome || 'sem conta'), titulo: ehSdr(m) ? `Follow-up para ${quem} · ${sdrN(m) || 'mensagem'} esperando o seu ok` : `Mensagem para ${quem} esperando o seu ok`, peso: 90, espera: diasDesde(m.criado), feito, m });
    });
    // 3 · quem espera resposta (I10): o payload inteiro, sem o filtro de contas ativas
    (dados.sem_resposta || []).filter((s) => !cf || s.conta === cf).forEach((s) => {
      const k = chaveSR(s), feito = oculto(k); if (!ficar(k, feito)) return;
      out.push({ tipo: 'resposta', chave: k, conta: s.conta || s.quem, titulo: `${s.quem} espera sua resposta há ${s.dias} dia${s.dias === 1 ? '' : 's'}`, peso: 85 + (s.dias || 0), espera: s.dias, atraso: s.dias, feito, s });
    });
    // 4 · entregáveis prontos, uma linha por conta
    const porConta = {};
    (dados.entregaveis || []).filter((e) => e.grupo === 'prontos' && daConta(e.conta)).forEach((e) => { (porConta[e.conta] = porConta[e.conta] || []).push(e); });
    Object.entries(porConta).forEach(([nome, es]) => {
      const idade = Math.max(0, ...es.map((e) => diasDesde(e.pronto_em) || 0));
      const atras = es.filter((e) => e.folga_dias != null && e.folga_dias < 0), atraso = Math.max(0, ...atras.map((e) => -e.folga_dias));
      out.push({ tipo: 'entregaveis', chave: 'ent|' + nome, conta: nome, titulo: `${es.length} ${es.length === 1 ? 'pronto' : 'prontos'} para enviar${idade ? `, o mais velho há ${idade} dia${idade === 1 ? '' : 's'}` : ''}`,
        sub: atras.length ? `${atras.length} ${atras.length === 1 ? 'passou' : 'passaram'} da data prometida` : 'dentro da data prometida', peso: 70 + Math.min(30, atraso), espera: idade, atraso, feito: false, n: es.length });
    });
    // 5 · prazos dele (dono operador) vencidos ou vencendo em até 2 dias
    contas.forEach((c) => {
      const pc = pastaDe(c), its = [];
      (c.marcos || []).filter((m) => !m.feito && ehOperador(m.dono)).forEach((m) => its.push({ alvo: 'marco', ref: m.o_que, prazo: m.prazo, curto: m.o_que_curto || m.o_que, completo: m.o_que, duro: m.duro }));
      if (c.proximo_marco && c.marco_prazo && ehOperador(c.marco_dono) && !(c.marcos || []).some((m) => m.prazo === c.marco_prazo)) its.push({ alvo: 'proximo', ref: c.proximo_marco, prazo: c.marco_prazo, curto: c.proximo_marco, completo: c.proximo_marco_completo || c.proximo_marco });
      its.filter((p) => p.prazo && diasAte(p.prazo) <= 2).forEach((p) => {
        const x = alvoDe(p.alvo, pc, p.ref, p.prazo, p.curto), feito = tratado(x); if (!ficar(x.k, feito)) return;
        const dd = diasAte(p.prazo), atraso = dd < 0 ? -dd : 0;
        out.push({ tipo: 'prazo', chave: x.k, conta: c.conta, titulo: p.curto, completo: p.completo, peso: 60 + Math.min(30, atraso), espera: atraso || null, prazo: p.prazo, dias: dd, atraso, duro: p.duro, feito, x });
      });
    });
    // 6 · tarefa da operação esperando a decisão dele, sem cartão em Decisões
    const d = dados.despachante || {}, comCartao = new Set((dados.decisoes || []).map((x) => x.id));
    (d.tasks || []).filter((t) => !t.da_nuvem && daConta(t.conta) && (t.pasta === 'decisao' || (t.pasta === 'fila' && (t.motivos || []).some((m) => /sua decisão/.test(m))))
      && !(t.decisao_id && comCartao.has(t.decisao_id))).forEach((t) => {
      out.push({ tipo: 'tarefa', chave: 'desp|' + t.id, conta: t.conta === 'casa' ? 'Casa' : t.conta, titulo: t.titulo, sub: `esperando a sua decisão${t.ultimo_log_em ? ' desde ' + dataBR(String(t.ultimo_log_em).slice(0, 10)) : ''}`, peso: 50, espera: null, feito: false, t });
    });
    // 7 · comercial: o alerta que pede ato e tem relógio (próximo passo, conversa, validade, aceite); uma linha por ficha
    ((dados.comercial || {}).itens || []).filter((i) => daConta(i.nome)).forEach((i) => {
      const als = (i.alertas || []).filter((a) => ehAto(a) && REGRAS_FILA_COM.includes(a.regra));
      if (!als.length) return;
      // S25: o alerta de peso maior escolhe a linha e dá o peso dela (o follow-up: respondeu 95, falta um fato 60 …)
      const a = als.slice().sort((x, y) => (y.peso || 0) - (x.peso || 0) || (y.nivel === 'vermelho') - (x.nivel === 'vermelho'))[0];
      out.push({ tipo: 'comercial', chave: 'com|' + i.nome, conta: i.nome, titulo: cap(a.texto) + (als.length > 1 ? ` · e mais ${als.length - 1}` : ''), sub: a.ato || '', peso: a.peso || 40 + (a.nivel === 'vermelho' ? 5 : 0), espera: null, feito: false, i, sdr: /^sdr_/.test(a.regra) ? a : null });
    });
    return out.sort((a, b) => b.peso - a.peso || ORDEM_TIPO.indexOf(a.tipo) - ORDEM_TIPO.indexOf(b.tipo) || (b.espera || 0) - (a.espera || 0) || String(a.titulo).localeCompare(String(b.titulo)));
  }
  // Agora: peso de 85 para cima ou atraso de mais de 3 dias · Esta semana: peso de 60 para cima ou prazo em 7 dias · o resto pode esperar
  const blocoDe = (it) => (it.peso >= 85 || (it.atraso || 0) > 3 ? 'agora' : it.peso >= 60 || (it.dias != null && it.dias <= 7) ? 'semana' : 'esperar');
  const BLOCOS = [['agora', 'Agora'], ['semana', 'Esta semana'], ['esperar', 'Pode esperar']];

  // a linha da fila: o que é, de quem, as ações de um toque; o que abre (decisão, texto da mensagem, formulário) abre no lugar
  function linhaFilaHTML(it) {
    const desenho = (id) => {
      // o estado se lê de novo a cada desenho da linha (a ação muda escolhas, mensagens, ações e o que foi marcado como respondido)
      const x = it.x, risc = it.tipo === 'prazo' ? tratado(x) : it.tipo === 'decisao' ? !!escolhas[it.d.id]
        : it.tipo === 'mensagem' ? !!(msgEscolhas[it.m.id] && !msgEscolhas[it.m.id].erro) : it.tipo === 'resposta' ? oculto(it.chave) : false;
      const venc = it.dias != null && it.dias < 0 ? ' venc' : it.dias != null && it.dias <= 2 ? ' perto' : '';
      let acoesH = '', extra = '', dir = '';
      if (it.tipo === 'decisao') {
        const e = escolhas[it.d.id];
        if (e) acoesH = `<span class="acao-estado" role="status">✓ respondida: ${esc(e.escolha === 'LIVRE' ? 'resposta livre' : e.escolha + ' · ' + rotuloOp((it.d.opcoes || []).find((o) => o.letra === e.escolha)))}${e.propagado_em ? ' · salvo' : ` · salvando (até 2 min) <button type="button" data-desfazer="${esc(it.d.id)}">desfazer</button>`}</span>`;
        else {
          const r = rotuloRec(it.d);
          acoesH = `<button type="button" class="sis-btn ${decAbertaFila[it.d.id] ? 'fantasma' : 'secundario'}" data-cv-dec="${esc(it.d.id)}" aria-expanded="${!!decAbertaFila[it.d.id]}">${decAbertaFila[it.d.id] ? 'Fechar' : 'Decidir'}</button>${r ? `<span class="pj-meta">recomendo ${esc(it.d.recomendado)}: ${esc(r)}</span>` : ''}`;
          if (decAbertaFila[it.d.id]) extra = decCartaoHTML(it.d);
        }
        dir = `<b class="q">${it.prazo ? dataBR(it.prazo) : '—'}</b><small>${esc(prazoFalado(it.prazo).txt.split(' · ')[0])}</small>`;
      } else if (it.tipo === 'mensagem') {
        const m = it.m, e = msgEscolhas[m.id];
        acoesH = e && !e.erro ? `<span class="acao-estado" role="status">✓ ${e.acao === 'descartar' ? 'descartada' : 'aprovada para envio'} · salvando (até 2 min) <button type="button" data-msg-desfazer="${esc(m.id)}">desfazer</button></span>`
          : `${e && e.erro ? `<span class="acao-estado erro">não foi: ${esc(e.erro)}</span>` : ''}<button type="button" class="sis-btn secundario" data-msg-enviar="${esc(m.id)}">Enviar</button><button type="button" class="sis-btn secundario" data-msg-descartar="${esc(m.id)}">Descartar</button>`;
        extra = `<details class="cv-mais" data-k="comvoce|msg|${esc(m.id)}"><summary>ver o texto · sai pelo número: ${esc(numTxt(m.instancia))}</summary><div class="pj-texto">${esc(m.texto)}</div></details>`;
        dir = `<b class="q">${esc(horaBR(m.criado))}</b><small>na fila</small>`;
      } else if (it.tipo === 'resposta') {
        const s = it.s, wa = waDe(s.chat);
        acoesH = risc ? `<span class="acao-estado" role="status">✓ marcado como respondido <button type="button" data-cv-desocultar="${esc(it.chave)}">desfazer</button></span>`
          : `${wa ? `<a class="sis-btn secundario" href="${esc(wa)}" target="_blank" rel="noopener">Abrir conversa</a>` : `<button type="button" class="sis-btn secundario" data-cv-copiar-nome="${esc(s.quem)}" title="o número não está no registro: copia o nome para buscar no WhatsApp">Copiar o nome</button>`}<button type="button" class="sis-btn fantasma" data-cv-respondi="${esc(it.chave)}">Já respondi</button>`;
        dir = `<b class="q">${s.dias} dias</b><small>desde ${esc(dataBR(String(s.desde || s.ultima || '').slice(0, 10)))}</small>`;
      } else if (it.tipo === 'entregaveis') {
        acoesH = `<a class="sis-btn secundario" href="#entregaveis" data-cv-ent="${esc(it.conta)}">Abrir a triagem</a>`;
        dir = `<b class="q">${it.n}</b><small>${it.atraso ? `${it.atraso} dias de atraso` : 'prontos'}</small>`;
      } else if (it.tipo === 'prazo') {
        acoesH = acaoUI(x);
        if (aberto === x.k) extra = formHTML(x);
        dir = `${dataUI(x, it.prazo, it.dias < 0 ? 'venc' : '')}<small>${relativo(it.dias)}</small>`;
      } else if (it.tipo === 'tarefa') {
        acoesH = '<a class="sis-btn secundario" href="#despachante">Ver</a>';
        dir = `<b class="q">${it.t.prazo ? dataBR(it.t.prazo) : '—'}</b><small>${it.t.prazo ? relativo(diasAte(it.t.prazo)) : 'sem prazo'}</small>`;
      } else if (it.tipo === 'comercial') {
        acoesH = `<a class="sis-btn secundario" href="#comercial" data-abrir-ficha="${esc(it.i.nome)}">Abrir a ficha</a>${it.sdr && typeof cvSdr === 'function' ? cvSdr(it) : ''}`;
        dir = `<b class="q">${esc(it.i.etapa_nome || '')}</b><small>${it.i.proximo_prazo ? dataBR(it.i.proximo_prazo) : ''}</small>`;
      }
      const titulo = it.tipo === 'prazo' ? texto2(it.titulo, it.completo, 'cv|' + it.chave) : texto2(it.titulo, null, 'cv|' + it.chave);
      const sub = [esc(it.conta), it.sub ? esc(it.sub) : ''].filter(Boolean).join(' · ');
      return `<li class="sis-item cv-linha${venc}${risc ? ' riscada' : ''}" data-linha="${id}" data-chave-acao="${esc(it.chave)}"${it.m ? ` data-msg="${esc(it.m.id)}"` : ''}>${circulo(it.conta)}
        <div class="sis-item-t"><div class="cv-t">${titulo}</div><small>${sub}</small>
          ${it.tipo === 'resposta' && it.s.trecho ? `<p class="cv-trecho pj-2l">“${esc(it.s.trecho)}”</p>` : ''}
          <div class="cv-acoes">${chip(ROT_TIPO[it.tipo])}${it.duro ? chip('não pode atrasar') : ''}${acoesH}</div></div>
        <div class="sis-item-v">${dir}</div>${extra ? `<div class="cv-extra">${extra}</div>` : ''}</li>`;
    };
    return comLinha(it.chave, desenho);
  }

  // faixa do topo: os próximos três eventos de hoje, com o link da call e a folha em PDF (lê a Agenda; guardado 5 min)
  const agHoje = { em: 0, eventos: null, conectado: false, carregando: false };
  const horaBSB = () => { const d = new Date(Date.now() - 3 * 36e5); return `${String(d.getUTCHours()).padStart(2, '0')}:${String(d.getUTCMinutes()).padStart(2, '0')}`; };
  async function carregarAgHoje() {
    if (agHoje.carregando) return;
    agHoje.carregando = true;
    try {
      if (!ag.estado) ag.estado = await chamarAgenda({ acao: 'estado' });
      if (ag.estado && ag.estado.autorizado) {
        const h = hojeBSB(), r = await chamarAgenda({ acao: 'listar', de: h, ate: somaDia(h, 1) });
        agHoje.eventos = r.eventos || []; agHoje.conectado = true;
      } else { agHoje.conectado = false; agHoje.eventos = null; }
    } catch (e) { agHoje.conectado = false; agHoje.eventos = null; }
    agHoje.em = Date.now(); agHoje.carregando = false;
    const s = document.getElementById('cv-agenda');
    if (s && aba === 'comvoce') { document.getElementById('cv-call')?.remove(); s.outerHTML = agHojeHTML(); }
    if ((agHoje.eventos || []).some((e) => e.link_call)) parte('agenda').then(() => { const c = document.getElementById('cv-call'); if (c && aba === 'comvoce') c.outerHTML = cvCallHTML(); }, () => {});   // I46
  }
  function agHojeHTML() {
    if (!agHoje.conectado || !agHoje.eventos) return '<div id="cv-agenda" hidden></div>';
    const call = parteOk.agenda ? cvCallHTML() : '<div id="cv-call" hidden></div>';   // I46 (projetos-agenda.js)
    const h = hojeBSB(), agora = horaBSB();
    const evs = agHoje.eventos.filter((e) => e.dia <= h && agUltimo(e) >= h && (e.dia_todo || e.dia < h || agUltimo(e) > h || String(e.fim || '') > agora))
      .sort((a, b) => (a.dia_todo || a.dia < h ? 1 : 0) - (b.dia_todo || b.dia < h ? 1 : 0) || String(a.inicio).localeCompare(String(b.inicio))).slice(0, 3);
    const cartao = (e) => agCartao(e, h).replace('data-ag-ev=', 'data-ag-hoje=').replace(' role="button" tabindex="0"', '')
      .replace(/aria-label="[^"]*"/, `aria-label="${esc(`${e.titulo}, ${agHora(e)}. Abre a agenda.`)}"`);
    return call + `<section class="sis-card cv-agenda" id="cv-agenda" aria-label="Hoje na agenda">${cabCard('Hoje na agenda', '<a class="sis-pill" href="#agenda">Abrir a agenda</a>')}
      ${evs.length ? `<div class="cv-ag-lista">${evs.map(cartao).join('')}</div>` : '<p class="vazio">Nada mais na agenda hoje.</p>'}</section>`;
  }

  function comvoceHTML() {
    if (Date.now() - agHoje.em > 300000 && !agHoje.carregando) setTimeout(carregarAgHoje, 0);
    const fila = filaOperador(), vivos = fila.filter((i) => !i.feito);
    if (!parteOk.telas && fila.some((i) => i.sdr)) parte('telas').then(() => { if (aba === 'comvoce') desenhar(); }, () => {});   // S25: os botões do follow-up moram lá
    const nDec = vivos.filter((i) => i.tipo === 'decisao').length;
    const espera = Math.max(0, ...vivos.map((i) => i.espera || 0));
    if (!fila.length) {
      const prox = prazos((dados.contas || []).filter((c) => c.ativa), { semDono: true }).filter((p) => p.de_quem === 'nos' && p.dias != null && p.dias >= 0 && ehOperador(p.dono)).sort((a, b) => a.dias - b.dias)[0];
      return agHojeHTML() + `<section class="sis-card"><p class="cv-vazio">Nada depende de você agora.${prox ? ` O próximo prazo seu é ${esc(diaSemana[new Date(prox.prazo + 'T00:00:00').getDay()])} ${esc(dataBR(prox.prazo))}: ${esc(prox.curto || prox.o_que)}.` : ''}</p>${acoesOk ? (novoPrazo === 'cv' ? novoPrazoHTML('cv') : novoMarcoOk ? '<button type="button" class="pj-link pj-np-b" data-novo-prazo="cv">+ prazo</button>' : '') : ''}</section>`;
    }
    const n = vivos.length;
    // unslop 0019 (04/12/2026): número colado no substantivo (U+00A0), como a plural() dos Entregáveis: nenhum número sozinho no fim da linha
    const frase = `<span class="n">${n}</span>\u00a0${n === 1 ? 'coisa depende' : 'coisas dependem'} de você<span class="r">${nDec ? ` · ${nDec}\u00a0${nDec === 1 ? 'é decisão' : 'são decisões'}` : ''}${espera ? ` · a mais antiga espera há ${espera}\u00a0dia${espera === 1 ? '' : 's'}` : ''}</span>`;
    // I19 (falha por parte): o que não foi lido agora fica dito, para a fila não parecer menor do que é
    const naoLidas = [!msgOk && !msgFalta ? 'as mensagens' : '', !escolhasOk && !escolhasFalta ? 'as respostas já dadas às decisões' : ''].filter(Boolean);
    const topo = `<section class="cv-topo" aria-label="Com você"><h2>${n ? frase : 'Tudo resolvido por aqui'}</h2>${acoesOk && novoMarcoOk ? `<button type="button" class="sis-btn fantasma" data-novo-prazo="cv" aria-expanded="${novoPrazo === 'cv'}">+ prazo</button>` : ''}${n ? '<button type="button" class="sis-btn secundario" data-cv-seq>Resolver em sequência</button>' : ''}</section>${novoPrazo === 'cv' ? `<section class="sis-card">${novoPrazoHTML('cv')}</section>` : ''}`
      + (naoLidas.length ? `<p class="pj-erro cv-parcial" role="status">${falhaLeitura(naoLidas.join(' nem '))} <span>A fila pode ter mais do que aparece.</span></p>` : '');
    // no máximo 12 linhas abertas, na ordem do peso; o resto de cada bloco em "ver as outras K"
    const abertas = new Set(fila.slice(0, 12).map((i) => i.chave));
    const blocos = BLOCOS.map(([b, rot]) => {
      const its = fila.filter((i) => blocoDe(i) === b);
      if (!its.length) return '';
      const vis = its.filter((i) => abertas.has(i.chave)), resto = its.filter((i) => !abertas.has(i.chave));
      const nv = its.filter((i) => !i.feito).length;
      return `<div class="cv-faixa">${rot} · ${nv}</div>${vis.length ? `<ul class="sis-lista">${vis.map(linhaFilaHTML).join('')}</ul>` : ''}
        ${resto.length ? `<details class="cv-mais" data-k="comvoce|mais|${b}"><summary>ver ${vis.length ? 'as outras' : 'as'} ${resto.length}</summary><ul class="sis-lista">${resto.map(linhaFilaHTML).join('')}</ul></details>` : ''}`;
    }).join('');
    return agHojeHTML() + topo + `<section class="sis-card cv-fila">${blocos}</section>`;
  }
  function marcarRespondido(k) {
    ocultos[k] = Date.now(); gravarOcultos(); resolvidosSessao.add(k);
    atualizarLinhas(k);
    sis.toast('Marcado como respondido. Some daqui por 48 h; se a conversa seguir esperando, volta.', { acao: 'Desfazer', aoClicar: () => { delete ocultos[k]; gravarOcultos(); atualizarLinhas(k); } });
  }

  // o "+ prazo" (I30) mora em projetos-telas.js desde 16/11/2026 (lote 5 do SDR, para o núcleo caber em 150 KB); o estado fica aqui
  let novoMarcoOk = true;
  // os prazos novos que ainda não chegaram ao dado: aparecem na conta como "salvando", para ninguém criar duas vezes
  function prazosNovosPendentes(nomeConta) {
    const c = (dados.contas || []).find((x) => x.conta === nomeConta); if (!c) return [];
    const pc = pastaDe(c);
    return acoes.filter((a) => a.acao === 'novo_marco' && a.conta === pc && !a.aplicado_em).map((a) => { let o = {}; try { o = JSON.parse(a.nota || '{}'); } catch (e) {} return { a, o }; });
  }

  // ── DECISÕES (§4.11 · 12/11/2026: face e lastro) ───────
  // 60-planos/decisoes-no-painel-2026-11-11/PLANO-DECISOES-NO-PAINEL.md §3.1. A face vem inteira do payload
  // (40-operacao-rotinas/ferramentas/decisoes_cartao.py); o lastro abre em "Ver o lastro". A chamada ao banco não muda.
  const lastroAberto = {}, outraAberta = {};
  const errosDec = {}, decSalvando = {};   // I17: o erro de cada cartão e a letra que está salvando (aria-pressed)
  let ultimaDec = null, escolhasFalta = false;   // a última respondida nesta sessão (Z desfaz) · a leitura falhou por falta no banco
  const rotuloOp = (o) => (o ? (o.rotulo != null ? o.rotulo : o.texto) : '');
  const rotuloRec = (d) => rotuloOp((d.opcoes || []).find((o) => o.letra === d.recomendado));
  // "vence hoje" · "vence amanhã · sex 13/11" · "vence em 5 dias · 20/11" · "venceu há 2 dias"; âmbar até 2 dias, vermelho se venceu
  function prazoFalado(iso) {
    if (!iso) return { txt: 'sem prazo', tom: '' };
    const n = diasAte(iso), dia = `${diaSemana[new Date(iso + 'T00:00:00').getDay()]} ${dataBR(iso)}`;
    if (n < 0) return { txt: `venceu há ${-n} dia${n === -1 ? '' : 's'} · ${dataBR(iso)}`, tom: 'bad' };
    if (n === 0) return { txt: `vence hoje · ${dia}`, tom: 'warn' };
    if (n === 1) return { txt: `vence amanhã · ${dia}`, tom: 'warn' };
    return { txt: `vence em ${n} dias · ${dataBR(iso)}`, tom: n <= 2 ? 'warn' : '' };
  }
  function idadeDec(aberta) {
    if (!aberta) return '';
    const n = -diasAte(String(aberta).slice(0, 10));
    return n <= 0 ? 'aberta hoje' : `aberta há ${n} dia${n === 1 ? '' : 's'}`;
  }
  // markdown leve, só no lastro: escapa primeiro; crase vira texto na fonte de número; ⟲ **Adendo …** vira "Atualização de …"
  // 16/11/2026 (I17, achado do lote 3): o lastro chega com o id da task e das decisões; na tela fica o que ele é, não o código
  const semCodigo = (s) => String(s || '')
    .replace(/\b[Tt]ask\s+`?T-\d{4}-\d{2}-\d{2}-\d+`?/g, 'Tarefa da operação')
    .replace(/`?\bT-\d{4}-\d{2}-\d{2}-\d+\b`?/g, 'uma tarefa da operação')
    .replace(/\b(?:das|dos|da|do|nas|nos|na|no)\s+T-\d{2,4}\b/g, (m) => (m[0] === 'n' ? 'na' : 'da') + ' tarefa anterior')
    .replace(/\bT-\d{2,4}\b/g, 'tarefa anterior')
    .replace(/`?\bD-\d{4}-\d{2}-\d{2}-[A-Za-z0-9-]*[A-Za-z0-9]`?/g, 'uma decisão registrada')
    .replace(/`?\bDEC-[A-Z]+-\d+\b`?/g, 'uma decisão registrada');
  function mdLeve(texto) {
    texto = semCodigo(texto);
    const linha = (s) => esc(s).replace(/`([^`]+)`/g, '<span class="n">$1</span>').replace(/\*\*([^*]+)\*\*/g, '<b>$1</b>').replace(/\*([^*\n]+)\*/g, '<i>$1</i>');
    return String(texto || '').split(/\n{2,}/).map((p) => p.trim()).filter(Boolean).map((p) => {
      const ad = p.match(/^⟲ \*\*(?:Adendo )?([^*]*?):?\*\*\s*([\s\S]*)$/);
      if (ad) return `<h4>Atualização${/^\d/.test(ad[1]) ? ' de ' : ': '}${esc(ad[1])}</h4><p>${ad[2].split('\n').map(linha).join('<br>')}</p>`;
      return `<p>${p.split('\n').map(linha).join('<br>')}</p>`;
    }).join('');
  }
  // 015-decisoes-vistas.sql (plano §5.3): cartão visto e lastro aberto. Sem a função no banco, a primeira falha desliga e a tela segue igual.
  let verOk = true;
  const vistos = {};
  function verDecisao(id, lastro) {
    if (!verOk || typeof IntersectionObserver === 'undefined' && !lastro) return;
    const k = id + (lastro ? ':l' : ':v');
    if (vistos[k] && Date.now() - vistos[k] < 600000) return;
    vistos[k] = Date.now();
    Promise.resolve(sb.rpc('ver_decisao', { p_id: id, p_lastro: !!lastro })).then((r) => { if (r && r.error) verOk = false; }).catch(() => { verOk = false; });
  }
  const AUTONOMIA_FALADA = { A1: 'você decide, nós recomendamos', A2: 'nós decidimos, você pode vetar em 24 h', A3: 'nós decidimos e registramos' };

  function decCartaoHTML(d) {
    const e = escolhas[d.id];
    if (e) return decFeitaHTML(d, e);
    const id = esc(d.id), pz = prazoFalado(d.prazo), pode = escolhasOk;
    const novo = d.formato === 'novo', jogo = novo ? d.em_jogo : (d.em_jogo || d.contexto || '');
    const ops = (d.opcoes || []).map((o) => {
      const rec = o.letra === d.recomendado;
      const pq = rec ? `${d.porque ? `<span class="pq"><em>Recomendo porque</em>${esc(d.porque)}</span>` : ''}${d.supondo ? `<span class="pq"><em>Estou supondo</em>${esc(d.supondo)}</span>` : ''}` : '';
      const salvando = decSalvando[d.id] === o.letra;
      return `<li><button type="button" class="op${rec ? ' rec' : ''}" data-dec="${id}" data-letra="${o.letra}" aria-pressed="${salvando}" aria-describedby="dq-${id}"${pode && !decSalvando[d.id] ? '' : ' disabled'}><span class="letra">${o.letra}</span><span><span class="rot">${esc(rotuloOp(o))}</span>${o.efeito ? `<span class="ef">${esc(o.efeito)}</span>` : ''}${pq}</span>${rec ? chip('recomendada', 'rec') : ''}</button></li>`;
    }).join('');
    const nums = (d.numeros || []).length ? `<div class="sis-stats dec-nums">${d.numeros.map((n) => `<div><span>${esc(n.rotulo)}</span><b>${esc(n.valor)}</b>${n.nota ? `<em>${esc(n.nota)}</em>` : ''}</div>`).join('')}</div>` : '';
    const reg = [d.tipo ? `tipo ${String(d.tipo).replace(/_/g, ' ')}` : '', AUTONOMIA_FALADA[d.autonomia] || '', d.aberta ? `aberta em ${dataBR(d.aberta.slice(0, 10))}${d.aberta.length > 10 ? ' ' + d.aberta.slice(11) : ''}` : ''].filter(Boolean).join(' · ');
    // I17.2: o erro mora no cartão, com o título da decisão e o "tentar de novo"; o detalhe do banco fica recolhido
    const er = errosDec[d.id];
    const erro = er ? `<div class="dec-erro" role="alert">${er.html || `<span>Não gravou a resposta de “${esc(d.titulo)}”: ${esc(er.motivo)}.</span> <button type="button" class="pj-link" data-dec-repetir="${id}">Tentar de novo</button>${er.tec ? tecnico(esc(er.tec)) : ''}`}</div>` : '';
    const salvandoTxt = decSalvando[d.id] ? `<p class="dec-salvando" role="status">salvando ${esc(decSalvando[d.id] === 'LIVRE' ? 'a resposta livre' : 'a letra ' + decSalvando[d.id])}…</p>` : '';
    return `<article class="sis-card pj-dec" data-dec="${id}">
      <header class="dec-topo">${circulo(d.conta)}<span class="dec-conta">${esc(d.conta === 'casa' ? 'Casa' : d.conta)}</span>${chip(esc(pz.txt), pz.tom ? pz.tom + ' ponto' : '')}${d.atualizado ? chip('atualizado em ' + esc(d.atualizado)) : ''}<span class="dec-idade">${esc(idadeDec(d.aberta))}</span></header>
      <h3 class="dec-q" id="dq-${id}">${esc(d.titulo)}</h3>
      ${jogo ? `<p class="dec-jogo">${esc(jogo)}</p>` : ''}
      ${nums}
      <ol class="dec-ops">${ops}</ol>${salvandoTxt}${erro}
      <div class="dec-pe"><button type="button" class="sis-btn fantasma" data-dec-abre="outra" data-dec-id="${id}" aria-controls="do-${id}" aria-expanded="${!!outraAberta[d.id]}"${pode ? '' : ' disabled'}>Outra resposta</button>${d.lastro ? `<button type="button" class="sis-btn fantasma" data-dec-abre="lastro" data-dec-id="${id}" aria-controls="dl-${id}" aria-expanded="${!!lastroAberto[d.id]}">Ver de onde veio</button>` : ''}</div>
      <div class="dec-outra-caixa" id="do-${id}"${outraAberta[d.id] ? '' : ' hidden'}><div class="dec-outra"><textarea class="ajuste sis-input" data-dec="${id}" maxlength="1000" aria-label="Outra resposta para: ${esc(d.titulo)}" placeholder="Escreva com as suas palavras. Vai literal para o registro.">${esc(rascunhos[d.id] || '')}</textarea><button type="button" class="sis-btn primario" data-enviar="${id}" title="enviar (Ctrl+Enter)">Enviar</button></div>
        <p class="dec-ajuda">Escreveu e clicou numa letra: vai como ajuste da letra. Escreveu e clicou em Enviar: vai como resposta livre.</p></div>
      ${d.lastro ? `<div class="dec-lastro" id="dl-${id}"${lastroAberto[d.id] ? '' : ' hidden'}>${mdLeve(d.lastro)}<p class="dec-reg">${esc(reg)}</p></div>` : ''}
    </article>`;
  }

  // depois do clique: o cartão recolhe numa linha, e o próximo sobe (a sentada de cinco cartões em três minutos)
  function decFeitaHTML(d, e) {
    const livre = e.escolha === 'LIVRE', o = (d.opcoes || []).find((x) => x.letra === e.escolha);
    const oque = livre ? (e.ajuste || '') : rotuloOp(o) + (e.ajuste ? ` · ajuste: ${e.ajuste}` : '');
    return `<article class="dec-feita" data-dec="${esc(d.id)}" role="status" aria-live="polite"><span class="ok">✓ ${livre ? 'Resposta livre' : esc(e.escolha)}</span><span><b>${esc(oque)}</b> · ${esc(d.conta === 'casa' ? 'Casa' : d.conta)} · ${e.propagado_em ? 'no registro; sai daqui na próxima atualização' : 'indo para o registro'}</span>${e.propagado_em ? '' : `<button type="button" data-desfazer="${esc(d.id)}">Desfazer</button>`}</article>`;
  }

  function decisoesHTML() {
    const ds = (dados.decisoes || []).filter((d) => !conta || d.conta === conta);
    if (!ds.length) return `<section class="sis-card">${vazio(conta ? `Nenhuma decisão esperando você em ${conta}.` : 'Nenhuma decisão esperando você.', 'A próxima aparece aqui quando a operação precisar de uma escolha sua.')}</section>`;
    const dia = (d) => (d.prazo ? diasAte(d.prazo) : null);
    const vencidas = ds.filter((d) => dia(d) != null && dia(d) < 0).sort((a, b) => dia(a) - dia(b));
    const comPrazo = ds.filter((d) => dia(d) != null && dia(d) >= 0).sort((a, b) => dia(a) - dia(b));
    const semPrazo = ds.filter((d) => dia(d) == null).sort((a, b) => String(a.aberta || '9').localeCompare(String(b.aberta || '9')));
    const esperam = ds.filter((d) => !escolhas[d.id]);
    const pend = (l) => l.filter((d) => !escolhas[d.id]);
    const partes = [];
    if (pend(vencidas).length) partes.push(`${pend(vencidas).length} vencida${pend(vencidas).length > 1 ? 's' : ''}`);
    const cp = pend(comPrazo);
    if (cp.length === 1) partes.push(`1 ${prazoFalado(cp[0].prazo).txt}`);
    else if (cp.length > 1) partes.push(`${cp.length} com prazo, a primeira ${prazoFalado(cp[0].prazo).txt}`);
    if (pend(semPrazo).length) partes.push(`${pend(semPrazo).length} sem prazo`);
    const n = esperam.length;
    const abre = `<div class="dec-abre"><h2><span class="n">${n}</span> ${n === 1 ? 'decisão espera' : 'decisões esperam'} por você</h2>
      ${partes.length ? `<p>${esc(partes.join(' · '))}</p>` : '<p>todas respondidas; saem daqui quando entrarem no registro</p>'}
      ${escolhasOk ? '<small>O clique vale em até 2 minutos. Até lá dá para desfazer.</small>'
        : escolhasFalta ? `<div class="dec-aviso-l">${naoLigado('A resposta pela tela', '007-decisoes.sql', { a: true, depois: 'Responda na sessão, com a letra.' })}</div>`
        : `<div class="dec-aviso-l">${falhaLeitura('as respostas já dadas')} <span>Até ler, as letras ficam travadas para não responder duas vezes.</span></div>`}
      ${n ? '<p class="dec-teclas" aria-hidden="true">No teclado: <kbd>A</kbd> <kbd>B</kbd> <kbd>C</kbd> escolhem · <kbd>O</kbd> outra resposta · <kbd>L</kbd> de onde veio · <kbd>J</kbd> <kbd>K</kbd> próximo e anterior · <kbd>Z</kbd> desfaz · <kbd>?</kbd> todos os atalhos</p>' : ''}</div>`;
    const faixa = (tit, l) => (l.length ? `<div class="dec-faixa">${tit}</div>${l.map(decCartaoHTML).join('')}` : '');
    if (typeof IntersectionObserver !== 'undefined') montar.push(() => {
      const ob = new IntersectionObserver((es) => es.forEach((x) => { if (x.isIntersecting) { verDecisao(x.target.dataset.dec, false); ob.unobserve(x.target); } }), { threshold: 0.5 });
      document.querySelectorAll('article.pj-dec[data-dec]').forEach((a) => ob.observe(a));
    });
    return `<div class="pj-decs">${abre}${faixa('Vencidas', vencidas)}${faixa('Com prazo', comPrazo)}${faixa('Sem prazo', semPrazo)}</div>`;
  }

  // "Outra resposta" e "Ver o lastro": abre e fecha no lugar, sem redesenhar (o texto digitado fica)
  function alternarDec(botao) {
    const id = botao.dataset.decId, qual = botao.dataset.decAbre, mapa = qual === 'lastro' ? lastroAberto : outraAberta;
    const alvo = document.getElementById((qual === 'lastro' ? 'dl-' : 'do-') + id);
    if (!alvo) return;
    mapa[id] = alvo.hidden;
    alvo.hidden = !alvo.hidden;
    botao.setAttribute('aria-expanded', String(!alvo.hidden));
    if (!alvo.hidden && qual === 'lastro') verDecisao(id, true);
    if (!alvo.hidden && qual === 'outra') { const t = alvo.querySelector('textarea'); if (t) t.focus(); }
  }

  async function carregarEscolhas() {
    const { data, error } = await sb.from('decisoes_escolhas').select('*');
    if (error) { escolhasOk = false; escolhasFalta = faltaNoBanco(error); return; }
    escolhasOk = true; escolhasFalta = false;
    escolhas = Object.fromEntries((data || []).map((r) => [r.id, r]));
  }

  // I17.4: depois de responder na tela Decisões, o foco vai ao primeiro botão do próximo cartão pendente (o de baixo; sendo o
  // último, o de cima); sem pendente, ao Desfazer do que acabou de recolher
  const pendentesNaTela = () => [...document.querySelectorAll('#conteudo article.pj-dec[data-dec]')].map((a) => a.dataset.dec);
  function focarDecisao(id, rolar = true) {
    const a = document.querySelector(`#conteudo article.pj-dec[data-dec="${CSS.escape(id)}"]`);
    const b = a && a.querySelector('button.op:not(:disabled)');
    if (!b) return false;
    b.focus({ preventScroll: true });
    if (rolar) a.scrollIntoView({ behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth', block: 'nearest' });
    return true;
  }
  async function escolher(id, letra) {
    if (enviando) return;
    const d = (dados.decisoes || []).find((x) => x.id === id);
    if (!d) return;
    const e = escolhas[id];
    if (e && e.escolha === letra && (rascunhos[id] == null || rascunhos[id] === (e.ajuste || ''))) return;
    const naTela = aba === 'decisoes' && !document.querySelector('dialog[open]');
    const ids = naTela ? pendentesNaTela() : [], i = ids.indexOf(id);
    const proximo = i < 0 ? null : ids[i + 1] || ids[i - 1] || null;
    enviando = true; decSalvando[id] = letra; delete errosDec[id];
    document.querySelectorAll(`[data-dec="${CSS.escape(id)}"][data-letra]`).forEach((b) => { b.disabled = true; b.setAttribute('aria-pressed', String(b.dataset.letra === letra)); });
    const car = document.querySelector(`#conteudo article.pj-dec[data-dec="${CSS.escape(id)}"] .dec-ops`);
    if (car && !car.parentNode.querySelector('.dec-salvando')) car.insertAdjacentHTML('afterend', `<p class="dec-salvando" role="status">salvando ${letra === 'LIVRE' ? 'a resposta livre' : 'a letra ' + esc(letra)}…</p>`);
    let r;
    try { r = await sb.rpc('escolher_decisao', { p_id: id, p_escolha: letra, p_ajuste: rascunhos[id] != null ? rascunhos[id] : (e && e.ajuste) || null, p_conta: d.conta, p_titulo: d.titulo }); } catch (x) { r = { error: x }; }
    const { data, error } = r;
    enviando = false; delete decSalvando[id];
    if (error || !data) {
      const falta009 = letra === 'LIVRE' && /check constraint|violates|escolha/i.test((error && error.message) || '');
      errosDec[id] = falta009
        ? { letra, html: naoLigado('A resposta livre', '009-resposta-livre.sql', { a: true, depois: 'Até lá, clique numa letra e o texto vai junto dela.' }) }
        : { letra, motivo: motivoErro(error), tec: error ? error.message + (error.code ? ` (${error.code})` : '') : 'sem resposta' };
      await carregarEscolhas(); desenhar();
      if (naTela) focarDecisao(id, false) || document.querySelector(`[data-dec-repetir="${CSS.escape(id)}"]`)?.focus();
      return;
    }
    escolhas[id] = data; delete rascunhos[id]; ultimaDec = id;
    resolvidosSessao.add('dec|' + id); delete decAbertaFila[id];
    desenhar();
    if (naTela && aba === 'decisoes' && !(proximo && focarDecisao(proximo))) document.querySelector(`#conteudo .dec-feita[data-dec="${CSS.escape(id)}"] button`)?.focus();
    sis.toast(letra === 'LIVRE' ? 'Resposta livre registrada' : `Respondida: ${letra}`, { acao: 'Desfazer', aoClicar: () => desfazer(id) });
  }

  // o botão "enviar" do campo: com letra já escolhida, reenvia a letra com o texto; sem letra, vai como resposta livre
  function enviarTexto(id) {
    const caixa = document.querySelector(`textarea.ajuste[data-dec="${id}"]`);
    const texto = caixa ? caixa.value.trim() : '';
    const e = escolhas[id];
    rascunhos[id] = texto;
    if (e && e.escolha !== 'LIVRE') return escolher(id, e.escolha);
    if (!texto) {
      errosDec[id] = { html: '<span>Escreva a resposta, ou clique numa letra.</span>' };
      const a = document.querySelector(`article.pj-dec[data-dec="${CSS.escape(id)}"]`);
      if (a) { a.querySelector('.dec-erro')?.remove(); a.querySelector('.dec-ops').insertAdjacentHTML('afterend', `<div class="dec-erro" role="alert">${errosDec[id].html}</div>`); }
      if (caixa) caixa.focus();
      return;
    }
    return escolher(id, 'LIVRE');
  }

  async function desfazer(id) {
    let r;
    try { r = await sb.rpc('desfazer_decisao', { p_id: id }); } catch (x) { r = { error: x }; }
    const { error } = r;
    if (error) sis.toast('Não desfez: ' + motivoErro(error) + '. A resposta segue registrada.', { ms: 7000 });
    await carregarEscolhas();
    desenhar();
    if (!error) { if (ultimaDec === id) ultimaDec = null; sis.toast('Desfeito'); if (aba === 'decisoes' && !document.querySelector('dialog[open]')) focarDecisao(id); }
    return !error;
  }

  // ── MENSAGENS (09/11/2026 · §4.12) ─────────────────────
  // regra do operador: no momento em que ele opta, a mensagem é enviada (com campo para ajustar antes); o resto segue o fluxo
  // mensagem literal para o Claude identificar e enviar pela Evolution, seja pelo número pessoal para prospects ou para
  // clientes pelo outro número)". Ponte na VPS: 40-operacao-rotinas/ferramentas/mensagens_do_painel.py.
  const NUMERO = { continuum: 'da Continuum', pessoal: 'o seu' };   // I15: "sai pelo número: da Continuum / o seu"
  // S26: a origem do item na língua da tela; a que não tem nome aqui não aparece (nunca crua)
  const ORIG = { atendente: 'atendente', ordem: 'sua ordem', task: 'tarefa', producao: 'entregável', teste: 'teste' };
  const origemRot = (m) => (ehSdr(m) ? 'follow-up' + (sdrN(m) ? ' · ' + sdrN(m) : '') : ORIG[String(m.origem || '').split(/[:-]/)[0]] || '');
  let msgFalta = false;
  const msgErros = {};      // I26: o erro de cada cartão (a mensagem que não gravou), no cartão e não no topo
  let reenvioOk = true;     // "Tentar de novo" de uma que falhou: o banco recusa até existir o reenvio (some nesta sessão)
  async function carregarMensagens() {
    const [f, e] = await Promise.all([
      sb.from('mensagens_fila').select('*').order('criado', { ascending: false }).limit(200),
      sb.from('mensagens_escolhas').select('*').order('id', { ascending: false }).limit(300),
    ]);
    if (f.error || e.error) { msgOk = false; msgFalta = faltaNoBanco(f.error || e.error); return; }
    msgOk = true; msgFalta = false;
    mensagens = f.data || [];
    msgEscolhas = {};
    (e.data || []).forEach((x) => { if (!msgEscolhas[x.fila_id]) msgEscolhas[x.fila_id] = x; });
  }

  const horaBR = (iso) => { if (!iso) return ''; const q = new Date(iso); return `${q.toLocaleDateString('pt-BR', { day: '2-digit', month: '2-digit' })} ${q.toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit' })}`; };
  // I26.5: sem nome e sem número (para nulo) a tela segue
  const quemMsg = (m) => esc(m.nome || String(m.para || '').replace(/@.*$/, '') || 'contato sem nome');
  const contaMsg = (m) => (m.conta ? esc(String(m.conta).split('/').pop()) : '');
  const semCampo = (m) => !String(msgRascunho[m.id] || '').trim();

  function mensagensHTML() {
    if (!msgOk) return `<section class="sis-card"><div class="vazio">${msgFalta ? naoLigado('A tela de mensagens', '011-mensagens.sql', { a: true }) : falhaLeitura('as mensagens')}</div></section>`;
    const espera = mensagens.filter((m) => m.estado === 'aguardando');
    const resto = mensagens.filter((m) => m.estado !== 'aguardando');
    const cartao = (m) => {
      const e = msgEscolhas[m.id], pendente = e && !e.processado_em;
      const num = msgNum[m.id] || (pendente && e.instancia) || m.instancia || 'continuum';
      // I26.1: a nota fixa em uma linha
      const nota = pendente
        ? `<p role="status" class="rec-nota ok">✓ ${e.acao === 'descartar' ? 'descartar' : 'enviar'} escolhido em ${horaBR(e.criado_em)}${e.campo ? ' · com o campo' : ''} · vai para a fila em até 2 minutos. <button type="button" data-msg-desfazer="${esc(m.id)}">Desfazer</button></p>`
        : msgErros[m.id] ? `<p class="rec-nota erro" role="alert">Não gravou a mensagem para ${quemMsg(m)}: ${esc(msgErros[m.id])}. Tente de novo.</p>`
        : e && e.erro ? `<p role="status" class="rec-nota erro">Não foi: ${esc(e.erro)}. Escolha de novo.</p>`
        : '<p role="status" class="rec-nota">Vazio envia como está. Texto inteiro substitui. Um pedido de mudança é aplicado antes de enviar.</p>';
      return `<article class="sis-card pj-cartao" data-msg="${esc(m.id)}">
        <header class="pj-cab"><h3>${quemMsg(m)}</h3>${contaMsg(m) ? chip(contaMsg(m)) : ''}</header>
        <div class="pj-tags">${ehSdr(m) ? `<span class="pj-num">pelo número ${esc(numTxt(m.instancia))}</span>` : `<label class="pj-num">pelo número <select class="msg-num sis-input" data-msg-num="${esc(m.id)}"${pendente ? ' disabled' : ''}>${Object.entries(NUMERO).map(([k, v]) => `<option value="${k}"${k === num ? ' selected' : ''}>${v}</option>`).join('')}</select></label>`}${chip('na fila ' + horaBR(m.criado))}${origemRot(m) ? chip(esc(origemRot(m))) : ''}</div>
        <div class="pj-texto">${esc(m.texto)}</div>
        ${pendente ? '' : `<div class="resposta"><textarea class="msg-campo sis-input baixo" data-msg-campo="${esc(m.id)}" rows="1" maxlength="4000" aria-label="Ajuste ou mensagem literal (Ctrl+Enter envia)" placeholder="ajuste ou mensagem literal (opcional) · Ctrl+Enter envia">${esc(msgRascunho[m.id] || '')}</textarea><button type="button" class="sis-btn secundario" data-msg-descartar="${esc(m.id)}">Descartar</button><button type="button" class="sis-btn primario" data-msg-enviar="${esc(m.id)}">Enviar</button></div>`}
        ${nota}
      </article>`;
    };
    const rot = { aprovado: 'na fila de envio', enviado: 'enviada', enviada: 'enviada', recusado: 'descartada', falhou: 'falhou', suspenso: 'segurada: a conversa andou', manual: 'à mão: no seu WhatsApp' };   // S26: suspenso é o follow-up que a fila segurou
    const tom = { enviado: 'ok', enviada: 'ok', falhou: 'bad', suspenso: 'warn' };
    // I26.4: o texto da linha abre inteiro no clique (texto2); a que falhou ganha "Tentar de novo" e "Copiar o texto"
    const linha = (m) => {
      const e = msgEscolhas[m.id], pend = e && !e.processado_em && !e.erro;
      const acoesF = m.estado !== 'falhou' ? '' : `<div class="cv-acoes">${pend ? `<span class="acao-estado" role="status">✓ de volta para envio · salvando (até 2 min) <button type="button" data-msg-desfazer="${esc(m.id)}">desfazer</button></span>`
        : `${reenvioOk ? `<button type="button" class="sis-btn secundario" data-msg-repetir="${esc(m.id)}">Tentar de novo</button>` : '<span class="pj-meta">Reenviar pela fila ainda não está ligado: copie e envie pelo WhatsApp.</span>'}<button type="button" class="sis-btn fantasma" data-msg-copiar="${esc(m.id)}">Copiar o texto</button>`}</div>`;
      return `<li class="sis-item cv-linha${m.estado === 'falhou' ? ' venc' : ''}" data-msg="${esc(m.id)}">${circulo(m.nome || m.para)}<div class="sis-item-t">${texto2(m.texto, null, 'msg|' + m.id)}<small>${quemMsg(m)} · ${esc(numTxt(m.instancia))}${origemRot(m) ? ' · ' + esc(origemRot(m)) : ''}${m.texto_original ? ' · editada' : ''}${m.erro ? ' · ' + esc(String(m.erro).slice(0, 120)) : ''}</small>${acoesF}</div>
      <div class="sis-item-v">${chip(rot[m.estado] || esc(m.estado), tom[m.estado] || '')}<small>${horaBR(m.enviado_em || m.criado)}</small></div></li>`;
    };
    // I26.3: "Enviar as N como estão", com o segundo clique; só as que não têm texto no campo
    const lote = espera.filter((m) => !(msgEscolhas[m.id] && !msgEscolhas[m.id].processado_em) && semCampo(m));
    const nl = lote.length;
    const loteB = nl >= 2 ? `<button type="button" class="sis-btn secundario" data-msg-lote data-volta="Enviar as ${nl} como estão">Enviar as ${nl} como estão</button>` : '';
    return `<div class="pj-h-l"><h2 class="pj-h">Esperando o seu ok ${chip(`<span class="n">${espera.length}</span>`, espera.length ? 'warn' : '')}</h2>${loteB}</div>
      ${espera.length ? `<div class="pj-decs">${espera.map(cartao).join('')}</div>` : `<section class="sis-card">${vazio('Nenhuma mensagem esperando o seu ok.', 'Quando a operação preparar uma, ela aparece aqui para você enviar ou descartar.')}</section>`}
      ${bloco('Últimos 7 dias', resto.length, resto.length ? `<ul class="sis-lista">${resto.map(linha).join('')}</ul>` : vazio('Nada saiu nos últimos 7 dias.'))}`;
  }

  // S23: o número do follow-up é o da cadência (a ficha escolhe); o clique não o troca (instância nula = a do item)
  const instDe = (id) => { const sel = document.querySelector(`select[data-msg-num="${CSS.escape(id)}"]`), m = mensagens.find((x) => x.id === id); return ehSdr(m) ? null : sel ? sel.value : msgNum[id] || (m && m.instancia) || 'continuum'; };
  async function escolherMensagem(id, acao) {
    if (msgEnviando) return;
    // S23: o mesmo texto pode ter campo na ficha aberta e na lista; vale o campo que tem o que se escreveu
    const caixas = [...document.querySelectorAll(`textarea[data-msg-campo="${CSS.escape(id)}"]`)];
    const campo = (caixas.length ? caixas.map((c) => c.value).find((v) => v.trim()) || '' : msgRascunho[id] || '').trim();
    const inst = instDe(id);
    msgEnviando = true;
    document.querySelectorAll(`[data-msg="${CSS.escape(id)}"] button`).forEach((b) => { b.disabled = true; });
    let r;
    try { r = await sb.rpc('escolher_mensagem', { p_fila_id: id, p_acao: acao, p_instancia: inst, p_campo: campo || null }); } catch (x) { r = { error: x }; }
    const { error } = r;
    msgEnviando = false;
    if (error) msgErros[id] = /não está mais aguardando/i.test(error.message || '') ? 'ela não está mais esperando (outra tela ou a VPS já resolveu)' : motivoErro(error);
    else { delete msgErros[id]; delete msgRascunho[id]; delete msgNum[id]; resolvidosSessao.add('msg|' + id); }
    await carregarMensagens(); desenhar();
    if (!error) sis.toast(acao === 'descartar' ? 'Mensagem descartada' : 'Mensagem aprovada: vai para a fila de envio', { acao: 'Desfazer', aoClicar: () => desfazerMensagem(id) });
    else if (aba !== 'mensagens') sis.toast(`Não gravou a mensagem: ${msgErros[id]}. Tente de novo.`, { ms: 7000 });
    return !error;
  }
  // I26.3: o lote é uma chamada escolher_mensagem por mensagem, todas juntas; um aviso só, e o Desfazer desfaz todas
  async function enviarLote() {
    if (msgEnviando) return;
    const ids = mensagens.filter((m) => m.estado === 'aguardando' && !(msgEscolhas[m.id] && !msgEscolhas[m.id].processado_em) && semCampo(m)).map((m) => m.id);
    if (!ids.length) return;
    msgEnviando = true;
    document.querySelectorAll('[data-msg-lote], [data-msg-enviar], [data-msg-descartar]').forEach((b) => { b.disabled = true; });
    const res = await Promise.all(ids.map(async (id) => {
      let r;
      try { r = await sb.rpc('escolher_mensagem', { p_fila_id: id, p_acao: 'enviar', p_instancia: instDe(id), p_campo: null }); } catch (x) { r = { error: x }; }
      return { id, error: r.error };
    }));
    msgEnviando = false;
    const ok = res.filter((x) => !x.error).map((x) => x.id), ko = res.filter((x) => x.error);
    ok.forEach((id) => { delete msgErros[id]; delete msgNum[id]; resolvidosSessao.add('msg|' + id); });
    ko.forEach((x) => { msgErros[x.id] = motivoErro(x.error); });
    await carregarMensagens(); desenhar();
    const frase = (ok.length ? `${ok.length} ${ok.length === 1 ? 'aprovada' : 'aprovadas'}: vão para a fila de envio` : 'Nenhuma gravou') + (ko.length ? ` · ${ko.length} não ${ko.length === 1 ? 'gravou' : 'gravaram'} (marcada${ko.length === 1 ? '' : 's'} no cartão)` : '');
    sis.toast(frase, ok.length ? { acao: 'Desfazer', aoClicar: () => desfazerMensagens(ok), ms: 10000 } : { ms: 7000 });
  }
  // I26.4: a que falhou volta para envio pelo mesmo clique; sem o reenvio no banco, o botão some nesta sessão com o porquê
  async function repetirMensagem(btn) {
    const id = btn.dataset.msgRepetir;
    btn.disabled = true;
    let r;
    try { r = await sb.rpc('escolher_mensagem', { p_fila_id: id, p_acao: 'enviar', p_instancia: instDe(id), p_campo: null }); } catch (x) { r = { error: x }; }
    if (r.error) {
      if (r.error.code === '23514' || /não está mais aguardando/i.test(r.error.message || '')) { reenvioOk = false; sis.toast('Reenviar uma mensagem que falhou ainda não está ligado. Copie o texto e envie pelo WhatsApp.', { ms: 8000 }); }
      else sis.toast(`Não voltou para envio: ${motivoErro(r.error)}. Tente de novo.`, { ms: 7000 });
      desenhar(); return;
    }
    await carregarMensagens(); desenhar();
    sis.toast('De volta para envio: sai na próxima rodada da fila', { acao: 'Desfazer', aoClicar: () => desfazerMensagem(id) });
  }
  async function desfazerMensagem(id) {
    let r;
    try { r = await sb.rpc('desfazer_mensagem', { p_fila_id: id }); } catch (x) { r = { error: x }; }
    if (r.error) sis.toast('Não desfez: ' + motivoErro(r.error) + '. A escolha segue valendo.', { ms: 7000 });
    await carregarMensagens(); desenhar();
    if (!r.error) sis.toast('Desfeito');
    return !r.error;
  }
  async function desfazerMensagens(ids) {
    const res = await Promise.all(ids.map((id) => Promise.resolve(sb.rpc('desfazer_mensagem', { p_fila_id: id })).catch((x) => ({ error: x }))));
    const falhas = res.filter((r) => r.error).length;
    await carregarMensagens(); desenhar();
    sis.toast(falhas ? `Desfeito, menos ${falhas}: a VPS já tinha pegado` : 'Desfeito');
  }

  // ── PRAZOS (§4.13) ─────────────────────────────────────
  // carga por dia (mapa de calor, navegação) para os prazos de prazos(contasVisiveis())
  function cargaPorDia(o = {}) {
    const mp = new Map();
    prazos(o.contas || contasVisiveis(), o).filter((p) => p.prazo).forEach((p) => { const r = mp.get(p.prazo) || { v: 0, n: 0, itens: [] }; r.n += 1; r.v += 1; r.itens.push(p); mp.set(p.prazo, r); });
    return mp;
  }
  const rotuloCarga = (d, reg) => { const n = reg ? reg.n : 0; return `${sis.diaCurto(d)} · ${n ? `${n} ${n === 1 ? 'prazo' : 'prazos'}` : 'nenhum prazo'}`; };
  // I23: a legenda é filtro (tipos ligados; nenhum = todos); os vencidos num bloco só, por conta, acima de hoje (recolhido
  // com mais de 10); o dia diz quantos são e quantos estão com você
  const TIPOS_PRAZO = [['marco', 'marco'], ['task', 'tarefa'], ['decisao', 'decisão'], ['receber', 'a receber']];
  const comVoce = (p) => p.tipo === 'decisao' || (p.de_quem === 'nos' && ehOperador(p.dono));
  function prazosHTML() {
    const base = prazos(contasVisiveis()).filter((p) => p.prazo);
    const todos = tiposPrazo.size ? base.filter((p) => tiposPrazo.has(p.tipo)) : base;
    const h0 = hoje(), mp = cargaPorDia();
    const porDia = {};
    todos.filter((p) => p.prazo >= h0 && diasAte(p.prazo) <= 45).forEach((p) => { (porDia[p.prazo] = porDia[p.prazo] || []).push(p); });
    const dias = Object.keys(porDia).sort();
    const atrasados = todos.filter((p) => p.prazo < h0);
    const naJanela = [...mp].filter(([d]) => d >= sis.soma(h0, -14) && d <= sis.soma(h0, 41));
    const cheio = naJanela.filter(([d]) => d >= h0).sort((a, b) => b[1].n - a[1].n || (a[0] < b[0] ? -1 : 1))[0];
    const venc14 = naJanela.filter(([d]) => d < h0).reduce((s, [, o]) => s + o.n, 0);
    const prox7 = naJanela.filter(([d]) => d >= h0 && d <= sis.soma(h0, 7)).reduce((s, [, o]) => s + o.n, 0);
    const calor = `<section class="sis-card">${cabCard('Carga de prazos', '<span class="sis-card-sub solta">de 14 dias atrás a 41 à frente · clique num dia</span>')}<div class="pj-calor-l"><div data-montar="calor-prazos"></div>
      <div class="sis-stats pj-stats pj-calor-n"><div><b>${venc14}</b>${venc14 ? chip('vencidos em 14 dias', 'bad ponto') : '<span>vencidos em 14 dias</span>'}</div><div><b>${prox7}</b><span>nos próximos 7 dias</span></div>${cheio ? `<div><b>${dataBR(cheio[0])}</b><span>dia mais cheio à frente · ${cheio[1].n} ${cheio[1].n === 1 ? 'prazo' : 'prazos'}</span></div>` : ''}</div></div></section>`;
    const nTipo = (k) => base.filter((p) => p.tipo === k).length;
    const legenda = `<div class="pj-tipos" role="group" aria-label="Mostrar só estes tipos">${TIPOS_PRAZO.map(([k, r]) => `<button type="button" class="sis-chip" data-tipo-prazo="${k}" aria-pressed="${tiposPrazo.has(k)}">${r}<span class="n">${nTipo(k)}</span></button>`).join('')}</div>`;
    if (!dias.length && !atrasados.length) return calor + `<section class="sis-card">${cabCard('Linha do tempo', legenda)}${vazio(tiposPrazo.size ? 'Nenhum prazo deste tipo neste filtro.' : 'Nenhum prazo nos próximos 45 dias neste filtro.', 'Prazo novo entra pelo "+ prazo" no cartão da conta, em Projetos.')}</section>`;
    // atrasados: por conta, a conta com o atraso maior em cima
    const porConta = {};
    atrasados.forEach((p) => { (porConta[p.conta] = porConta[p.conta] || []).push(p); });
    const grupos = Object.entries(porConta).map(([nome, ps]) => ({ nome, ps: ps.sort((a, b) => a.prazo.localeCompare(b.prazo)), pior: Math.max(...ps.map((p) => -diasAte(p.prazo))) })).sort((a, b) => b.pior - a.pior || a.nome.localeCompare(b.nome));
    const blocoAtras = atrasados.length ? `<details class="pj-atras" data-k="prazos|atrasados"${atrasados.length <= 10 ? ' open' : ''}><summary><h3>Atrasados</h3>${chip(`<span class="n">${atrasados.length}</span>`, 'bad')}<span>${grupos.length} ${grupos.length === 1 ? 'conta' : 'contas'} · ${atrasados.filter(comVoce).length} com você</span></summary>
      ${grupos.map((g) => `<section class="pj-atras-g" aria-label="${esc(g.nome)}"><header class="pj-dia-h"><b>${esc(g.nome === 'casa' ? 'Casa' : g.nome)}</b><span>${g.ps.length} · o mais atrasado há ${g.pior} dia${g.pior === 1 ? '' : 's'}</span></header><ul class="sis-lista">${g.ps.map((p) => linhaPrazoHTML(p, true)).join('')}</ul></section>`).join('')}</details>` : '';
    return calor + `<section class="sis-card">${cabCard('Linha do tempo', legenda)}${blocoAtras}<div class="pj-dias">${dias.map((d) => {
      const n = diasAte(d), dt = new Date(d + 'T00:00:00'), its = porDia[d], nv = its.filter(comVoce).length;
      return `<section class="pj-dia ${n === 0 ? 'hoje' : ''}" id="dia-${d}" aria-label="${dataBR(d)}"><header class="pj-dia-h"><b>${dataBR(d)}</b><span>${diaSemana[dt.getDay()]} · ${relativo(n)} · ${its.length} ${its.length === 1 ? 'prazo' : 'prazos'}${nv ? ` · ${nv} com você` : ''}</span>${n === 0 ? chip('hoje', 'warn ponto') : ''}</header>
        <ul class="sis-lista">${its.map((p) => linhaPrazoHTML(p, false)).join('')}</ul></section>`;
    }).join('')}</div></section>`;
  }
  function rolarAoDia(iso) {
    // dia que já passou: abre o bloco dos atrasados
    if (iso < hoje()) { const a = document.querySelector('details.pj-atras'); if (a) { a.open = true; rolarAte(a); return; } }
    const ds = [...document.querySelectorAll('.pj-dia[id^="dia-"]')];
    const alvo = ds.find((s) => s.id.slice(4) >= iso) || ds[ds.length - 1];
    if (!alvo) return;
    alvo.scrollIntoView({ behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth', block: 'start' });
    alvo.classList.remove('marcado'); void alvo.offsetWidth; alvo.classList.add('marcado');
  }

  // ── OPERAÇÃO (08/11/2026 · §4.7) ───────────────────────
  // plano: 60-planos/sistema-operacao/PLANO-SISTEMA-OPERACAO-2026-11-08.md, passo 5. Um aviso, um motivo, um ato.
  async function carregarCaixa() {
    try {
      const { data, error } = await sb.rpc('painel_dados');
      if (error || !data) { caixa = null; return; }
      const k = (data.kpis || []).find((r) => r.escopo === 'todas') || (data.kpis || [])[0] || null;
      const mesAtual = hojeReal().slice(0, 7);   // I35: o mês de Brasília (o UTC trocava de mês às 21h do último dia)
      const meses = (data.dre_mensal || []).filter((r) => r.escopo === 'todas' && r.mes < mesAtual).sort((a, b) => (a.mes < b.mes ? 1 : -1)).slice(0, 3);
      const saidaMedia = meses.length ? meses.reduce((s, r) => s + Number(r.saidas || 0), 0) / meses.length : null;
      // a projeção (minigráfico do caixa) e as contrapartes (busca) vêm da mesma leitura; nada novo é pedido ao banco
      const projecao = (data.projecao || []).slice().sort((a, b) => (a.dia < b.dia ? -1 : 1));
      const contrapartes = [...new Set([...(data.lancamentos || []).filter((r) => r.conta !== 'conciliar'), ...(data.contas_resumo || [])].map((r) => r.contraparte).filter(Boolean))];
      caixa = { k, saidaMedia, nMeses: meses.length, kpis: data.kpis || [], projecao, contrapartes };
    } catch (e) { caixa = null; }
  }
  let montar = [];   // peças que o sistema.js devolve como elemento (barras, calor) entram depois do innerHTML
  // o botão 'WhatsApp' chama a Evolution e envia a mensagem por ela, com janela de confirmação antes de enviar:
  // o popup grava em public.entregaveis_envios (012-envio-entregavel.sql); a VPS
  // (entregaveis_do_painel.py) põe na fila do mensageiro com o PDF, aprovado pelo clique, e ele sai pela Evolution.
  let envios = [], enviosOk = true;
  async function carregarEnvios() {
    const { data, error } = await sb.from('entregaveis_envios').select('*').order('id', { ascending: false }).limit(300);
    if (error) { enviosOk = false; return; }
    enviosOk = true; envios = data || [];
  }
  let rascEnt = [], rascOk = true;
  async function carregarRascunhos() {
    const { data, error } = await sb.from('entregaveis_rascunhos').select('*').order('id', { ascending: false }).limit(300);
    if (error) { rascOk = false; return; }
    rascOk = true; rascEnt = data || [];
  }
  // ── leads: os cadastros do formulário da página de vendas caem no sistema e viram um CRM.
  // Fonte: public.leads (016-leads.sql), lido com a sessão; o dado nunca fica no HTML nem no localStorage.
  const ETAPAS_LEAD = [['novo', 'Novo'], ['contato', 'Em contato'], ['conversa', 'Conversa marcada'], ['proposta', 'Proposta'], ['ganho', 'Ganho'], ['perdido', 'Perdido'], ['descartado', 'Descartado']];
  // 17/11/2026 (A09 do PLANO-ATENDENTE-TRAFEGO): o lead do WhatsApp entra pela VPS (027-leads-canal.sql) com canal, anúncio,
  // campanha, última mensagem e com quem está. select('*') lê o banco de antes do 027 sem quebrar: os campos só faltam.
  let leads = [], leadsOk = true, leadsFalta = false, leadsAbertos = {}, leadsLidoEm = 0, leadsMin = 0;
  async function carregarLeads() {
    const { data, error } = await sb.from('leads').select('*').order('criado_em', { ascending: false }).limit(500);
    if (error) { leadsOk = false; leadsFalta = faltaNoBanco(error); return; }
    leadsOk = true; leadsFalta = false; leads = data || []; leadsLidoEm = Date.now();
  }
  const nomeEtapaLead = (k) => (ETAPAS_LEAD.find((e) => e[0] === k) || [k, k])[1];
  const novoParado = (l) => l.etapa === 'novo' && l.criado_em && Date.now() - Date.parse(l.criado_em) > 864e5;
  // I40.f: sem navigator.clipboard (página sem https, navegador antigo) cai no execCommand com um textarea de passagem;
  // I40.g: o mesmo retorno serve ao caminho em <code> (o texto volta sozinho em 1,5 s)
  async function copiar(texto, btn) {
    const t = btn.textContent;
    const volta = (msg) => { btn.textContent = msg; sis.toast(msg === 'copiado ✓' ? 'Copiado' : 'Não copiou: selecione e copie à mão'); setTimeout(() => { btn.textContent = t; }, 1500); };
    try {
      if (navigator.clipboard && window.isSecureContext !== false) await navigator.clipboard.writeText(texto);
      else {
        const ta = document.createElement('textarea'); ta.value = texto; ta.setAttribute('readonly', ''); ta.style.cssText = 'position:fixed;top:0;left:0;opacity:0';
        document.body.append(ta); ta.select(); const ok = document.execCommand('copy'); ta.remove(); if (!ok) throw new Error('execCommand');
      }
      volta('copiado ✓');
    } catch (e) { volta('não copiou'); }
  }

  // ── AGENDA (11/11/2026) ────────────────────────────────
  // a agenda do {{OPERADOR}} também no Continuum Analytics: criar, editar e excluir eventos pela tela
  // lá e pelo repo.. mover eventos de um dia para outro arrastando no kanban. link de calls lá também […] quero abrir os
  // PDFs das calls por lá também". A tela lê o próprio Google Calendar (continuumaisystems@gmail.com) pela Edge Function
  // `agenda` (supabase/functions/agenda): o que o repo cria pelo MCP ou pelo agenda.py aparece aqui. Nada de segredo na
  // página: a sessão do Supabase autentica, a credencial do Google mora no banco. Hora sempre de Brasília.
  const AG_FN = cfg.supabaseUrl + '/functions/v1/agenda';
  // 16/11/2026 (PLANO-ITERACAO-SISTEMA §3, I05/I22): conecta pela ponte no Apps Script (o padrão), conta de serviço ou OAuth;
  // evento de vários dias em cada dia, desfazer depois de mover e de excluir, criar na linha, mover pelo teclado.
  const ag = { segunda: null, eventos: null, estado: null, erro: '', erroCon: '', msg: '', tom: '', carregando: false, iniciada: false, indo: {}, rolou: '',
    desfazer: null, desfazerT: 0, novoDia: null, outros: false, focar: null };
  const p2a = (n) => String(n).padStart(2, '0');
  const hojeBSB = () => { const d = new Date(Date.now() - 3 * 36e5); return `${d.getUTCFullYear()}-${p2a(d.getUTCMonth() + 1)}-${p2a(d.getUTCDate())}`; };
  const somaDia = (iso, n) => { const d = new Date(iso + 'T12:00:00Z'); d.setUTCDate(d.getUTCDate() + n); return d.toISOString().slice(0, 10); };
  const diaSem = (iso) => new Date(iso + 'T12:00:00Z').getUTCDay();
  const diaLongo = (iso) => `${diaSemana[diaSem(iso)]} ${dataBR(iso)}`;
  async function chamarAgenda(corpo) {
    if (window.AGENDA_STUB) return window.AGENDA_STUB(corpo);   // teste em file:// (nunca no ar)
    const { data: { session } } = await sb.auth.getSession();
    // a chave publicável passa no gateway; a sessão vai em x-sessao e a função confere quem é (supabase/functions/agenda)
    const r = await fetch(AG_FN, { method: 'POST', body: JSON.stringify(corpo), headers: { 'Content-Type': 'application/json', apikey: cfg.supabaseKey,
      Authorization: 'Bearer ' + cfg.supabaseKey, 'x-sessao': session ? session.access_token : '' } });
    const j = await r.json().catch(() => ({}));
    if (!r.ok) { const e = new Error(j.erro || j.message || 'a agenda respondeu ' + r.status); e.status = r.status; throw e; }
    return j;
  }
  const agHora = (e) => e.dia_todo ? 'dia todo' : `${e.inicio}–${e.fim}`;
  // último dia em que o evento aparece (o que termina às 00:00 não ocupa o dia seguinte)
  const agUltimo = (e) => { const u = e.dia_fim || e.dia; return !e.dia_todo && e.fim === '00:00' && u > e.dia ? somaDia(u, -1) : u; };
  function agCartao(e, d) {
    const cont = d !== e.dia, ult = agUltimo(e), extra = [];
    if (cont) extra.push('continua');
    else if (ult !== e.dia) extra.push('até ' + dataBR(ult));
    if (e.recorrente) extra.push('repete');
    const hora = !cont ? agHora(e) : e.dia_todo || d !== ult ? 'dia todo' : 'até ' + e.fim;
    const acoes = (e.link_call ? `<a class="call" href="${esc(e.link_call)}" target="_blank" rel="noopener">${esc(e.tipo_call || 'call')}</a>` : '')
      + (e.pdfs || []).map((p, i) => `<button type="button" data-ag-pdf="${esc(p.caminho)}" title="${esc(p.nome)}">Folha da call${e.pdfs.length > 1 ? ' ' + (i + 1) : ''}</button>`).join('')
      + (e.link_call && !(e.pdfs || []).length ? '<span class="ag-sem">sem folha</span>' : '');   // I46
    return `<div class="sis-kcard ag-ev${e.dia_todo ? ' dia-todo' : ''}${cont ? ' cont' : ''}${ag.indo[e.id] ? ' indo' : ''}" role="button" tabindex="0" data-ag-ev="${esc(e.id)}" data-ag-cdia="${d}"
        aria-label="${esc(`${e.titulo}, ${diaLongo(d)}, ${hora}${cont ? ', continuação' : ''}. Enter edita; Alt+seta para a esquerda ou para a direita move um dia; arraste para outro dia.`)}">
      <span class="ag-h">${hora}${extra.length ? ' · ' + extra.join(' · ') : ''}</span>
      <span class="ag-t">${esc(e.titulo)}</span>${acoes ? `<span class="ag-acoes">${acoes}</span>` : ''}</div>`;
  }

  // ── busca (3.21, F6): o que se acha nesta página ───────
  function abrirConta(nome) { conta = nome; soAtivas = false; const s = $('#f-conta'); if (s) s.value = nome; if (aba === 'projetos') desenhar(); else location.hash = 'projetos'; }
  function abrirDecisao(id) { depois = () => rolarAte(document.querySelector(`article[data-dec="${CSS.escape(id)}"]`)); if (aba === 'decisoes') desenhar(); else location.hash = 'decisoes'; }
  // I24.5: a ficha abre na janela, na tela Comercial (sem a ficha no dado, rola até o funil)
  function abrirFicha(nome) { const ir = () => { if (!abrirFichaModal(nome)) rolarAte(document.querySelector('.com-kanban')); }; fichaAberta = nome; if (aba === 'comercial') ir(); else { depois = ir; location.hash = 'comercial'; } }
  sis.buscaFonte(() => {
    if (!dados) return [];
    const out = [];
    (dados.contas || []).forEach((c) => out.push({ grupo: 'Contas', titulo: c.conta, sub: `${c.fase || ''}${c.ativa ? '' : ' · fora das ativas'}`, inicial: c.conta, ir: () => abrirConta(c.conta) }));
    (dados.decisoes || []).forEach((d) => out.push({ grupo: 'Decisões', titulo: d.titulo || d.id, sub: d.conta, ic: 'decisoes', ir: () => abrirDecisao(d.id) }));
    ((dados.comercial || {}).itens || []).forEach((i) => out.push({ grupo: 'Comercial', titulo: i.nome, sub: i.etapa_nome || '', ic: 'comercial', ir: () => abrirFicha(i.nome) }));
    leads.forEach((l) => out.push({ grupo: 'Leads', titulo: l.nome, sub: `${l.empresa ? l.empresa + ' · ' : ''}${nomeEtapaLead(l.etapa)}`, ic: 'leads', ir: () => comPartes(() => abrirLead(l.id)) }));
    ((caixa && caixa.contrapartes) || []).forEach((n) => out.push({ grupo: 'Lançamentos', titulo: n, sub: 'Caixa', ic: 'lancamentos', ir: '/index.html?busca=' + encodeURIComponent(n) + '#lancamentos' }));
    // I29.1: os prazos abertos das contas (levam a Prazos, no dia, com a linha marcada), os entregáveis prontos e os eventos da semana
    prazos(dados.contas || [], { semDono: true, semConta: true }).filter((p) => p.tipo === 'marco').forEach((p) => out.push({ grupo: 'Prazos', titulo: p.curto || p.o_que,
      sub: `${p.conta} · ${p.prazo ? dataBR(p.prazo) + ' · ' + relativo(p.dias) : 'sem data'}`, inicial: p.conta, ir: () => irPrazo(p) }));
    (dados.entregaveis || []).filter((e) => e.grupo === 'prontos').forEach((e) => out.push({ grupo: 'Entregáveis', titulo: e.titulo, sub: `${e.conta} · pronto para enviar`, ic: 'entregaveis', ir: () => irEntregavel(e) }));
    (ag.eventos || []).forEach((e) => out.push({ grupo: 'Agenda', titulo: e.titulo || 'evento', sub: `${diaLongo(e.dia)} · ${agHora(e)}`, ic: 'agenda', ir: () => irEvento(e) }));
    // I29.2: comandos ("Fazer"). A nota por conta só aparece quando a busca começa por "nota" (gatilho), para o nome de uma conta ir à conta
    (dados.contas || []).forEach((c) => out.push({ grupo: 'Fazer', titulo: `Nota para ${c.conta}…`, sub: c.ativa ? 'grava no registro da conta' : 'fora das ativas · grava no registro', inicial: '+', gatilho: 'nota',
      pedir: { rotulo: `Nota para ${c.conta}`, sub: 'Vai literal para o registro da conta, com a data. Nada é enviado a ninguém.', placeholder: 'O que aconteceu ou mudou', ok: 'Gravar nota', aoGravar: (txt) => notaConta(c, txt) } }));
    out.push({ grupo: 'Fazer', titulo: 'Novo evento…', sub: 'Agenda, hoje', inicial: '+', chave: 'agenda criar marcar call', ir: novoEventoBusca });
    out.push({ grupo: 'Fazer', titulo: 'Novo entregável…', sub: 'o rascunho vira tarefa', inicial: '+', chave: 'criar peca rascunho', ir: novoEntregavelBusca });
    out.push({ grupo: 'Fazer', titulo: 'Resolver em sequência', sub: 'a fila do que depende de você', inicial: '+', chave: 'fila com voce', ir: () => { if (filaOperador().some((i) => !i.feito)) comPartes(() => abrirSequencia()); else sis.toast('Nada esperando você agora.'); } });
    return out;
  });
  // os destinos da busca (I29): cada um leva à tela e ao item, sem mudar o filtro de quem usa além do necessário
  function irPrazo(p) {
    const ir = () => {
      const k = p.alvo ? [p.alvo, p.dono_pasta || '', p.ref || '', p.prazo || ''].join('|') : null;
      const li = k && [...document.querySelectorAll('#conteudo li[data-chave-acao]')].find((el) => el.dataset.chaveAcao === k);
      if (li) { const d = li.closest('details'); if (d) d.open = true; li.classList.remove('pj-fora-texto'); rolarAte(li); } else if (p.prazo) rolarAoDia(p.prazo);
    };
    textos.prazos = ''; if (dono && p.de_quem !== dono) dono = '';
    if (conta && conta !== p.conta) conta = '';
    if (aba === 'prazos') { desenhar(); setTimeout(ir, 40); } else { depois = ir; location.hash = 'prazos'; }
  }
  function irEntregavel(e) {
    conta = e.conta; soAtivas = false; const s = $('#f-conta'); if (s) s.value = conta; textos.entregaveis = '';
    const ir = () => { const li = document.querySelector(`#conteudo [data-ent-linha="${CSS.escape(e.id)}"]`); if (li) { const d = li.closest('details'); if (d) d.open = true; rolarAte(li); } };
    if (aba === 'entregaveis') { desenhar(); setTimeout(ir, 40); } else { depois = ir; location.hash = 'entregaveis'; }
  }
  function irEvento(e) { if (aba === 'agenda') agAbrir(e.id); else { depois = () => agAbrir(e.id); location.hash = 'agenda'; } }
  function novoEventoBusca() {
    const h = hojeBSB();
    const abre = () => { if (ag.segunda && !agNaSemana(h)) { agSemana(0).then(() => { ag.novoDia = h; desenhar(); }); return; } ag.novoDia = h; desenhar(); };
    if (aba === 'agenda') abre(); else { depois = abre; location.hash = 'agenda'; }
  }
  function novoEntregavelBusca() {
    novoAberto = true;
    const focar = () => (document.getElementById('novo-ent-conta') || document.getElementById('novo-ent-tit'))?.focus();
    if (aba === 'entregaveis') { desenhar(); focar(); } else { depois = focar; location.hash = 'entregaveis'; }
  }
  // I29 · nota rápida para a conta (a tecla N abre a busca com "nota "): registrar_acao com alvo 'conta' e a ação 'nota'; o ref
  // é um rótulo único por nota ("nota|<ms>"), para a nota não substituir a fase mudada da conta que ainda espera a VPS
  async function notaConta(c, txt) {
    if (!acoesOk) return 'Gravar pela tela ainda não está ligado: a leitura das ações falhou. Atualize e tente de novo.';
    const { data, error } = await sb.rpc('registrar_acao', { p_alvo: 'conta', p_conta: pastaDe(c), p_ref: 'nota|' + Date.now(), p_prazo: null, p_acao: 'nota', p_valor: null, p_nota: txt });
    if (error || !data) return 'Não salvou: ' + motivoErro(error) + '. Tente de novo.';
    acoes = [data, ...acoes];
    return () => sis.toast(`Nota salva em ${c.conta}`, { acao: 'Desfazer', aoClicar: () => desfazerAcao(data.id) });
  }

  // ── desenho ────────────────────────────────────────────
  // I20: redesenhar a mesma tela não derruba o que o usuário abriu — guarda a rolagem, o foco (pelo id ou pelos data-*) e os
  // details abertos e fechados (data-k: tela + conta + nome), e devolve tudo depois de trocar o HTML
  function guardarTela(el) {
    if (aba !== ultimaAba) return null;
    const g = { y: window.scrollY, abertos: new Set(), fechados: new Set(), foco: null };
    el.querySelectorAll('details[data-k]').forEach((d) => (d.open ? g.abertos : g.fechados).add(d.dataset.k));
    const a = document.activeElement;
    if (a && a !== document.body && el.contains(a)) {
      if (a.id) g.foco = '#' + CSS.escape(a.id);
      else {
        const at = [...a.attributes].filter((x) => x.name.startsWith('data-') && x.name !== 'data-linha' && x.name !== 'data-armado').map((x) => `[${x.name}="${CSS.escape(x.value)}"]`).join('');
        if (at) g.foco = a.tagName.toLowerCase() + at;
      }
    }
    return g;
  }
  function devolverTela(el, g) {
    if (!g) return;
    el.querySelectorAll('details[data-k]').forEach((d) => { if (g.abertos.has(d.dataset.k)) d.open = true; else if (g.fechados.has(d.dataset.k)) d.open = false; });
    if (g.foco) { try { const f = el.querySelector(g.foco); if (f) f.focus({ preventScroll: true }); } catch (e) {} }
    if (Math.abs(window.scrollY - g.y) > 1) window.scrollTo(0, g.y);
  }
  function desenhar() {
    if (!dados) return;
    fecharFase();
    linhasReg = {};
    sis.segMarcar($('#f-seg'), (b) => (b.id === 'f-ativas') === soAtivas);
    const r = dados.resumo || {};
    $('#f-ativas').textContent = `Ativas${r.ativas != null ? ' ' + r.ativas : ''}`;
    $('#f-todas').textContent = `Todas${r.contas != null ? ' ' + r.contas : ''}`;
    $('#f-conta').value = conta;
    rotularContas();
    const temFiltro = COM_FILTRO.includes(aba), temTexto = COM_TEXTO.includes(aba);
    document.querySelector('[data-sis-filtros]').hidden = !temFiltro && !temTexto;
    $('#f-seg').hidden = !temFiltro; $('#f-conta').hidden = !temFiltro;
    $('#f-texto').hidden = !temTexto;
    if ($('#f-texto').value !== (textos[aba] || '')) $('#f-texto').value = textos[aba] || '';
    $('#f-dono').hidden = !COM_DONO.includes(aba);
    sis.segMarcar($('#f-dono'), (b) => b.dataset.dono === dono);
    // contadores da barra lateral: os mesmos do Caixa (sistema.js, F6); leitura que falhou não vira zero
    sis.contadoresProjetos(dados, msgOk ? mensagens : null);
    // I42: aqui Decisões conta só as que ainda esperam (a resposta dada nesta sessão sai do número); vermelho se alguma venceu
    { const esp = (dados.decisoes || []).filter((d) => !escolhas[d.id]); sis.contador('decisoes', esp.length, esp.some((d) => d.prazo && diasAte(d.prazo) < 0) ? 'bad' : 'warn'); }
    sis.contadorCaixa(caixa ? caixa.kpis : null);
    // I25.8: o contador de Leads é dos novos; fica âmbar quando um deles espera há mais de 24 h
    sis.contador('leads', leadsOk ? leads.filter((l) => l.etapa === 'novo').length : 0, leadsOk && leads.some(novoParado) ? 'warn' : '');
    // Com você (I02.7): o contador é o que está em Agora; o aviso do pé cita o primeiro item da fila
    const fila = filaOperador({ padrao: true }).filter((i) => !i.feito), agora = fila.filter((i) => blocoDe(i) === 'agora');
    sis.contador('comvoce', agora.length, 'bad');
    // fila vazia: o aviso do pé mostra o estado da Operação, que mora na parte das telas (I39: se ela não veio, vem agora)
    const avisoVazio = () => sis.aviso({ estado: estadoOperacao().estado, motivo: 'nada depende de você agora', href: '#operacao' });
    if (fila.length) sis.aviso({ estado: agora.length ? 'critica' : 'atencao', palavra: 'Com você', motivo: `${fila[0].conta}: ${fila[0].titulo}`, href: '#comvoce' });
    else if (parteOk.telas) avisoVazio();
    else parte('telas').then(() => { if (!filaOperador({ padrao: true }).some((i) => !i.feito)) avisoVazio(); }, () => {});
    pintarSinc();
    montar = [];
    const el = $('#conteudo');
    const trafego = el.querySelector('#tela-trafego');
    if (aba !== 'trafego') trafego?.dispatchEvent(new Event('fechar-trafego'));
    // I39: a tela que mora noutra parte espera a parte chegar (esqueleto no lugar); sem rede, diz e oferece de novo
    const pt = PARTE_DA_TELA[aba], pes = (PESADAS_DA_TELA[aba] || []).filter((k) => faltam.has(k));
    if ((pt && !parteOk[pt]) || pes.length) {
      el.setAttribute('aria-busy', 'true'); el.innerHTML = esqHTML();
      sis.marcarAtual();
      const tela = aba;
      Promise.all([pt ? parte(pt) : null, pes.length ? lerPesadas(pes) : null]).then(() => { if (aba === tela) desenhar(); }, (x) => {
        console.error(x);
        if (aba !== tela) return;
        el.removeAttribute('aria-busy'); el.innerHTML = `<section class="sis-card"><p class="vazio">Não consegui abrir esta tela agora. <button type="button" class="pj-link" data-recarregar>Tentar de novo</button></p></section>`;
      });
      return;
    }
    el.removeAttribute('aria-busy');
    const guardado = guardarTela(el);
    // a função de cada tela se procura só na hora (as das outras partes não existem antes de baixar)
    if (aba !== 'trafego' || !trafego) {
      el.innerHTML = { comvoce: () => comvoceHTML(), operacao: () => operacaoHTML(), comercial: () => comercialHTML(), projetos: () => projetosHTML(), decisoes: () => decisoesHTML(), mensagens: () => mensagensHTML(), prazos: () => prazosHTML(), onboarding: () => onboardingHTML(), entregaveis: () => entregaveisHTML(), despachante: () => despachanteHTML(), gasto: () => gastoHTML(), seguranca: () => segurancaHTML(), agenda: () => agendaHTML(), leads: () => leadsHTML(), whatsapp: () => whatsappHTML(), trafego: () => '<div id="tela-trafego"></div>' }[aba]();
      if (aba === 'trafego') montarTrafego(el.firstElementChild, { sb, hoje, faltaNoBanco, naoLigado });
    }
    montar.forEach((fn) => { try { fn(); } catch (e) { console.error(e); } });
    if (sis.etapas) sis.etapas(el);   // I37.3: no celular, o kanban mostra uma etapa por vez, escolhida nas pílulas
    if (sis.rotularDetalhes) sis.rotularDetalhes(el);   // I38.5: o details com h2 no summary ganha nome com o título e a contagem
    aplicarTexto();
    devolverTela(el, guardado);
    if (aba === 'agenda') agDepois();
    if (parteOk.telas) { pintarFichaModal(); pintarLeadModal(); }   // I24 · I25: a janela aberta acompanha o dado novo
    if (aba === 'prazos') {
      const h = hoje(), mp = cargaPorDia();
      document.querySelector('[data-montar="calor-prazos"]')?.replaceWith(sis.calor(mp, { de: sis.soma(h, -14), ate: sis.soma(h, 41), hoje: h, modo: 'navegacao', contagem: true,
        resumo: 'Prazos por dia, de duas semanas atrás a seis à frente', rotulo: rotuloCarga, onClick: (d) => rolarAoDia(d) }));
      if (prazoDia) { const d = prazoDia; prazoDia = null; setTimeout(() => rolarAoDia(d), 30); }
    }
    if (aba !== ultimaAba) { el.classList.add('sis-entra'); setTimeout(() => el.classList.remove('sis-entra'), 700); ultimaAba = aba; }
    history.replaceState(null, '', location.pathname + '#' + aba);
    sis.marcarAtual();
    if (depois) { const fn = depois; depois = null; setTimeout(fn, 30); }
    try { localStorage.setItem('projetos.ui', JSON.stringify({ soAtivas, dono, conta, vista: vistaProj })); } catch (e) {}   // a aba não se grava (I14.3, I40.b)
  }

  function preencherContas() {
    const sel = $('#f-conta');
    sel.innerHTML = '<option value="">Todas as contas</option>' + (dados.contas || []).map((c) => `<option value="${esc(c.conta)}">${esc(c.conta)}${c.ativa ? '' : ' (' + esc(c.fase || '?') + ')'}</option>`).join('');
    if (conta && !(dados.contas || []).some((c) => c.conta === conta)) conta = '';   // a conta guardada que saiu do dado
    sel.value = conta;
    rotularContas();
  }
  // na tela Entregáveis, cada conta do seletor leva quantos prontos tem (I04.4: as pílulas de conta saíram)
  function rotularContas() {
    const sel = $('#f-conta'); if (!sel || !dados) return;
    const n = {};
    if (aba === 'entregaveis') (dados.entregaveis || []).forEach((e) => { if (e.grupo === 'prontos') n[e.conta] = (n[e.conta] || 0) + 1; });
    const total = Object.values(n).reduce((s, v) => s + v, 0);
    [...sel.options].forEach((op) => {
      const c = (dados.contas || []).find((x) => x.conta === op.value);
      const base = !op.value ? 'Todas as contas' : op.value + (c && !c.ativa ? ' (' + (c.fase || '?') + ')' : '');
      const k = op.value ? n[op.value] : total;
      op.textContent = base + (aba === 'entregaveis' && k ? ` · ${k} ${k === 1 ? 'pronto' : 'prontos'}` : '');
    });
  }

  // 16/11/2026 (I19.1): o esqueleto do primeiro carregamento, três blocos na forma da tela pedida
  const FORMA_ESQ = { comvoce: [[1, 'topo'], [5], [3]], decisoes: [[2, 'topo'], [5], [5]], mensagens: [[1, 'topo'], [4], [3]], operacao: [[2, 'topo'], [3], [4]], agenda: [[1, 'topo'], [6], [3]] };
  function esqHTML() {
    const larg = ['92%', '74%', '86%', '62%', '80%', '70%'];
    const bloco = ([n, tipo]) => `<section class="sis-card pj-esq${tipo ? ' ' + tipo : ''}"><span class="sis-esq t"></span>${Array.from({ length: n }, (_, i) => `<span class="sis-esq" style="width:${larg[i % larg.length]}"></span>`).join('')}</section>`;
    return `<div class="pj-esqs" role="status" aria-label="Carregando a tela">${(FORMA_ESQ[aba] || [[2, 'topo'], [4], [4]]).map(bloco).join('')}</div>`;
  }
  function esqueleto() {
    const el = $('#conteudo'); if (!el || dados) return;
    el.setAttribute('aria-busy', 'true');
    el.innerHTML = esqHTML();
  }
  // I18.3 · I19: a leitura principal falhou → sem dado nenhum, o aviso diz o que houve e tem "tentar de novo"; com dado de
  // antes, a tela fica como está e o aviso embaixo oferece de novo. As outras leituras falham cada uma no seu lugar.
  let carregando = false, ultimaLeitura = 0;
  // I21 · I39 (16/11/2026): a primeira leitura traz o payload sem as três chaves pesadas (entregáveis, despachante e gasto);
  // o resumo delas (`parcial`, do painel-projetos.py) serve a Com você, a busca e a barra lateral, e a chave inteira vem
  // quando a tela que a usa abre (lerPesadas). É um select por caminho no JSON (dados->chave), sem SQL novo. Payload sem
  // `parcial` (gerador antigo) lê o documento inteiro, como antes.
  const LEVES = ['gerado_em', 'hoje', 'resumo', 'contas', 'decisoes', 'tasks_casa', 'onboarding', 'sem_resposta', 'comercial', 'receita', 'parcial'];
  const PESADAS_DA_TELA = { entregaveis: ['entregaveis'], despachante: ['despachante'], gasto: ['gasto_api'], seguranca: ['seguranca'] };
  const porCaminho = (ks) => ks.map((k) => `${k}:dados->${k}`).join(', ');
  const faltam = new Set();   // chaves pesadas que esta leitura ainda não trouxe inteiras
  async function lerEstado() {
    const r = await Promise.resolve(sb.from('projetos_estado').select(porCaminho(LEVES) + ', atualizado_em').eq('id', 1).maybeSingle()).catch((x) => ({ error: x }));
    if (r.error || !r.data) return r;
    const d = r.data, pc = d.parcial;
    if (!pc || !Array.isArray(pc.pesadas)) {   // gerador antigo: o documento inteiro
      const t = await Promise.resolve(sb.from('projetos_estado').select('dados, atualizado_em').eq('id', 1).maybeSingle()).catch((x) => ({ error: x }));
      return t.error || !t.data ? t : { data: { dados: t.data.dados } };
    }
    const extra = (pc.chaves || []).filter((k) => !LEVES.includes(k) && !pc.pesadas.includes(k));   // chave nova que a página não conhece
    if (extra.length) { const t = await Promise.resolve(sb.from('projetos_estado').select(porCaminho(extra)).eq('id', 1).maybeSingle()).catch(() => ({})); if (t && t.data) Object.assign(d, t.data); }
    delete d.atualizado_em;
    pc.pesadas.forEach((k) => { d[k] = pc[k] != null ? pc[k] : null; });
    return { data: { dados: d, pesadas: pc.pesadas } };
  }
  const lendoPesadas = {};
  function lerPesadas(ks) {
    const chave = ks.join(',');
    if (!lendoPesadas[chave]) lendoPesadas[chave] = Promise.resolve(sb.from('projetos_estado').select(porCaminho(ks)).eq('id', 1).maybeSingle())
      .then((r) => {
        if (r.error || !r.data) throw r.error || new Error('vazio');
        ks.forEach((k) => { if (!(k in r.data)) return; dados[k] = k === 'entregaveis' ? ajustarDias({ hoje: dados.hoje, entregaveis: r.data[k] || [] }).entregaveis : r.data[k]; faltam.delete(k); });
      })
      .finally(() => { delete lendoPesadas[chave]; });
    return lendoPesadas[chave];
  }
  async function carregar(o = {}) {
    if (o.manual && aba === 'trafego' && $('#tela-trafego')) {
      $('#tela-trafego').dispatchEvent(new Event('atualizar-trafego'));
      return;
    }
    if (carregando) return;
    carregando = true; lendo = true; pintarSinc();
    esqueleto();
    let r;
    try {
      [r] = await Promise.all([lerEstado(),
        carregarEscolhas(), carregarAcoes(), carregarCaixa(), carregarMensagens(), carregarEnvios(), carregarRascunhos(), carregarLeads()].map((p) => Promise.resolve(p).catch((x) => { console.error(x); return {}; })));
    } finally { carregando = false; lendo = false; }
    const { data, error } = r || {};
    ultimaLeitura = Date.now();
    if (error || !data || !data.dados) {
      pintarSinc();
      if (dados) { sis.toast('Não consegui atualizar agora: segue o dado de antes.', { acao: 'Tentar de novo', aoClicar: () => carregar({ manual: true }), ms: 9000 }); return; }
      const el = $('#conteudo'); el.innerHTML = ''; el.removeAttribute('aria-busy');
      $('#aviso').hidden = false;
      $('#aviso').innerHTML = error
        ? `<span>Não consegui ler os dados agora.</span> <button type="button" class="pj-link" data-recarregar>Tentar de novo</button>${tecnico(esc(error.message || String(error)) + (error.code ? ` (${esc(error.code)})` : ''))}`
        : `<span>Ainda não há dado publicado.</span> O sistema mostra as contas assim que a primeira publicação chegar.${tecnico('A tabela <code>projetos_estado</code> está vazia; o Action <code>projetos-painel</code> a escreve a cada push na main.')}`;
      return;
    }
    $('#aviso').hidden = true; $('#aviso').textContent = '';
    dados = ajustarDias(data.dados); lidoEm = Date.now();
    faltam.clear(); (data.pesadas || []).forEach((k) => faltam.add(k));
    preencherContas();
    desenhar();
    if (o.manual) sis.toast('Dados atualizados');
  }

  // ── entrada (16/11/2026, I33 · I43): a porta inteira é o sis.entrada, a mesma do Caixa (rótulos, mostrar a senha, erro em
  // português); entrar lê os dados e, na volta do Google (?code=&state=), conecta a agenda
  // a volta do Google (?code= ou ?error=) é a única entrada que baixa a Agenda antes de ela ser aberta
  sis.entrada(sb, { aoEntrar: () => carregar().then(() => { if (QS.get('code') || QS.get('error')) return comPartes(() => agVoltaGoogle()); }) });
  // I37.4: as tabelas (sis.tabela) decidem tabela ou lista na hora do desenho; cruzar os 760 px redesenha
  try { matchMedia('(max-width: 760px)').addEventListener('change', () => { if (dados) desenhar(); }); } catch (e) {}

  document.addEventListener('DOMContentLoaded', () => {
    sis.seg($('#f-seg'), (b) => { soAtivas = b.id === 'f-ativas'; desenhar(); });
    $('#f-conta').addEventListener('change', (ev) => { conta = ev.target.value; if (conta) soAtivas = false; desenhar(); });
    sis.seg($('#f-dono'), (b) => { dono = b.dataset.dono; desenhar(); });
    // I14.2: o texto filtra enquanto se digita, sem redesenhar a tela; Esc limpa (e, vazio, sai do campo)
    $('#f-texto').addEventListener('input', (ev) => { textos[aba] = ev.target.value; aplicarTexto(); });
    $('#f-texto').addEventListener('keydown', (ev) => { if (ev.key !== 'Escape') return; ev.preventDefault(); if (ev.target.value) { ev.target.value = ''; textos[aba] = ''; aplicarTexto(); } else ev.target.blur(); });
    $('#f-chip').addEventListener('click', limparFiltros);
    // 11/11/2026: as teclas 1 a 5 saíram (D7); o teclado navega por Tab na barra lateral e pela busca (Ctrl+K)
    document.addEventListener('click', (ev) => { const c = ev.target.closest('.arquivos code'); if (c && !c.dataset.copiando) { c.dataset.copiando = '1'; copiar(c.textContent, c).finally(() => setTimeout(() => { delete c.dataset.copiando; }, 1600)); } });   // I40.g
    // I39: o clique que cai numa função de outra parte (ainda não baixada) baixa a parte e se repete (comPartes)
    document.addEventListener('click', (ev) => comPartes(() => cliqueGeral(ev)));
    function cliqueGeral(ev) {
      const l = ev.target.closest('button[data-dec][data-letra]');
      if (l && !l.disabled) { escolher(l.dataset.dec, l.dataset.letra); return; }
      const ab = ev.target.closest('button[data-abrir-dec]');
      if (ab) { abrirDecisao(ab.dataset.abrirDec); return; }
      const da = ev.target.closest('button[data-dec-abre]');
      if (da && !da.disabled) { alternarDec(da); return; }
      const af = ev.target.closest('[data-abrir-ficha]');
      if (af) { ev.preventDefault(); abrirFicha(af.dataset.abrirFicha); return; }
      const fc = ev.target.closest('[data-filtrar-conta]');
      // o link segue para a tela dele; se ela já é a aberta, o hash não muda e o desenho é aqui (I40.a)
      if (fc) { conta = fc.dataset.filtrarConta; soAtivas = false; const s = $('#f-conta'); if (s) s.value = conta; const dest = apelido((fc.getAttribute('href') || '').replace(/^.*#/, '')); if (!dest || dest === aba) { ev.preventDefault(); desenhar(); } return; }
      const cc2 = ev.target.closest('button[data-copiar-caminho]');
      if (cc2) { copiar(cc2.dataset.copiarCaminho, cc2); return; }
      const ed = ev.target.closest('button[data-envio-desfazer]');
      if (ed) { ed.disabled = true; Promise.resolve(sb.rpc('desfazer_envio_entregavel', { p_id: Number(ed.dataset.envioDesfazer) })).catch((x) => ({ error: x })).then(async (r) => { if (r && r.error) sis.toast('Não desfez: ' + motivoErro(r.error) + '. O pedido de envio segue.', { ms: 7000 }); await carregarEnvios(); desenhar(); if (r && !r.error) sis.toast('Desfeito'); }); return; }
      const en = ev.target.closest('button[data-enviar]');
      if (en && !en.disabled) { enviarTexto(en.dataset.enviar); return; }
      const u = ev.target.closest('button[data-desfazer]');
      if (u) { desfazer(u.dataset.desfazer); return; }
      // I07: um toque na linha — Feito, +1 dia, +7 dias — grava direto; ⋯ abre o formulário de antes no lugar; a data e a fase se clicam
      const ja = ev.target.closest('button[data-acao-ja]');
      if (ja && !ja.disabled) { const v = ja.dataset.acaoJa; registrarDireto(ja.dataset.chave, v === 'feito' ? 'feito' : 'nova_data', v === 'd1' ? sis.soma(hoje(), 1) : v === 'd7' ? sis.soma(hoje(), 7) : null); return; }
      const mais = ev.target.closest('button[data-acao-mais]');
      if (mais) { const k = mais.dataset.acaoMais; aberto = aberto === k ? null : k; atualizarLinhas(k); if (aberto) { const f = [...document.querySelectorAll('.acao-form')].find((x) => x.dataset.chave === k); if (f) f.querySelector('.acao-nota').focus(); } return; }
      const rep = ev.target.closest('button[data-acao-repetir]');
      if (rep) { repetirAcao(rep.dataset.acaoRepetir); return; }
      const dt = ev.target.closest('button[data-data-chave]');
      if (dt) { abrirData(dt); return; }
      const fv = ev.target.closest('[data-fase-valor]');
      if (fv && faseAberta) { const { k, atual } = faseAberta, v = fv.dataset.faseValor; fecharFase(true); if (v !== atual) registrarDireto(k, 'fase', v); return; }
      const fc2 = ev.target.closest('button[data-fase-chave]');
      if (fc2 && !fc2.disabled) { abrirFase(fc2); return; }
      if (faseAberta && !ev.target.closest('.pj-fase-menu')) fecharFase();
      const ac = ev.target.closest('.acao-form button[data-acao]');
      if (ac) { const form = ac.closest('.acao-form'); registrarAcao(form.dataset.chave, ac.dataset.acao, form); return; }
      const d = ev.target.closest('button[data-desfazer-acao]');
      if (d) { d.disabled = true; desfazerAcao(d.dataset.desfazerAcao).then((ok) => { if (!ok && document.contains(d)) d.disabled = false; }); return; }
      // Com você (I02, I10)
      const cd = ev.target.closest('button[data-cv-dec]');
      if (cd) { const id = cd.dataset.cvDec; decAbertaFila[id] = !decAbertaFila[id]; atualizarLinhas('dec|' + id); if (decAbertaFila[id]) verDecisao(id, false); return; }
      const cr = ev.target.closest('button[data-cv-respondi]');
      if (cr) { marcarRespondido(cr.dataset.cvRespondi); return; }
      const cdo = ev.target.closest('button[data-cv-desocultar]');
      if (cdo) { const k = cdo.dataset.cvDesocultar; delete ocultos[k]; gravarOcultos(); atualizarLinhas(k); sis.toast('Desfeito'); return; }
      const cn = ev.target.closest('button[data-cv-copiar-nome]');
      if (cn) { copiar(cn.dataset.cvCopiarNome, cn); return; }
      const ce = ev.target.closest('[data-cv-ent]');
      if (ce) { conta = ce.dataset.cvEnt; soAtivas = false; const s2 = $('#f-conta'); if (s2) s2.value = conta; return; }   // o link segue para #entregaveis
      if (ev.target.closest('button[data-cv-seq]')) { abrirSequencia(); return; }
      const agh = ev.target.closest('[data-ag-hoje]');
      if (agh && !ev.target.closest('a, button')) { location.hash = 'agenda'; return; }
      const tx = ev.target.closest('[data-txt]');
      if (tx && !ev.target.closest('a, button, input, select, textarea')) { alternarTexto(tx); return; }
      const me = ev.target.closest('button[data-msg-enviar]');
      if (me && !me.disabled) { escolherMensagem(me.dataset.msgEnviar, 'enviar'); return; }
      // descartar pede confirmação (3.9): o primeiro clique arma o botão de perigo, o segundo grava; a gravação é a de antes
      const md = ev.target.closest('button[data-msg-descartar]');
      if (md && !md.disabled) {
        if (md.dataset.armado) { escolherMensagem(md.dataset.msgDescartar, 'descartar'); return; }
        md.dataset.armado = '1'; md.classList.replace('secundario', 'perigo'); md.textContent = 'Confirmar descarte';
        clearTimeout(md._t); md._t = setTimeout(() => { delete md.dataset.armado; md.classList.replace('perigo', 'secundario'); md.textContent = 'Descartar'; }, 5000);
        return;
      }
      const mu = ev.target.closest('button[data-msg-desfazer]');
      if (mu) { desfazerMensagem(mu.dataset.msgDesfazer); return; }
      // I26: o lote pede o segundo clique; a que falhou volta para envio ou se copia
      const ml = ev.target.closest('button[data-msg-lote]');
      if (ml && !ml.disabled) { if (ml.dataset.armado) { desarmar(ml); enviarLote(); } else armar(ml, `Confirmar: enviar ${mensagens.filter((m) => m.estado === 'aguardando' && !(msgEscolhas[m.id] && !msgEscolhas[m.id].processado_em) && semCampo(m)).length}`, ml.dataset.volta); return; }
      const mr = ev.target.closest('button[data-msg-repetir]');
      if (mr && !mr.disabled) { repetirMensagem(mr); return; }
      const mc = ev.target.closest('button[data-msg-copiar]');
      if (mc) { const m = mensagens.find((x) => x.id === mc.dataset.msgCopiar); if (m) copiar(m.texto || '', mc); return; }
      // I17 · I18: tentar de novo (a decisão que não gravou; a leitura que falhou)
      const dr = ev.target.closest('button[data-dec-repetir]');
      if (dr) { const er = errosDec[dr.dataset.decRepetir]; if (er && er.letra) escolher(dr.dataset.decRepetir, er.letra); return; }
      if (ev.target.closest('[data-recarregar]')) { carregar({ manual: true }); return; }
      // lote 6: filtro de texto (I14), Projetos em tabela (I13), tipo de prazo (I23), etapa do início (I27), prazo novo (I30)
      if (ev.target.closest('[data-limpar-texto]')) { textos[aba] = ''; $('#f-texto').value = ''; aplicarTexto(); $('#f-texto').focus(); return; }
      const tc = ev.target.closest('.pj-tab-host tbody tr, .pj-tab-host .sis-lista-t > li.sis-item');
      if (tc && !ev.target.closest('th')) { const b = tc.querySelector('[data-tab-conta]'); if (b) { tabAberta = b.dataset.tabConta; depois = () => rolarAte(document.querySelector('.pj-tab-aberto')); desenhar(); return; } }
      if (ev.target.closest('[data-tab-fechar]')) { tabAberta = null; desenhar(); return; }
      const tp = ev.target.closest('button[data-tipo-prazo]');
      if (tp) { const k = tp.dataset.tipoPrazo; if (tiposPrazo.has(k)) tiposPrazo.delete(k); else tiposPrazo.add(k); desenhar(); return; }
      const np = ev.target.closest('[data-novo-prazo]');
      if (np) { abrirNovoPrazo(np.dataset.novoPrazo); return; }
      const ns = ev.target.closest('button[data-np-salvar]');
      if (ns && !ns.disabled) { salvarNovoPrazo(ns.closest('.pj-np')); return; }
      if (ev.target.closest('button[data-np-cancelar]')) { novoPrazo = null; desenhar(); return; }
    }
    // I19.5: "Atualizar" no menu da conta (a tecla R faz o mesmo)
    $('#atualizar') && $('#atualizar').addEventListener('click', () => carregar({ manual: true }));
    // teclado: o texto que abre (Enter, espaço), o menu da fase (setas, Esc)
    document.addEventListener('keydown', (ev) => {
      const tx = ev.target.closest && ev.target.closest('[data-txt]');
      if (tx && ev.target === tx && (ev.key === 'Enter' || ev.key === ' ')) { ev.preventDefault(); alternarTexto(tx); return; }
      if (ev.key === 'Enter' && ev.target.matches && ev.target.matches('.pj-np input.np-oque')) { ev.preventDefault(); salvarNovoPrazo(ev.target.closest('.pj-np')); return; }
      if (ev.key === 'Escape' && ev.target.closest && ev.target.closest('.pj-np')) { ev.preventDefault(); novoPrazo = null; desenhar(); return; }
      if (!faseAberta) return;
      if (ev.key === 'Escape') { ev.preventDefault(); fecharFase(true); return; }
      if (ev.key === 'ArrowDown' || ev.key === 'ArrowUp') {
        const bs = [...faseAberta.m.querySelectorAll('button')], i = bs.indexOf(document.activeElement);
        ev.preventDefault(); bs[(i + (ev.key === 'ArrowDown' ? 1 : -1) + bs.length) % bs.length].focus();
      }
    });
    document.addEventListener('input', (ev) => { if (ev.target.matches('textarea[data-msg-campo]')) msgRascunho[ev.target.dataset.msgCampo] = ev.target.value; });
    document.addEventListener('change', (ev) => { if (ev.target.matches('select[data-msg-num]')) msgNum[ev.target.dataset.msgNum] = ev.target.value; });
    document.addEventListener('input', (ev) => { if (ev.target.matches('.ajuste')) rascunhos[ev.target.dataset.dec] = ev.target.value; });
    document.addEventListener('keydown', (ev) => {
      if (!ev.target.matches || ev.key !== 'Enter' || !(ev.ctrlKey || ev.metaKey)) return;
      if (ev.target.matches('textarea.ajuste')) { ev.preventDefault(); enviarTexto(ev.target.dataset.dec); return; }
      // I26.2: Ctrl+Enter no campo da mensagem envia (com o que estiver escrito nele)
      if (ev.target.matches('textarea[data-msg-campo]')) { ev.preventDefault(); escolherMensagem(ev.target.dataset.msgCampo, 'enviar'); }
    });
    // I17.1: Decisões pelo teclado — com o cartão em foco (ou o primeiro pendente): a letra escolhe, O abre "Outra resposta",
    // L abre "Ver de onde veio", J e K andam entre os cartões, Z desfaz a última (quando o aviso já saiu da tela)
    document.addEventListener('keydown', (ev) => {
      if (aba !== 'decisoes' || ev.defaultPrevented || ev.ctrlKey || ev.metaKey || ev.altKey || ev.key.length !== 1) return;
      if (!ev.target || (ev.target.closest && ev.target.closest('input, textarea, select, [contenteditable="true"]')) || document.querySelector('dialog[open]') || $('#painel').hidden) return;
      const k = ev.key.toUpperCase();
      const cards = [...document.querySelectorAll('#conteudo article.pj-dec[data-dec]')];
      if (k === 'Z') { if (ultimaDec && escolhas[ultimaDec] && !escolhas[ultimaDec].propagado_em) { ev.preventDefault(); desfazer(ultimaDec); } return; }
      if (!cards.length) return;
      const atual = (ev.target.closest && ev.target.closest('#conteudo article.pj-dec[data-dec]')) || cards[0];
      const op = atual.querySelector(`button.op[data-letra="${CSS.escape(k)}"]`);
      if (op) { ev.preventDefault(); if (!op.disabled) escolher(atual.dataset.dec, k); return; }
      if (k === 'J' || k === 'K') {
        ev.preventDefault();
        const dentro = ev.target.closest && ev.target.closest('#conteudo article.pj-dec[data-dec]');
        const i = cards.indexOf(atual), j = !dentro ? 0 : Math.max(0, Math.min(cards.length - 1, i + (k === 'J' ? 1 : -1)));
        focarDecisao(cards[j].dataset.dec);
        return;
      }
      if (k === 'O' || k === 'L') {
        const b = atual.querySelector(`button[data-dec-abre="${k === 'O' ? 'outra' : 'lastro'}"]`);
        if (b && !b.disabled) { ev.preventDefault(); if (b.getAttribute('aria-expanded') !== 'true' || k === 'L') alternarDec(b); if (k === 'O') atual.querySelector('textarea.ajuste')?.focus(); else if (b.getAttribute('aria-expanded') === 'true') document.getElementById('dl-' + atual.dataset.dec)?.scrollIntoView({ block: 'nearest' }); }
      }
    });
    // I34: R atualiza, F vai ao filtro da tela; a folha "?" lista também o que esta página tem de próprio
    if (sis.atalho) {
      sis.atalho('r', 'atualiza os dados agora', () => carregar({ manual: true }));
      sis.atalho('f', 'vai ao filtro da tela (texto; sem ele, a conta)', () => {
        const f = document.querySelector('[data-sis-filtros]'); if (!f || f.hidden) { sis.toast('Esta tela não tem filtro.'); return; }
        const tx = $('#f-texto'); if (tx && !tx.hidden) { tx.focus(); tx.select(); return; }
        const s = $('#f-conta'); if (s && !s.hidden) { s.focus(); try { if (s.showPicker) s.showPicker(); } catch (e) {} }
      });
      sis.atalhosSecao('Decisões', [['A B C…', 'escolhem a opção do cartão em foco (ou do primeiro)'], ['O', 'abre “Outra resposta”'], ['L', 'abre “Ver de onde veio”'], ['J K', 'próximo e anterior cartão'], ['Z', 'desfaz a última resposta'], ['Ctrl Enter', 'no campo de outra resposta, envia']]);
      sis.atalhosSecao('Com você · resolver em sequência', [['Enter', 'a ação principal do item'], ['A B C…', 'escolhem, quando o item é decisão'], ['S', 'pula'], ['Z', 'desfaz o último'], ['Esc', 'fecha']]);
      sis.atalhosSecao('Mensagens', [['Ctrl Enter', 'no campo, envia a mensagem']]);
      sis.atalhosSecao('Agenda', [['← →', 'semana anterior e próxima'], ['Alt ← →', 'com o evento em foco, move um dia'], ['Enter', 'abre o evento em foco'], ['Enter · Esc', 'na linha de evento novo, cria e cancela']]);
      // I34 · I29: N abre a busca já com "nota "; escreve-se a conta, Enter abre o campo, Enter grava
      sis.atalho('n', 'nota rápida: abre a busca com “nota ”; escreva a conta e dê Enter', () => sis.abrirBusca('nota '));
      sis.atalhosSecao('Busca · fazer', [['nota conta', '“nota con” oferece Nota para a conta…; Enter abre o campo, Enter grava'], ['novo evento', 'abre o evento novo de hoje na Agenda'], ['novo entregável', 'abre o rascunho em Entregáveis'], ['sequência', 'resolve a fila em sequência'], ['Esc', 'no campo da nota, volta à lista']]);
      sis.atalhosSecao('Comercial e Leads', [['arrastar', 'leva o cartão do funil a outra etapa'], ['Alt ← →', 'com o cartão em foco, muda a etapa'], ['Enter', 'no cartão, abre a ficha; no próximo passo, grava'], ['Esc', 'no próximo passo, desiste']]);
      sis.atalhosSecao('Listas', [['Enter · espaço', 'abre e fecha o texto cortado em duas linhas'], ['↑ ↓ · Esc', 'no menu da fase da conta'], ['F', 'filtra a tela pelo texto; Esc limpa'], ['Enter', 'no "o quê" do prazo novo, cria o prazo']]);
    }
    // I19.4: escolha esperando a VPS — a cada 30 s lê só o que tem pendência e só redesenha se algo mudou
    const fotoPend = () => { try { return JSON.stringify([escolhas, escolhasOk, acoes, acoesOk, mensagens, msgEscolhas, msgOk, envios, enviosOk, rascEnt, rascOk, aba === 'leads' ? [leads, leadsOk] : 0]); } catch (e) { return String(Math.random()); } };
    setInterval(async () => {
      if (document.visibilityState !== 'visible' || $('#painel').hidden || carregando || !dados) return;
      const ler = [];
      if (Object.values(escolhas).some((e) => !e.propagado_em)) ler.push(carregarEscolhas);
      if (acoes.some((a) => !a.aplicado_em && !a.erro)) ler.push(carregarAcoes);
      if (aba === 'mensagens' || Object.values(msgEscolhas).some((e) => !e.processado_em)) ler.push(carregarMensagens);
      if (envios.some((x) => x.estado === 'pedido' || x.estado === 'na_fila')) ler.push(carregarEnvios);
      if (rascEnt.some((x) => !x.aplicado_em && !x.erro)) ler.push(carregarRascunhos);
      if (aba === 'leads') ler.push(carregarLeads);
      if (!ler.length) return;
      if (aberto || novoAberto || (document.activeElement && document.activeElement.matches('.ajuste, textarea, select, input'))) return;
      if (document.querySelector('dialog[open]')) return;
      const antes = fotoPend();
      await Promise.all(ler.map((f) => Promise.resolve(f()).catch(() => {})));
      // 17/11/2026 (A09): na tela Leads o "há 4 min" do cartão anda mesmo sem dado novo (leadsMin: o minuto do último desenho)
      if (fotoPend() !== antes || (aba === 'leads' && Math.floor(Date.now() / 6e4) !== leadsMin)) desenhar();
    }, 30000);
    // I19.2: a volta de aba só relê se a última leitura tem mais de 60 s; o indicador anda sozinho a cada minuto
    document.addEventListener('visibilitychange', () => { if (document.visibilityState === 'visible' && !$('#painel').hidden && Date.now() - ultimaLeitura > 60000) carregar(); });
    setInterval(() => { if (!lendo && dados) pintarSinc(); }, 60000);
  });
