// Painel Caixa — o `dash` que o tipo Dashboard do claude.ai dava à página, reescrito para rodar fora dele.
// A página (artefato/index.html) chama dash.data, dash.onData, dash.params, dash.setParams e dash.setLink; é só isso
// que existe aqui. Os dados vêm da função public.painel_dados() do Supabase, que roda as oito consultas
// (supabase/004-painel-dados.sql). 11/11/2026: saiu dash.colors (oito hex, o azul): as cores dos gráficos são os
// tokens --chart-1 e --chart-2 do sistema.css (DECISAO-UI.md F1); saiu dash.loader (só servia dentro do claude.ai).
(() => {
  const DATASETS = ['kpis', 'projecao', 'resumo_projecao', 'semanas', 'contas_resumo', 'lancamentos', 'dre_mensal', 'categorias'];
  const PARAMS = { escopo: 'todas' }; // dash/params do artefato
  const estado = Object.fromEntries(DATASETS.map((id) => [id, { status: 'loading', data: [], message: '' }]));
  const ouvintes = [];
  let params = { ...PARAMS };
  try { const p = JSON.parse(localStorage.getItem('caixa.params') || 'null'); if (p) params = { ...params, ...p }; } catch (e) {}

  const avisar = () => ouvintes.forEach((fn) => { try { fn(); } catch (e) { console.error(e); } });

  window.dash = {
    data(id) {
      const s = estado[id] || { status: 'missing', data: [], message: '' };
      const columns = s.data[0] ? Object.keys(s.data[0]) : [];
      return { status: s.status, data: s.data, rows: s.data, columns, message: s.message, refreshing: false, meta: [] };
    },
    onData(fn) { ouvintes.push(fn); try { fn(); } catch (e) { console.error(e); } },
    params: () => ({ ...params }),
    setParams(p) { params = { ...params, ...p }; try { localStorage.setItem('caixa.params', JSON.stringify(params)); } catch (e) {} avisar(); },
    resetParams() { params = { ...PARAMS }; try { localStorage.removeItem('caixa.params'); } catch (e) {} avisar(); },
    setLink(nome) { history.replaceState(null, '', '#' + nome); },
    refresh() { carregar(); },
    cruzado: () => cruz,   // F6: o estado do Projetos e a fila de mensagens, para os contadores cruzados e a busca
    // I44 · I45 (16/11/2026): "Paguei", "Recebi" e "Classificar" gravam em public.painel_acoes (alvo financeiro, 023-acao-financeiro.sql)
    // pela mesma registrar_acao do Projetos; a VPS leva ao .md. acoes() = as do Caixa (null se a leitura falhou)
    rpc: (nome, args) => sb.rpc(nome, args),
    acoes: () => acoesFin,
    lerAcoes: () => lerAcoes().then(() => { avisar(); return acoesFin; }),
  };
  let acoesFin = [];
  let cruz = { lido: false, projetos: null, mensagens: null };

  let largura = window.innerWidth, t;
  window.addEventListener('resize', () => { clearTimeout(t); t = setTimeout(() => { if (window.innerWidth !== largura) { largura = window.innerWidth; avisar(); } }, 120); });

  // ── Supabase: entrada e dados ─────────────────────────────
  const cfg = window.PAINEL_CONFIG;
  const sb = window.supabase.createClient(cfg.supabaseUrl, cfg.supabaseKey, { auth: { persistSession: true, detectSessionInUrl: true } });
  const $ = (s) => document.querySelector(s);
  let carregando = false;

  // I21 · I39 (16/11/2026): do estado do Projetos o Caixa lê só o que a barra lateral e a busca usam (contas, decisões,
  // comercial e o resumo das chaves pesadas, `parcial`), por caminho no JSON; payload sem `parcial` lê o documento inteiro
  async function lerProjetos() {
    const r = await sb.from('projetos_estado').select('contas:dados->contas, decisoes:dados->decisoes, comercial:dados->comercial, parcial:dados->parcial').eq('id', 1).maybeSingle().then((x) => x, () => ({ error: true }));
    if (r.error || !r.data) return null;
    const pc = r.data.parcial;
    if (pc && Array.isArray(pc.pesadas)) return { contas: r.data.contas, decisoes: r.data.decisoes, comercial: r.data.comercial, entregaveis: pc.entregaveis, despachante: pc.despachante, gasto_api: pc.gasto_api, seguranca: pc.seguranca };
    const t = await sb.from('projetos_estado').select('dados').eq('id', 1).maybeSingle().then((x) => x, () => ({ error: true }));
    return t.error || !t.data ? null : t.data.dados;
  }
  async function lerAcoes() {
    const r = await sb.from('painel_acoes').select('id, alvo, ref, acao, valor, nota, criado_em, aplicado_em, erro').eq('alvo', 'financeiro')
      .order('id', { ascending: false }).limit(200).then((x) => x, () => ({ error: true }));
    acoesFin = r.error ? null : r.data || [];
  }
  async function carregar() {
    if (carregando) return;
    carregando = true;
    // as mesmas leituras que o Projetos faz (mesma sessão, mesma RLS); a que falhar fica null e o contador some (F6)
    const [{ data, error }, pj, mf] = await Promise.all([
      sb.rpc('painel_dados'),
      lerProjetos(),
      sb.from('mensagens_fila').select('id, estado').order('criado', { ascending: false }).limit(200).then((r) => r, () => ({ error: true })),
      lerAcoes(),
    ]);
    cruz = { lido: true, projetos: pj, mensagens: mf.error ? null : mf.data || [] };
    carregando = false;
    DATASETS.forEach((id) => {
      estado[id] = error ? { status: 'error', data: [], message: error.message } : { status: 'ok', data: (data && data[id]) || [], message: '' };
    });
    if (error) console.error(error);
    avisar();
  }

  // a porta de entrada (e-mail + senha, ou link; senha nova; sair) é a do sistema.js, a mesma das duas páginas (I33, 16/11/2026);
  // aqui fica só o que é do Caixa: ao entrar, desenha com o painel visível (os gráficos medem a largura) e lê os dados
  sis.entrada(sb, {
    aoEntrar() { avisar(); carregar(); },
    aoSair() { DATASETS.forEach((id) => { estado[id] = { status: 'loading', data: [], message: '' }; }); cruz = { lido: false, projetos: null, mensagens: null }; acoesFin = []; },
  });
  document.addEventListener('visibilitychange', () => { if (document.visibilityState === 'visible' && !$('#painel').hidden) carregar(); });
})();
