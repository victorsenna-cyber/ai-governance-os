-- =====================================================================
-- 0001_base.sql · Fabricaxé Pré-Moldados · modelo inicial do banco
-- Estruturado pela Continuum AI Systems em 25/10/2026.
--
-- Regras que este arquivo materializa (70-sistema/README.md §4):
--   * empresa e pessoa física separadas por ENTIDADE; cada conta pertence a uma
--   * dinheiro que cruza PF <-> PJ fica marcado (natureza)
--   * linha restrita só aparece para o dono
--   * o painel e a IA só LEEM: nenhuma política de escrita para usuário logado;
--     quem escreve é o servidor, com a chave de serviço (que ignora RLS)
--
-- Papéis (gravados em auth.users.app_metadata.papel, só pelo servidor):
--   dono · gestao · financeiro · vendas · operacao · leitura_ia
-- =====================================================================

create schema if not exists nucleo;
create schema if not exists fin;
create schema if not exists ops;
create schema if not exists com;

-- ---------------------------------------------------------------------
-- Papel do usuário logado
-- ---------------------------------------------------------------------
create or replace function nucleo.papel() returns text
language sql stable as $$
  select coalesce(auth.jwt() -> 'app_metadata' ->> 'papel', 'nenhum')
$$;

create or replace function nucleo.eh_dono() returns boolean
language sql stable as $$ select nucleo.papel() = 'dono' $$;

-- ---------------------------------------------------------------------
-- NÚCLEO: entidades e pessoas
-- ---------------------------------------------------------------------
create table nucleo.entidade (
  id        smallint generated always as identity primary key,
  nome      text not null unique,
  tipo      text not null check (tipo in ('PJ', 'PF')),
  documento text,                               -- CNPJ ou CPF
  ativa     boolean not null default true,
  restrita  boolean not null default false      -- só o dono vê
);

create table nucleo.pessoa (
  id              uuid primary key default gen_random_uuid(),
  nome            text not null,
  funcao          text,
  area            text check (area in ('direcao','gestao','vendas','financeiro',
                                       'producao','logistica','patio','outro')),
  whatsapp        text,                          -- formato +55DDDNUMERO
  recebe_tarefas  boolean not null default false,
  recebe_alertas  boolean not null default false,
  user_id         uuid references auth.users (id),
  ativa           boolean not null default true
);

-- ---------------------------------------------------------------------
-- FIN: contas, categorias, lançamentos (realizado), títulos (a pagar/receber)
-- ---------------------------------------------------------------------
create table fin.conta (
  id          smallint generated always as identity primary key,
  entidade_id smallint not null references nucleo.entidade (id),
  banco       text not null,                     -- Santander, Banco do Brasil, Sicredi, Bradesco, caixa físico…
  apelido     text not null unique,              -- ex.: "Santander conta 7"
  tipo        text not null check (tipo in ('corrente','poupanca','caixa','cartao','aplicacao')),
  codigo_erp  text,                              -- número da conta no ERP
  identificador_ofx text unique,                 -- agência/conta como vem no OFX
  ativa       boolean not null default true
);

create table fin.categoria (
  id        smallint generated always as identity primary key,
  nome      text not null unique,
  grupo_dre text not null check (grupo_dre in (
              'receita_bruta','deducao','custo_producao','despesa_operacional',
              'despesa_administrativa','despesa_financeira','receita_financeira',
              'imposto_lucro','fora_dre')),
  escopo    text not null check (escopo in ('PJ','PF','ambos'))
);

-- contraparte (trecho do texto do extrato ou nome) -> categoria
create table fin.regra_categoria (
  id           smallint generated always as identity primary key,
  contem       text not null,                    -- casa com ILIKE '%contem%'
  categoria_id smallint not null references fin.categoria (id),
  entidade_id  smallint references nucleo.entidade (id),  -- nulo = vale para todas
  prioridade   smallint not null default 100
);

