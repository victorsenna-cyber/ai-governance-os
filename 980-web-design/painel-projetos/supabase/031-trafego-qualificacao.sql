begin;

-- Uma linha certificada por anúncio e dia da entrada atribuída no WhatsApp.
-- NULL sinaliza cobertura insuficiente para o campo. Zero é uma contagem verificada.
create table if not exists public.trafego_qualificacao_diaria (
  conta_id text not null,
  anuncio_id text not null,
  dia date not null,
  qualificadas integer check (qualificadas >= 0),
  desqualificadas integer check (desqualificadas >= 0),
  sem_resposta integer check (sem_resposta >= 0),
  primary key (conta_id, dia, anuncio_id)
);

-- Cadastro do K1 após sua entrada real. O fechamento atesta a cobertura do
-- gasto Meta na janela inteira, inclusive dias sem entrega.
create table if not exists public.trafego_onda3 (
  conta_id text primary key,
  campanha_id text not null,
  anuncio_id text not null,
  dia_inicio date not null,
  fechada_em timestamptz check (fechada_em >= ((dia_inicio + 7)::timestamp at time zone 'America/Sao_Paulo')),
  calls_marcadas integer check (calls_marcadas >= 0)
);

alter table public.trafego_qualificacao_diaria enable row level security;
alter table public.trafego_onda3 enable row level security;
revoke all on public.trafego_qualificacao_diaria, public.trafego_onda3 from public, anon, authenticated;
grant select on public.trafego_qualificacao_diaria, public.trafego_onda3 to authenticated;
drop policy if exists trafego_leitura on public.trafego_qualificacao_diaria;
create policy trafego_leitura on public.trafego_qualificacao_diaria
  for select to authenticated using ((select public.financas_pode_ler()));
drop policy if exists trafego_leitura on public.trafego_onda3;
create policy trafego_leitura on public.trafego_onda3
  for select to authenticated using ((select public.financas_pode_ler()));

commit;
