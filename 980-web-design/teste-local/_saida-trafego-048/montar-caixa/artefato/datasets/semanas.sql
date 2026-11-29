with h as (select (now() at time zone 'America/Sao_Paulo')::date as hoje),
m as (select (dados->'caixa_conferido'->>'data')::date as cxd from public.financas_meta where id = 1),
r as (select x->>'contraparte' as cp, (x->>'multa')::numeric as multa, (x->>'juros_am')::numeric as jam
       from public.financas_meta, jsonb_array_elements(coalesce(dados->'encargos', '[]'::jsonb)) as x where id = 1),
ce as (select c.*,
         case when c.tipo = 'pagar' and c.vencimento < h.hoje then h.hoje - c.vencimento else 0 end as dias_atraso,
         case when c.tipo = 'pagar' and c.vencimento < h.hoje then round(c.valor * coalesce(r.multa, 0), 2) else 0 end as multa,
         case when c.tipo = 'pagar' and c.vencimento < h.hoje then round(c.valor * coalesce(r.jam, 0) / 30 * (h.hoje - c.vencimento), 2) else 0 end as juros,
         case when c.tipo = 'pagar' and c.vencimento < h.hoje and c.limite >= h.hoje
              then round(c.valor * coalesce(r.multa, 0), 2) + round(c.valor * coalesce(r.jam, 0) / 30 * (c.limite - c.vencimento), 2) end as encargos_no_prazo
       from public.financas_contas c cross join h left join r on r.cp = c.contraparte),
x as (
  select date_trunc('week', l.data)::date as semana, l.conta,
         case when l.sentido = 'entrada' then l.valor else 0 end as entrou, case when l.sentido = 'saida' then l.valor else 0 end as saiu,
         0::numeric as entra_previsto, 0::numeric as sai_previsto
  from public.financas_lancamentos l, m where l.conta <> 'conciliar' and l.meio = 'conta' and l.data > m.cxd
  union all
  select date_trunc('week', greatest(c.vencimento, h.hoje))::date, c.conta, 0, 0,
         case when c.tipo = 'receber' and c.vencimento >= h.hoje then c.valor else 0 end, case when c.tipo = 'pagar' then c.valor + c.multa + c.juros else 0 end
  from ce c, h where c.vencimento is not null and c.vencimento <= h.hoje + 30 and c.conta <> 'conciliar'
)
select semana::text as semana, coalesce(conta, 'todas') as escopo, sum(entrou)::float8 as entrou, sum(saiu)::float8 as saiu,
       sum(entra_previsto)::float8 as entra_previsto, sum(sai_previsto)::float8 as sai_previsto
from x group by grouping sets ((semana, conta), (semana)) order by semana, escopo