create table fin.titulo (
  id           bigint generated always as identity primary key,
  entidade_id  smallint not null references nucleo.entidade (id),
  sentido      text not null check (sentido in ('receber','pagar')),
  contraparte  text not null,
  documento    text,                             -- nº da nota ou do boleto no ERP
  emissao      date,
  vencimento   date not null,
  valor        numeric(14,2) not null check (valor > 0),
  valor_pago   numeric(14,2) not null default 0 check (valor_pago >= 0),
  status       text not null default 'aberto'
               check (status in ('aberto','parcial','pago','renegociado','cancelado')),
  categoria_id smallint references fin.categoria (id),
  origem       text not null,                    -- erp_html · erp_api · manual
  origem_ref   text,
  restrito     boolean not null default false,
  atualizado_em timestamptz not null default now(),
  unique (origem, origem_ref)
);

create table fin.lancamento (
  id           bigint generated always as identity primary key,
  conta_id     smallint not null references fin.conta (id),
  data         date not null,
  valor        numeric(14,2) not null,           -- positivo entra, negativo sai
  descricao    text,
  contraparte  text,
  categoria_id smallint references fin.categoria (id),
  natureza     text not null default 'operacional' check (natureza in (
                 'operacional','transferencia_interna','retirada_pf','aporte_pf',
                 'emprestimo_tomado','emprestimo_pago')),
  titulo_id    bigint references fin.titulo (id),
  origem       text not null,                    -- ofx · erp_html · email · manual
  origem_ref   text,                             -- FITID do OFX, id do e-mail…
  restrito     boolean not null default false,
  conciliado   boolean not null default false,   -- tem baixa correspondente no ERP
  criado_em    timestamptz not null default now(),
  unique (origem, origem_ref)
);
create index on fin.lancamento (conta_id, data);
create index on fin.titulo (entidade_id, sentido, status, vencimento);

-- ---------------------------------------------------------------------
-- COM: clientes, vendas (cópia do ERP), oportunidades (cópia do CRM)
-- ---------------------------------------------------------------------
create table com.cliente (
  id          bigint generated always as identity primary key,
  nome        text not null,
  documento   text,
  cidade      text,
  telefone    text,
  codigo_erp  text unique,
  id_crm      text unique
);

create table com.venda (
  id          bigint generated always as identity primary key,
  cliente_id  bigint references com.cliente (id),
  data        date not null,
  produto     text,
  quantidade  numeric(12,2),
  valor       numeric(14,2) not null,
  documento   text,                              -- nº da nota
  origem      text not null,
  origem_ref  text,
  unique (origem, origem_ref)
);

create table com.oportunidade (
  id            bigint generated always as identity primary key,
  id_crm        text not null unique,
  cliente_id    bigint references com.cliente (id),
  titulo        text,
  estagio       text not null,                   -- orcamento · enviado · negociacao · pedido · producao · entregue · perdido
  valor         numeric(14,2),
  probabilidade numeric(3,2) check (probabilidade between 0 and 1),
  previsao      date,
  atualizado_em timestamptz not null default now()
);

-- ---------------------------------------------------------------------
-- OPS: entregas, tarefas, mensagens, fila de envio, alertas, ingestão
-- ---------------------------------------------------------------------
create table ops.entrega (
  id            bigint generated always as identity primary key,
  cliente       text not null,
  produto       text,
  quantidade    numeric(12,2),
  data_prevista date,
  data_saida    date,
  status        text not null default 'a_entregar'
                check (status in ('a_entregar','saiu','entregue','retirada_pendente','cancelada')),
  contato       text,
  localizacao   text,
  origem        text not null default 'planilha',
  origem_ref    text,                            -- aba + linha
  atualizado_em timestamptz not null default now(),
  unique (origem, origem_ref)
);

create table ops.tarefa (
  id         bigint generated always as identity primary key,
  pessoa_id  uuid not null references nucleo.pessoa (id),
  titulo     text not null,
  prazo      timestamptz,
  status     text not null default 'aberta' check (status in ('aberta','enviada','feita','cancelada')),
  origem     text not null,                      -- R3 · R8 · donox · manual
  criada_em  timestamptz not null default now(),
  feita_em   timestamptz
);

