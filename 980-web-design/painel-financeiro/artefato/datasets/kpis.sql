with h as (select (now() at time zone 'America/Sao_Paulo')::date as hoje),
m as (select (dados->'caixa_conferido'->>'valor')::numeric as cx, (dados->'caixa_conferido'->>'data')::date as cxd, atualizado_em, dados->>'commit' as commit from public.financas_meta where id = 1),
e(escopo) as (values ('todas'), ('pessoal'), ('empresa')),
l as (select * from public.financas_lancamentos where conta <> 'conciliar'),
r as (select x->>'contraparte' as cp, (x->>'multa')::numeric as multa, (x->>'juros_am')::numeric as jam
       from public.financas_meta, jsonb_array_elements(coalesce(dados->'encargos', '[]'::jsonb)) as x where id = 1),
ce as (select c.*,
         case when c.tipo = 'pagar' and c.vencimento < h.hoje then h.hoje - c.vencimento else 0 end as dias_atraso,
         case when c.tipo = 'pagar' and c.vencimento < h.hoje then round(c.valor * coalesce(r.multa, 0), 2) else 0 end as multa,
         case when c.tipo = 'pagar' and c.vencimento < h.hoje then round(c.valor * coalesce(r.jam, 0) / 30 * (h.hoje - c.vencimento), 2) else 0 end as juros,
         case when c.tipo = 'pagar' and c.vencimento < h.hoje and c.limite >= h.hoje
              then round(c.valor * coalesce(r.multa, 0), 2) + round(c.valor * coalesce(r.jam, 0) / 30 * (c.limite - c.vencimento), 2) end as encargos_no_prazo
       from public.financas_contas c cross join h left join r on r.cp = c.contraparte),
c as (select * from ce where conta <> 'conciliar'),
f as (select coalesce(sum(case when l.sentido = 'entrada' then l.valor else -l.valor end), 0) as fluxo from l, m where l.data > m.cxd and l.meio = 'conta')
select e.escopo,
  m.cx::float8 as caixa_conferido, m.cxd::text as caixa_conferido_em,
  f.fluxo::float8 as fluxo_desde_conferido, (m.cx + f.fluxo)::float8 as caixa_estimado,
  (h.hoje - m.cxd) as dias_desde_conferido,
  (select coalesce(sum(valor), 0) from c where tipo = 'pagar' and vencimento < h.hoje and (e.escopo = 'todas' or conta = e.escopo))::float8 as vencido,
  (select count(*) from c where tipo = 'pagar' and vencimento < h.hoje and (e.escopo = 'todas' or conta = e.escopo))::int as contas_vencidas,
  (select coalesce(sum(multa + juros), 0) from c where tipo = 'pagar' and vencimento < h.hoje and (e.escopo = 'todas' or conta = e.escopo))::float8 as encargos_vencidos,
  (select coalesce(sum(valor + multa + juros), 0) from c where tipo = 'pagar' and vencimento < h.hoje and (e.escopo = 'todas' or conta = e.escopo))::float8 as vencido_atualizado,
  (select sum(valor + encargos_no_prazo) from c where encargos_no_prazo is not null and (e.escopo = 'todas' or conta = e.escopo))::float8 as acordo_valor,
  (select min(limite) from c where encargos_no_prazo is not null and (e.escopo = 'todas' or conta = e.escopo))::text as acordo_prazo,
  -- 16/11/2026, I32: o texto do acordo é a nota da linha no registro (940-operador/FINANCAS.md §5), não uma frase fixa na página
  (select string_agg(distinct nullif(btrim(nota), ''), ' · ') from c where encargos_no_prazo is not null and (e.escopo = 'todas' or conta = e.escopo)) as acordo_texto,
  -- 16/11/2026, I32: o texto do acordo é a nota da linha no registro (940-operador/FINANCAS.md §5), não uma frase fixa na página
  (select string_agg(distinct nullif(btrim(nota), ''), ' · ') from c where encargos_no_prazo is not null and (e.escopo = 'todas' or conta = e.escopo)) as acordo_texto,
  (select coalesce(sum(valor * coalesce(r.jam, 0) / 30), 0) from c left join r on r.cp = c.contraparte where tipo = 'pagar' and vencimento < h.hoje and (e.escopo = 'todas' or conta = e.escopo))::float8 as juros_por_dia,
  (select coalesce(sum(valor), 0) from c where tipo = 'pagar' and vencimento between h.hoje and h.hoje + 30 and (e.escopo = 'todas' or conta = e.escopo))::float8 as pagar_30d,
  (select coalesce(sum(valor), 0) from c where tipo = 'receber' and (e.escopo = 'todas' or conta = e.escopo))::float8 as receber_total,
  (select coalesce(sum(valor), 0) from c where tipo = 'receber' and vencimento < h.hoje and (e.escopo = 'todas' or conta = e.escopo))::float8 as receber_atrasado,
  (select coalesce(sum(valor), 0) from l where sentido = 'saida' and date_trunc('month', data) = date_trunc('month', h.hoje) and (e.escopo = 'todas' or conta = e.escopo))::float8 as saiu_mes,
  (select coalesce(sum(valor), 0) from l where sentido = 'entrada' and date_trunc('month', data) = date_trunc('month', h.hoje) and (e.escopo = 'todas' or conta = e.escopo))::float8 as entrou_mes,
  (select count(*) from public.financas_lancamentos where conta = 'conciliar')::int as a_conciliar,
  h.hoje::text as hoje, to_char(m.atualizado_em at time zone 'America/Sao_Paulo', 'YYYY-MM-DD"T"HH24:MI') as sincronizado_em, m.commit
from e, h, m, f
order by array_position(array['todas','pessoal','empresa'], e.escopo)