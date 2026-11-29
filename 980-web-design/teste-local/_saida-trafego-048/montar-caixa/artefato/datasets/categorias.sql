select coalesce(conta, 'todas') as escopo, sentido, categoria, sum(valor)::float8 as valor, count(*)::int as lancamentos
from (select conta, sentido, coalesce(nullif(categoria, ''), 'outros') as categoria, valor from public.financas_lancamentos where conta <> 'conciliar') l
group by grouping sets ((conta, sentido, categoria), (sentido, categoria)) order by escopo, sentido, valor desc