create table ops.mensagem_recebida (
  id          bigint generated always as identity primary key,
  canal       text not null check (canal in ('email','whatsapp')),
  caixa       text not null,                     -- endereço de e-mail ou número que recebeu
  conversa    text,                              -- assunto ou grupo
  remetente   text,
  recebida_em timestamptz not null,
  texto       text,
  anexos      jsonb not null default '[]',
  classe      text,                              -- preenchida na triagem
  triado      boolean not null default false,
  restrito    boolean not null default true,
  origem_ref  text not null,
  unique (canal, origem_ref)
);

create table ops.fila_envio (
  id               bigint generated always as identity primary key,
  canal            text not null default 'whatsapp' check (canal in ('whatsapp','email')),
  pessoa_id        uuid references nucleo.pessoa (id),
  destino          text not null,
  tipo             text not null check (tipo in ('tarefa','alerta_equipe','alerta_dono','brief')),
  texto            text not null,
  agendado_para    timestamptz not null default now(),
  exige_aprovacao  boolean not null default false,
  status           text not null default 'pendente'
                   check (status in ('pendente','aprovado','enviado','erro','cancelado')),
  criado_por       text not null,                -- R3 · R4 · R5 · R8
  tentativas       smallint not null default 0,
  enviado_em       timestamptz,
  erro             text
);
create index on ops.fila_envio (status, agendado_para);

create table ops.alerta_regra (
  codigo    text primary key,
  descricao text not null,
  publico   text not null check (publico in ('equipe','dono')),
  ativa     boolean not null default false
);

create table ops.ingestao (
  id           bigint generated always as identity primary key,
  rotina       text not null,                    -- R1 … R8
  fonte        text not null,
  arquivo      text,
  iniciada_em  timestamptz not null default now(),
  lidas        integer,
  novas        integer,
  status       text not null check (status in ('ok','erro')),
  erro         text,
  cursor       text                              -- UID do IMAP, data da última linha…
);

-- ---------------------------------------------------------------------
-- VISÕES (security_invoker: respeitam o RLS de quem consulta)
-- ---------------------------------------------------------------------
create view fin.v_saldo_conta with (security_invoker = true) as
select c.id as conta_id, c.apelido, c.banco, e.id as entidade_id, e.nome as entidade, e.tipo,
       coalesce(sum(l.valor), 0) as saldo, max(l.data) as ultimo_lancamento
from fin.conta c
join nucleo.entidade e on e.id = c.entidade_id
left join fin.lancamento l on l.conta_id = c.id
group by c.id, c.apelido, c.banco, e.id, e.nome, e.tipo;

-- Fluxo de caixa: saldo atual + títulos em aberto por semana, 13 semanas, por entidade
create view fin.v_fluxo_13_semanas with (security_invoker = true) as
with semanas as (
  select e.id as entidade_id, e.nome as entidade,
         (date_trunc('week', current_date) + (n || ' weeks')::interval)::date as semana
  from nucleo.entidade e, generate_series(0, 12) n
  where e.ativa
),
saldo as (
  select entidade_id, sum(saldo) as saldo_hoje from fin.v_saldo_conta group by entidade_id
),
mov as (
  select entidade_id,
         greatest(date_trunc('week', vencimento), date_trunc('week', current_date))::date as semana,
         sum(case when sentido = 'receber' then valor - valor_pago else 0 end) as entradas,
         sum(case when sentido = 'pagar'   then valor - valor_pago else 0 end) as saidas
  from fin.titulo
  where status in ('aberto','parcial')
  group by 1, 2
)
select s.entidade_id, s.entidade, s.semana,
       coalesce(m.entradas, 0) as entradas_previstas,
       coalesce(m.saidas, 0)   as saidas_previstas,
       coalesce(sd.saldo_hoje, 0)
         + sum(coalesce(m.entradas, 0) - coalesce(m.saidas, 0))
             over (partition by s.entidade_id order by s.semana) as saldo_projetado
from semanas s
left join mov m   on m.entidade_id = s.entidade_id and m.semana = s.semana
left join saldo sd on sd.entidade_id = s.entidade_id;
-- Obs.: título vencido e não pago entra na semana atual (é o que ainda falta entrar ou sair).

