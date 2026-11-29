-- =====================================================================
-- 0002_acessos.sql · Fabricaxé Pré-Moldados · acesso por nível e setor
-- Continuum AI Systems, 10/11/2026 (D-025).
--
-- O acesso é liberado por um ADMINISTRADOR, por dentro do sistema (tela /acessos):
-- e-mail da pessoa + nível de permissão + setores. O portal grava em
-- auth.users.app_metadata = { "nivel": "...", "setores": ["...", ...] }, com a chave de serviço.
--
-- Níveis:   dono · administrador · gestao · operador · leitura   (nenhum = sem acesso)
-- Setores:  as áreas do repositório (20-areas/); lista do Donox ainda A CONFIRMAR.
--
-- Esta migração NÃO reescreve as políticas da 0001: ela faz nucleo.papel() derivar o papel
-- antigo do nível e dos setores, e as políticas continuam valendo. O filtro fino por setor
-- (cada tabela pelo setor dela) entra na 0003, quando as telas lerem o banco direto.
-- =====================================================================

create table if not exists nucleo.setor (
  codigo text primary key,
  nome   text not null,
  ordem  smallint not null default 0
);
insert into nucleo.setor (codigo, nome, ordem) values
  ('vendas',      'Vendas', 1),
  ('faturamento', 'Faturamento e fiscal', 2),
  ('financeiro',  'Financeiro e administrativo', 3),
  ('producao',    'Produção', 4),
  ('logistica',   'Logística e entregas', 5),
  ('compras',     'Compras e manutenção', 6),
  ('pessoas',     'Pessoas e RH', 7),
  ('juridico',    'Jurídico e conformidade', 8)
on conflict (codigo) do update set nome = excluded.nome, ordem = excluded.ordem;

alter table nucleo.setor enable row level security;
drop policy if exists ver on nucleo.setor;
create policy ver on nucleo.setor for select using (nucleo.papel() <> 'nenhum');

-- Nível e setores do usuário logado
create or replace function nucleo.nivel() returns text
language sql stable as $$
  select coalesce(
    auth.jwt() -> 'app_metadata' ->> 'nivel',
    case when auth.jwt() -> 'app_metadata' ->> 'papel' = 'dono' then 'dono' else 'nenhum' end)
$$;

create or replace function nucleo.setores() returns text[]
language sql stable as $$
  select case
    when nucleo.nivel() in ('dono','administrador') then array(select codigo from nucleo.setor)
    else coalesce(array(select jsonb_array_elements_text(auth.jwt() -> 'app_metadata' -> 'setores')), '{}')
  end
$$;

create or replace function nucleo.tem_setor(p_setor text) returns boolean
language sql stable as $$ select p_setor = any(nucleo.setores()) $$;

-- O papel da 0001, agora derivado. Papel gravado explicitamente (leitura_ia, do servidor) vence.
create or replace function nucleo.papel() returns text
language sql stable as $$
  select case
    when auth.jwt() -> 'app_metadata' ->> 'papel' = 'leitura_ia' then 'leitura_ia'
    when nucleo.nivel() = 'dono' then 'dono'
    when nucleo.nivel() in ('administrador','gestao') then 'gestao'
    when nucleo.nivel() in ('operador','leitura') and nucleo.tem_setor('financeiro') then 'financeiro'
    when nucleo.nivel() in ('operador','leitura') and nucleo.tem_setor('vendas') then 'vendas'
    when nucleo.nivel() in ('operador','leitura') and cardinality(nucleo.setores()) > 0 then 'operacao'
    else 'nenhum'
  end
$$;
-- ⚠️ Limite conhecido até a 0003: "gestao" na 0001 vê financeiro, comercial e operação da
-- empresa inteira. Por isso, até lá, gestão de um setor só vê como gestão de todos no banco.
-- A tela respeita o setor (portal.py); o banco, só a partir da 0003.
