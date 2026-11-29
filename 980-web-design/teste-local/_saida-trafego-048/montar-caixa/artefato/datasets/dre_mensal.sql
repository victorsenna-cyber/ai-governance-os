with l as (select * from public.financas_lancamentos where conta <> 'conciliar')
select coalesce(conta, 'todas') as escopo, to_char(data, 'YYYY-MM') as mes,
  coalesce(sum(valor) filter (where sentido = 'entrada'), 0)::float8 as entradas,
  coalesce(sum(valor) filter (where sentido = 'saida'), 0)::float8 as saidas,
  (coalesce(sum(valor) filter (where sentido = 'entrada'), 0) - coalesce(sum(valor) filter (where sentido = 'saida'), 0))::float8 as resultado,
  case when sum(valor) filter (where sentido = 'entrada') > 0
       then ((sum(valor) filter (where sentido = 'entrada') - coalesce(sum(valor) filter (where sentido = 'saida'), 0)) / sum(valor) filter (where sentido = 'entrada'))::float8 end as margem,
  count(*)::int as lancamentos
from l group by grouping sets ((conta, to_char(data, 'YYYY-MM')), (to_char(data, 'YYYY-MM'))) order by mes, escopo