create view fin.v_receber_aging with (security_invoker = true) as
select t.id, t.entidade_id, t.contraparte, t.documento, t.vencimento,
       t.valor - t.valor_pago as em_aberto,
       greatest(current_date - t.vencimento, 0) as dias_atraso,
       case when current_date <= t.vencimento then 'a vencer'
            when current_date - t.vencimento <= 15 then '1-15'
            when current_date - t.vencimento <= 30 then '16-30'
            when current_date - t.vencimento <= 60 then '31-60'
            else '60+' end as faixa
from fin.titulo t
where t.sentido = 'receber' and t.status in ('aberto','parcial');

create view fin.v_pagar_30d with (security_invoker = true) as
select t.id, t.entidade_id, t.contraparte, t.documento, t.vencimento,
       t.valor - t.valor_pago as em_aberto, t.vencimento < current_date as vencido
from fin.titulo t
where t.sentido = 'pagar' and t.status in ('aberto','parcial')
  and t.vencimento <= current_date + 30;

-- DRE gerencial, regime de caixa, só PJ. Não é a DRE contábil.
create view fin.v_dre_mensal with (security_invoker = true) as
select e.id as entidade_id, e.nome as entidade,
       date_trunc('month', l.data)::date as mes,
       coalesce(cat.grupo_dre, 'sem_categoria') as grupo,
       sum(l.valor) as valor
from fin.lancamento l
join fin.conta c on c.id = l.conta_id
join nucleo.entidade e on e.id = c.entidade_id
left join fin.categoria cat on cat.id = l.categoria_id
where e.tipo = 'PJ' and l.natureza = 'operacional'
group by 1, 2, 3, 4;

-- O dinheiro que cruza pessoa física <-> empresa, por mês
create view fin.v_cruzamento_pf_pj with (security_invoker = true) as
select date_trunc('month', l.data)::date as mes, e.nome as entidade, l.natureza,
       sum(l.valor) as valor, count(*) as lancamentos
from fin.lancamento l
join fin.conta c on c.id = l.conta_id
join nucleo.entidade e on e.id = c.entidade_id
where l.natureza in ('retirada_pf','aporte_pf')
group by 1, 2, 3;

-- Recompra: última compra e intervalo médio por cliente
create view com.v_recompra with (security_invoker = true) as
with por_cliente as (
  select cliente_id, data,
         data - lag(data) over (partition by cliente_id order by data) as intervalo
  from (select distinct cliente_id, data from com.venda where cliente_id is not null) d
)
select c.id as cliente_id, c.nome, c.telefone,
       max(p.data) as ultima_compra,
       count(*) as compras,
       round(avg(p.intervalo))::int as intervalo_medio_dias,
       max(p.data) + round(avg(p.intervalo))::int as proxima_esperada
from por_cliente p
join com.cliente c on c.id = p.cliente_id
group by c.id, c.nome, c.telefone;

-- Forecast do mês: pipeline ponderado do CRM (faixa calculada na R8)
create view com.v_forecast_mes with (security_invoker = true) as
select date_trunc('month', coalesce(previsao, current_date))::date as mes,
       count(*) as oportunidades,
       sum(valor) as pipeline,
       sum(valor * coalesce(probabilidade, 0)) as ponderado
from com.oportunidade
where estagio not in ('entregue','perdido')
group by 1;

-- ---------------------------------------------------------------------
-- RLS: quem vê o quê
-- ---------------------------------------------------------------------
create or replace function fin.pode_ver(p_entidade smallint, p_restrito boolean)
returns boolean language sql stable security definer set search_path = '' as $$
  select case
    when nucleo.eh_dono() then true
    when p_restrito then false
    when nucleo.papel() not in ('gestao','financeiro','leitura_ia') then false
    else exists (select 1 from nucleo.entidade e
                 where e.id = p_entidade and e.tipo = 'PJ' and not e.restrita)
  end
$$;

