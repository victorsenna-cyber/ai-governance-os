select id, data::text as data, coalesce(hora, '') as hora, conta, sentido, valor::float8 as valor,
  (case when sentido = 'saida' then -valor else valor end)::float8 as valor_assinado,
  coalesce(contraparte, '') as contraparte, coalesce(detalhe, '') as detalhe, coalesce(categoria, '') as categoria, meio, coalesce(unidade, '') as unidade
from public.financas_lancamentos order by data desc, hora desc nulls last