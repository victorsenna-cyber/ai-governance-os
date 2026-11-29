// Continuum-Analytics · Tráfego. As leituras usam a sessão e o RLS do painel,
// com o mesmo papel de leitura de Leads.
function montarTrafego(host, { sb, hoje, faltaNoBanco, naoLigado }) {
  const { esc, brl, cab, chip, kpi, soma } = sis;
  const CONTA_CONTINUUM = '777739433738233';
  const PAGINA = 500;
  const inteiro = new Intl.NumberFormat('pt-BR');
  const percentual = new Intl.NumberFormat('pt-BR', { style: 'percent', maximumFractionDigits: 2 });
  const hora = new Intl.DateTimeFormat('pt-BR', { hour: '2-digit', minute: '2-digit', timeZone: 'America/Sao_Paulo' });
  const conversa = { nome: 'Conversas iniciadas', custo: 'Custo por conversa', campo: 'conversas' };
  const visita = { nome: 'Visitas ao perfil', custo: 'Custo por visita', campo: 'resultados' };
  const status = {
    ACTIVE: ['Ativo', 'ok'], PAUSED: ['Pausado'], CAMPAIGN_PAUSED: ['Campanha pausada'],
    ADSET_PAUSED: ['Conjunto pausado'], ARCHIVED: ['Arquivado'], DELETED: ['Excluído'],
    PENDING_REVIEW: ['Em análise'], IN_PROCESS: ['Em processamento'], WITH_ISSUES: ['Com pendências', 'warn'],
    DISAPPROVED: ['Reprovado', 'warn'], PENDING_BILLING_INFO: ['Pagamento pendente', 'warn'],
    PREAPPROVED: ['Pré-aprovado'],
  };
  const campos = ['gasto', 'impressoes', 'cliques_link', 'conversas', 'seguidores', 'visitas_perfil', 'resultados'];
  const zerar = () => Object.fromEntries(campos.map((campo) => [campo, 0]));
  const acumular = (total, linha) => {
    campos.forEach((campo) => { total[campo] += Number(linha[campo]) || 0; });
    return total;
  };
  const agrupar = (linhas, chave) => {
    const grupos = new Map();
    for (const linha of linhas) {
      const id = linha[chave];
      if (!grupos.has(id)) grupos.set(id, zerar());
      acumular(grupos.get(id), linha);
    }
    return grupos;
  };
  const dividir = (a, b) => b ? a / b : null;
  const dinheiro = (n) => brl(n, 2);
  const contagem = (n) => inteiro.format(n);
  const porcentagem = (n) => n == null ? '—' : percentual.format(n);
  const dataCurta = (dia) => dia.slice(8, 10) + '/' + dia.slice(5, 7);

  let contas = [], conta = CONTA_CONTINUUM, campanha = '', periodo = '7';
  let entidades = [], diario = [], ultima = null, sucesso = null;
  let carregando = true, erro = null, leitura = 0, observador;
  const ordens = { anuncio: { campo: 'gasto', direcao: -1 }, conjunto: { campo: 'gasto', direcao: -1 } };

  async function ler(consulta) {
    const { data, error } = await consulta;
    if (error) throw error;
    return data;
  }

  async function paginar(consulta) {
    const linhas = [];
    for (let inicio = 0; ; inicio += PAGINA) {
      const lote = await ler(consulta().range(inicio, inicio + PAGINA - 1));
      linhas.push(...lote);
      if (lote.length < PAGINA) return linhas;
    }
  }

  async function listarContas() {
    const ids = [];
    for (;;) {
      let consulta = sb.from('trafego_entidades').select('conta_id').order('conta_id').limit(1);
      if (ids.length) consulta = consulta.gt('conta_id', ids.at(-1));
      const [linha] = await ler(consulta);
      if (!linha) break;
      ids.push(linha.conta_id);
    }
    return Promise.all(ids.map(async (id) => {
      const linha = await ler(sb.from('trafego_diario').select('conta_nome').eq('conta_id', id)
        .order('dia', { ascending: false }).limit(1).maybeSingle());
      return { id, nome: linha?.conta_nome || (id === CONTA_CONTINUUM ? 'Continuum' : id) };
    }));
  }

  async function carregarTrafego(listar = false) {
    const vez = ++leitura;
    const foco = host.contains(document.activeElement) ? document.activeElement.id : '';
    carregando = true;
    erro = null;
    renderizar(foco);
    try {
      if (listar) {
        const lista = await listarContas();
        if (vez !== leitura) return;
        contas = lista;
        if (!contas.some(({ id }) => id === conta)) {
          conta = contas.some(({ id }) => id === CONTA_CONTINUUM) ? CONTA_CONTINUUM : (contas[0]?.id || CONTA_CONTINUUM);
          campanha = '';
        }
      }
      const coletas = () => sb.from('trafego_coletas').select('inicio,fim,ok,erro').eq('conta_id', conta)
        .order('inicio', { ascending: false }).order('id', { ascending: false }).limit(1);
      const dados = await Promise.all([
        paginar(() => sb.from('trafego_entidades').select('nivel,entidade_id,entidade_nome,campanha_id,status_efetivo,miniatura_url')
          .eq('conta_id', conta).order('nivel').order('entidade_id')),
        paginar(() => sb.from('trafego_diario').select('nivel,entidade_id,entidade_nome,campanha_id,campanha_nome,dia,' +
          'gasto,impressoes,cliques_link,resultado_tipo,resultados,conversas,seguidores,visitas_perfil')
          .eq('conta_id', conta).order('dia').order('nivel').order('entidade_id')),
        ler(coletas().maybeSingle()),
        ler(coletas().eq('ok', true).maybeSingle()),
      ]);
      if (vez === leitura) [entidades, diario, ultima, sucesso] = dados;
    } catch (falha) {
      if (vez === leitura) erro = falha;
    } finally {
      if (vez === leitura) {
        carregando = false;
        renderizar(foco);
      }
    }
  }

  function indicador(linhasCampanha) {
    // Na visão de todas as campanhas, Conversas é a unidade comum.
    const tipo = campanha ? linhasCampanha.findLast((linha) => linha.resultado_tipo)?.resultado_tipo : '';
    if (!tipo || tipo.endsWith('messaging_conversation_started_7d')) return conversa;
    if (tipo.endsWith('profile_visit_view')) return visita;
    if (/(?:^|[._])(?:follow|follows|ig_follow)$/.test(tipo)) {
      return { nome: 'Seguidores', custo: 'Custo por seguidor', campo: 'resultados' };
    }
    return { nome: 'Resultados', custo: 'Custo por resultado', campo: 'resultados' };
  }

  function cartoes(total, resultado) {
    const n = total[resultado.campo];
    const valores = [
      { rot: 'Gasto', valor: dinheiro(total.gasto) },
      { rot: resultado.nome, valor: contagem(n) },
      { rot: resultado.custo, valor: dinheiro(dividir(total.gasto, n)), sub: n < 10 ? `n = ${contagem(n)} · sem veredito` : '' },
      { rot: 'CPM', valor: dinheiro(dividir(total.gasto * 1000, total.impressoes)) },
      { rot: 'CTR de link', valor: porcentagem(dividir(total.cliques_link, total.impressoes)) },
    ];
    if (resultado !== visita) valores.push({ rot: 'Visitas ao perfil', valor: contagem(total.visitas_perfil) });
    if (resultado.nome !== 'Seguidores') valores.push({ rot: 'Seguidores', valor: contagem(total.seguidores) });
    return `<div class="trafego-kpis">${valores.map((item) => kpi({ ...item, k: false })).join('')}</div>`;
  }

  function miniatura(url) {
    // URLs de criativo vêm da Meta. A bancada inclui uma miniatura PNG embutida.
    if (!url || !/^(?:https:\/\/|data:image\/png;base64,)/i.test(url)) return '<span class="trafego-mini" aria-hidden="true">—</span>';
    return `<img class="trafego-mini" src="${esc(url)}" alt="" width="40" height="40" loading="lazy" referrerpolicy="no-referrer">`;
  }

  function tabela(nivel, linhas, gastos, resultado, indice) {
    const nome = nivel === 'anuncio' ? 'Anúncio' : 'Conjunto';
    const registros = [...agrupar(linhas, 'entidade_id')].map(([id, total]) => {
      const linha = indice.get(id);
      return { ...total, nome: linha.entidade_nome || id, status: status[linha.status_efetivo] || ['—'],
        miniatura: linha.miniatura_url, participacao: dividir(total.gasto, gastos.get(linha.campanha_id)?.gasto),
        resultado: total[resultado.campo], ctr: dividir(total.cliques_link, total.impressoes),
        cpm: dividir(total.gasto * 1000, total.impressoes), custo: dividir(total.gasto, total[resultado.campo]) };
    });
    const colunas = [
      ['nome', nome, (r) => `<span class="trafego-identidade">${miniatura(r.miniatura)}<span><b>${esc(r.nome)}</b>
        ${r.gasto > 0 && r.resultado === 0 ? '<small>sem resultado</small>' : ''}</span></span>`],
      ['status', 'Status', (r) => chip(r.status[0], r.status[1])],
      ['gasto', 'Gasto', (r) => `${dinheiro(r.gasto)}${r.participacao == null ? '' : `<small class="trafego-parte"> · ${porcentagem(r.participacao)}</small>`}`],
      ['impressoes', 'Impressões', (r) => contagem(r.impressoes)],
      ['ctr', 'CTR de link', (r) => porcentagem(r.ctr)],
      ['cpm', 'CPM', (r) => dinheiro(r.cpm)],
      ['resultado', resultado === conversa ? 'Conversas' : resultado.nome, (r) => contagem(r.resultado)],
      ['custo', resultado.custo, (r) => dinheiro(r.custo)],
      ['seguidores', 'Seguidores', (r) => contagem(r.seguidores)],
    ];
    const { campo, direcao } = ordens[nivel];
    const valor = (r) => campo === 'status' ? r.status[0] : r[campo];
    registros.sort((a, b) => {
      const x = valor(a), y = valor(b);
      if (x == null || y == null) return Number(x == null) - Number(y == null);
      const diferenca = typeof x === 'string' ? x.localeCompare(y, 'pt-BR') : x - y;
      return direcao * diferenca || a.nome.localeCompare(b.nome, 'pt-BR');
    });
    if (!registros.length) return '<p class="vazio">Sem dados no período.</p>';
    const idOrdem = `trafego-ordem-${nivel}`;
    return `<label class="trafego-ordem" for="${idOrdem}">Ordenar por
      <select class="sis-pill" id="${idOrdem}" data-trafego-ordem="${nivel}">
      ${colunas.flatMap(([chave, rotulo]) => [-1, 1].map((dir) => `<option value="${chave}:${dir}"${campo === chave && direcao === dir ? ' selected' : ''}>${rotulo} · ${dir < 0 ? 'decrescente' : 'crescente'}</option>`)).join('')}
      </select></label>
      <div class="trafego-tabela"><table class="sis-table" role="table" aria-label="Por ${nome.toLowerCase()}">
      <thead role="rowgroup"><tr role="row">${colunas.map(([chave, rotulo]) => `<th scope="col" role="columnheader"${chave === campo ? ` aria-sort="${direcao < 0 ? 'descending' : 'ascending'}"` : ''}>
        <button id="${idOrdem}-${chave}" type="button" data-trafego-coluna="${nivel}:${chave}">${rotulo}${chave === campo ? ` <span aria-hidden="true">${direcao < 0 ? '↓' : '↑'}</span>` : ''}</button></th>`).join('')}</tr></thead>
      <tbody role="rowgroup">${registros.map((r) => `<tr role="row">${colunas.map(([chave, rotulo, formatar], i) => `<td role="cell"${i > 1 ? ' class="n"' : ''}>
        ${i > 0 ? `<span class="trafego-cel-rotulo" aria-hidden="true">${rotulo}</span>` : ''}<span>${formatar(r)}</span></td>`).join('')}</tr>`).join('')}</tbody></table></div>`;
  }

  function grafico(pontos, resultado) {
    const quadro = host.querySelector('.trafego-grafico');
    const svg = quadro.querySelector('svg');
    const dica = quadro.querySelector('output');
    const maxGasto = Math.max(1, ...pontos.map((p) => p.gasto));
    const maxResultado = Math.max(1, ...pontos.map((p) => p[resultado.campo]));
    const topoGasto = Math.ceil(maxGasto / 4) * 4;
    const topoResultado = Math.ceil(maxResultado / 4) * 4;
    const compactar = new Intl.NumberFormat('pt-BR', { notation: 'compact', maximumFractionDigits: 1 });
    const margem = 50, topo = 18, base = 172, altura = 199;
    let largura, passo, x, yResultado, indice = -1;
    const mostrar = (i) => {
      indice = i;
      const p = pontos[i];
      const cursor = svg.querySelector('.trafego-ponto-ativo');
      cursor.setAttribute('cx', x(i));
      cursor.setAttribute('cy', yResultado(p));
      cursor.removeAttribute('visibility');
      dica.textContent = `${dataCurta(p.dia)} · ${dinheiro(p.gasto)} · ${resultado.nome}: ${contagem(p[resultado.campo])}`;
    };
    const limpar = () => {
      indice = -1;
      svg.querySelector('.trafego-ponto-ativo')?.setAttribute('visibility', 'hidden');
      dica.textContent = '';
    };
    function desenharGrafico() {
      largura = Math.max(1, Math.round(quadro.clientWidth));
      const fim = largura - margem;
      passo = (fim - margem) / pontos.length;
      x = (i) => margem + passo * (i + .5);
      const y = (v, max) => base - v / max * (base - topo);
      yResultado = (p) => y(p[resultado.campo], topoResultado);
      const barra = Math.min(28, passo * .72);
      const ultimo = pontos.at(-1), ultimoX = x(pontos.length - 1), ultimoY = yResultado(ultimo);
      const intervalo = Math.max(1, Math.ceil(pontos.length / Math.max(2, Math.floor((fim - margem) / 53))));
      svg.setAttribute('viewBox', `0 0 ${largura} ${altura}`);
      svg.innerHTML = [4, 3, 2, 1, 0].map((nivel) => {
        const yy = y(nivel, 4);
        return `<path class="trafego-grade" d="M${margem} ${yy}H${fim}"/>
          <text x="${margem - 5}" y="${yy}" text-anchor="end" dominant-baseline="middle">R$ ${compactar.format(topoGasto * nivel / 4)}</text>
          <text x="${fim + 5}" y="${yy}" dominant-baseline="middle">${compactar.format(topoResultado * nivel / 4)}</text>`;
      }).join('') + pontos.map((p, i) => {
        const yy = y(p.gasto, topoGasto);
        return `<rect class="trafego-barra" x="${x(i) - barra / 2}" y="${yy}" width="${barra}" height="${base - yy}"/>
          ${i % intervalo === 0 && (i === pontos.length - 1 || (pontos.length - 1 - i) * passo >= 38)
            ? `<text x="${x(i)}" y="192" text-anchor="middle">${dataCurta(p.dia)}</text>` : ''}`;
      }).join('') + `<polyline class="trafego-linha" points="${pontos.map((p, i) => `${x(i)},${yResultado(p)}`).join(' ')}"/>
        <circle class="trafego-ponto" cx="${ultimoX}" cy="${ultimoY}" r="3"/>
        <text class="trafego-ultimo" x="${ultimoX - 5}" y="${ultimoY - 6}" text-anchor="end">${contagem(ultimo[resultado.campo])}</text>
        <circle class="trafego-ponto trafego-ponto-ativo" r="5" visibility="hidden"/>
        ${(pontos.length - 1) % intervalo ? `<text x="${ultimoX}" y="192" text-anchor="middle">${dataCurta(ultimo.dia)}</text>` : ''}`;
      if (indice >= 0) mostrar(indice);
    }
    const apontar = (ev) => {
      const origem = svg.getBoundingClientRect().left;
      mostrar(Math.max(0, Math.min(pontos.length - 1, Math.floor((ev.clientX - origem - margem) / passo))));
    };
    svg.addEventListener('pointermove', (ev) => { if (ev.pointerType === 'mouse') apontar(ev); });
    svg.addEventListener('pointerdown', apontar);
    svg.addEventListener('pointerleave', (ev) => { if (ev.pointerType === 'mouse') limpar(); });
    svg.addEventListener('blur', limpar);
    svg.addEventListener('keydown', (ev) => {
      if (ev.key === 'Escape') { limpar(); return; }
      if (!['ArrowLeft', 'ArrowRight', 'Home', 'End'].includes(ev.key)) return;
      ev.preventDefault();
      let i = ev.key === 'End' ? pontos.length - 1 : 0;
      if (ev.key.startsWith('Arrow')) i = indice + (ev.key === 'ArrowLeft' ? -1 : 1);
      mostrar(Math.max(0, Math.min(pontos.length - 1, i)));
    });
    desenharGrafico();
    observador = new ResizeObserver(desenharGrafico);
    observador.observe(quadro);
  }

  function renderizar(foco = '') {
    observador?.disconnect();
    const campanhas = new Map();
    if (!carregando && !erro) {
      diario.forEach((r) => { if (r.campanha_id) campanhas.set(r.campanha_id, r.campanha_nome || r.campanha_id); });
      entidades.forEach((r) => { if (r.nivel === 'campanha') campanhas.set(r.entidade_id, r.entidade_nome || r.entidade_id); });
      if (!campanhas.has(campanha)) campanha = '';
    }
    const campo = (id, nome, options, valor, bloqueado = false) => `<label for="trafego-${id}">${nome}
      <select class="sis-pill" id="trafego-${id}"${bloqueado ? ' disabled' : ''}>${options.map(([k, rotulo]) =>
        `<option value="${esc(k)}"${k === valor ? ' selected' : ''}>${esc(rotulo)}</option>`).join('')}</select></label>`;
    const ts = !carregando && !erro && sucesso?.fim;
    const aviso = !carregando && !erro && ultima?.ok === false
      ? `<p class="trafego-aviso" role="status">A última coleta falhou${ultima.erro ? ` · ${esc(ultima.erro)}` : ''}.</p>` : '';
    const topo = `<section class="sis-card trafego-topo">${cab('Tráfego', ts ? `<span class="sis-card-sub solta">atualizado às ${hora.format(new Date(ts))}</span>` : '')}
      <div class="trafego-filtros">${campo('conta', 'Conta', (contas.length ? contas : [{ id: conta, nome: 'Continuum' }]).map(({ id, nome }) => [id, nome]), conta, !contas.length)}
      ${campo('periodo', 'Período', [['7', '7 dias'], ['14', '14 dias'], ['todos', 'Desde o início']], periodo)}
      ${campo('campanha', 'Campanha', [['', 'Todas as campanhas'], ...campanhas], campanha, !campanhas.size)}</div>${aviso}</section>`;
    const desenhar = (corpo) => {
      host.innerHTML = topo + corpo;
      host.setAttribute('aria-busy', String(carregando));
      if (foco) host.querySelector('#' + CSS.escape(foco))?.focus({ preventScroll: true });
    };
    const estado = (texto) => `<section class="sis-card"><p class="vazio" role="status">${texto}</p></section>`;
    if (carregando) return desenhar(estado('Carregando dados de tráfego…'));
    if (erro) {
      const motivo = faltaNoBanco(erro) ? naoLigado('A tela de Tráfego', '030-trafego.sql', { a: true })
        : 'Não consegui ler os dados de tráfego agora.';
      return desenhar(`<section class="sis-card"><div class="vazio" role="status">${motivo}
        <button type="button" class="pj-link" id="trafego-repetir">Tentar de novo</button></div></section>`);
    }
    if (!diario.length) return desenhar(estado(`Coleta ainda não rodou para esta conta<br>
      <code>python3 coletar_trafego.py --conta ${esc(conta)} --desde AAAA-MM-DD --publicar</code>`));

    const ate = hoje();
    const daCampanha = (r) => !campanha || r.campanha_id === campanha;
    const historico = diario.filter((r) => daCampanha(r) && r.nivel === 'campanha' && r.dia <= ate);
    const de = periodo === 'todos' ? historico[0]?.dia || ate : soma(ate, 1 - Number(periodo));
    const linhas = diario.filter((r) => daCampanha(r) && r.dia >= de && r.dia <= ate);
    const linhasCampanha = historico.filter((r) => r.dia >= de);
    const resultado = indicador(historico);
    const total = linhasCampanha.reduce(acumular, zerar());
    const porDia = agrupar(linhasCampanha, 'dia');
    const gastos = agrupar(linhasCampanha, 'campanha_id');
    const pontos = [];
    for (let dia = de; dia <= ate; dia = soma(dia, 1)) pontos.push({ dia, ...(porDia.get(dia) || zerar()) });
    const indice = (nivel) => new Map([...linhas, ...entidades].filter((r) => r.nivel === nivel).map((r) => [r.entidade_id, r]));
    const porNivel = (nivel) => tabela(nivel, linhas.filter((r) => r.nivel === nivel), gastos, resultado, indice(nivel));
    const aberto = host.querySelector('.trafego-conjuntos')?.open;
    desenhar(cartoes(total, resultado) + (linhas.length ? `
      <section class="sis-card">${cab('Série diária')}
        <div class="trafego-legenda"><span>Gasto</span><span>${resultado.nome}</span></div>
        <div class="trafego-grafico"><svg tabindex="0" aria-label="Série diária. Use as setas para consultar cada dia."></svg>
          <output aria-live="polite"></output></div></section>
      <section class="sis-card">${cab('Por anúncio')}${porNivel('anuncio')}</section>
      <section class="sis-card"><details class="trafego-conjuntos"${aberto ? ' open' : ''}><summary>Por conjunto</summary>${porNivel('conjunto')}</details></section>`
      : estado('Sem dados no período.')));
    if (linhas.length) grafico(pontos, resultado);
  }

  host.addEventListener('change', ({ target }) => {
    if (target.id === 'trafego-conta') {
      conta = target.value;
      campanha = '';
      carregarTrafego();
      return;
    }
    if (target.id === 'trafego-periodo') periodo = target.value;
    if (target.id === 'trafego-campanha') campanha = target.value;
    if (target.dataset.trafegoOrdem) {
      const [campo, direcao] = target.value.split(':');
      ordens[target.dataset.trafegoOrdem] = { campo, direcao: Number(direcao) };
    }
    renderizar(target.id);
  });
  host.addEventListener('click', (ev) => {
    const alvo = ev.target.closest('button');
    if (alvo?.id === 'trafego-repetir') carregarTrafego(true);
    if (!alvo?.dataset.trafegoColuna) return;
    const [nivel, campo] = alvo.dataset.trafegoColuna.split(':');
    const ordem = ordens[nivel];
    const direcao = ordem.campo === campo ? -ordem.direcao : (['nome', 'status'].includes(campo) ? 1 : -1);
    ordens[nivel] = { campo, direcao };
    renderizar(alvo.id);
  });
  host.addEventListener('atualizar-trafego', () => carregarTrafego(true));
  host.addEventListener('fechar-trafego', () => { leitura++; observador?.disconnect(); });
  carregarTrafego(true);
}