alter table nucleo.entidade         enable row level security;
alter table nucleo.pessoa           enable row level security;
alter table fin.conta               enable row level security;
alter table fin.categoria           enable row level security;
alter table fin.regra_categoria     enable row level security;
alter table fin.titulo              enable row level security;
alter table fin.lancamento          enable row level security;
alter table com.cliente             enable row level security;
alter table com.venda               enable row level security;
alter table com.oportunidade        enable row level security;
alter table ops.entrega             enable row level security;
alter table ops.tarefa              enable row level security;
alter table ops.mensagem_recebida   enable row level security;
alter table ops.fila_envio          enable row level security;
alter table ops.alerta_regra        enable row level security;
alter table ops.ingestao            enable row level security;

create policy ver on nucleo.entidade for select
  using (nucleo.eh_dono() or (tipo = 'PJ' and not restrita));
create policy ver on nucleo.pessoa for select
  using (nucleo.papel() <> 'nenhum');
create policy ver on fin.conta for select
  using (fin.pode_ver(entidade_id, false));
create policy ver on fin.categoria for select
  using (nucleo.papel() <> 'nenhum');
create policy ver on fin.regra_categoria for select
  using (nucleo.papel() in ('dono','financeiro'));
create policy ver on fin.titulo for select
  using (fin.pode_ver(entidade_id, restrito));
create policy ver on fin.lancamento for select
  using (fin.pode_ver((select c.entidade_id from fin.conta c where c.id = conta_id), restrito));
create policy ver on com.cliente for select
  using (nucleo.papel() in ('dono','gestao','vendas','financeiro','leitura_ia'));
create policy ver on com.venda for select
  using (nucleo.papel() in ('dono','gestao','vendas','financeiro','leitura_ia'));
create policy ver on com.oportunidade for select
  using (nucleo.papel() in ('dono','gestao','vendas','leitura_ia'));
create policy ver on ops.entrega for select
  using (nucleo.papel() <> 'nenhum');
create policy ver on ops.tarefa for select
  using (nucleo.papel() in ('dono','gestao','leitura_ia')
         or pessoa_id in (select p.id from nucleo.pessoa p where p.user_id = auth.uid()));
create policy ver on ops.mensagem_recebida for select
  using (nucleo.eh_dono() or (not restrito and nucleo.papel() = 'leitura_ia'));
create policy ver on ops.fila_envio for select
  using (nucleo.papel() in ('dono','leitura_ia'));
create policy ver on ops.alerta_regra for select
  using (nucleo.papel() in ('dono','gestao'));
create policy ver on ops.ingestao for select
  using (nucleo.papel() in ('dono','leitura_ia'));

-- Nenhuma política de insert/update/delete: usuário logado não escreve.
-- O servidor escreve com a chave de serviço. A IA da nuvem, que precisa
-- marcar triagem e pôr mensagem na fila, usa funções próprias (0002).

-- Acesso pela API (os schemas também precisam estar em "Exposed schemas")
grant usage on schema nucleo, fin, ops, com to authenticated;
grant select on all tables in schema nucleo, fin, ops, com to authenticated;

-- ---------------------------------------------------------------------
-- Escrita do servidor: troca atômica das entregas pela planilha (R6)
-- A planilha é a fonte; o banco guarda a cópia inteira da última leitura.
-- ---------------------------------------------------------------------
create or replace function ops.substituir_entregas(linhas jsonb)
returns integer language plpgsql security definer set search_path = '' as $$
declare n integer;
begin
  delete from ops.entrega where origem = 'planilha';
  insert into ops.entrega (cliente, produto, quantidade, data_prevista, data_saida,
                           status, contato, localizacao, origem, origem_ref)
  select x.cliente, x.produto, x.quantidade, x.data_prevista, x.data_saida,
         coalesce(x.status, 'a_entregar'), x.contato, x.localizacao, 'planilha', x.origem_ref
  from jsonb_to_recordset(linhas) as x(cliente text, produto text, quantidade numeric,
       data_prevista date, data_saida date, status text, contato text,
       localizacao text, origem_ref text);
  get diagnostics n = row_count;
  return n;
end $$;
revoke all on function ops.substituir_entregas(jsonb) from public;
-- Só o servidor (service_role) chama. No Supabase:
--   grant execute on function ops.substituir_entregas(jsonb) to service_role;

-- ---------------------------------------------------------------------
-- Dados iniciais
-- ---------------------------------------------------------------------
insert into nucleo.entidade (nome, tipo, ativa, restrita) values
  ('Fabricaxé Pré-Moldados', 'PJ', true,  false),
  ('Donox (pessoa física)', 'PF', true,  true),
  ('Segunda empresa',      'PJ', false, true);   -- desligada até decisão escrita

insert into fin.conta (entidade_id, banco, apelido, tipo) values
  (1, 'Santander',       'Santander conta 7', 'corrente'),
  (1, 'Banco do Brasil', 'BB Fabricaxé',        'corrente'),
  (1, 'Sicredi',         'Sicredi Fabricaxé',   'corrente'),
  (1, 'Bradesco',        'Bradesco Fabricaxé',  'corrente'),
  (1, 'caixa físico',    'Caixa da empresa',  'caixa');
-- Contas da pessoa física: A CONFIRMAR com o Donox.

insert into fin.categoria (nome, grupo_dre, escopo) values
  ('Venda de produtos',              'receita_bruta',          'PJ'),
  ('Frete cobrado do cliente',       'receita_bruta',          'PJ'),
  ('Impostos sobre a venda',         'deducao',                'PJ'),
  ('Cimento',                        'custo_producao',         'PJ'),
  ('Ferro e aço',                    'custo_producao',         'PJ'),
  ('Areia e brita',                  'custo_producao',         'PJ'),
  ('Folha da produção',              'custo_producao',         'PJ'),
  ('Diesel',                         'despesa_operacional',    'PJ'),
  ('Manutenção de frota',            'despesa_operacional',    'PJ'),
  ('Frete pago',                     'despesa_operacional',    'PJ'),
  ('Folha administrativa',           'despesa_administrativa', 'PJ'),
  ('Contador, sistemas e ferramentas','despesa_administrativa','PJ'),
  ('Juros e tarifas bancárias',      'despesa_financeira',     'ambos'),
  ('Rendimento de aplicação',        'receita_financeira',     'ambos'),
  ('IRPJ e CSLL',                    'imposto_lucro',          'PJ'),
  ('Empréstimo (principal)',         'fora_dre',               'ambos'),
  ('Moradia',                        'fora_dre',               'PF'),
  ('Alimentação',                    'fora_dre',               'PF'),
  ('Saúde',                          'fora_dre',               'PF'),
  ('Transporte pessoal',             'fora_dre',               'PF'),
  ('Lazer e outros pessoais',        'fora_dre',               'PF');
-- O plano de contas é inicial: conferir com o contador antes de a DRE valer (fase 2).

insert into ops.alerta_regra (codigo, descricao, publico) values
  ('entrega_atrasada',           'entrega com data passada e sem baixa',                 'equipe'),
  ('entrega_amanha_sem_contato', 'entrega amanhã sem telefone ou localização',           'equipe'),
  ('pagar_amanha',               'conta a pagar vence amanhã e está aberta',             'equipe'),
  ('boleto_sem_remessa',         'nota a prazo sem boleto em 2 dias',                    'equipe'),
  ('baixa_parada',               'lançamento no banco sem baixa no ERP há mais de 3 dias','equipe'),
  ('retirada_pendente',          'saldo a retirar há mais de 15 dias',                   'equipe'),
  ('caixa_negativo_7d',          'fluxo projetado negativo nos próximos 7 dias',         'dono'),
  ('recebivel_vencido_grande',   'recebível grande vencido há mais de 3 dias',           'dono'),
  ('pagamento_grande_amanha',    'pagamento grande vence amanhã',                        'dono'),
  ('email_suspeito',             'e-mail que pede ação ou de remetente estranho',        'dono'),
  ('rotina_falhou',              'rotina com erro duas vezes seguidas',                  'dono'),
  ('alerta_equipe_3_dias',       'alerta da equipe no 3º dia',                           'dono');
-- Todas nascem desligadas (ativa = false). Liga-se uma a uma, na fase 1.
