-- Comparação justa: padronização direta por faixa de atividade (DuckDB).
-- Uso: o grupo "sinalizado" costuma ser mais ativo que o "demais"; a taxa bruta dos demais fica injusta.
-- A taxa ajustada = taxa dos demais em cada faixa, ponderada pela distribuição dos sinalizados nas faixas.
-- Faixas definidas SÓ com dados até a foto (nada posterior). O intervalo de 95% vem depois (bootstrap pela unidade independente)
-- (bootstrap pela unidade independente, refazendo esta conta inteira em cada repetição).
--
-- Entrada esperada: unidade(cliente_id, grupo IN ('sinalizado','demais'), atividade_ate_foto, evento_depois 0/1)

WITH cortes AS (
    SELECT quantile_cont(atividade_ate_foto, [0.25, 0.5, 0.75]) AS q
    FROM (SELECT DISTINCT cliente_id, atividade_ate_foto FROM unidade)
), faixas AS (
    SELECT u.*,
           CASE WHEN atividade_ate_foto <= q[1] THEN 1      -- empate com o corte fica na faixa de baixo
                WHEN atividade_ate_foto <= q[2] THEN 2
                WHEN atividade_ate_foto <= q[3] THEN 3
                ELSE 4 END AS faixa
    FROM unidade u, cortes
), por_faixa AS (
    SELECT faixa,
           COUNT(*) FILTER (WHERE grupo = 'sinalizado')                      AS n_sinal,
           SUM(evento_depois) FILTER (WHERE grupo = 'sinalizado')            AS ev_sinal,
           COUNT(*) FILTER (WHERE grupo = 'demais')                          AS n_demais,
           SUM(evento_depois) FILTER (WHERE grupo = 'demais')                AS ev_demais
    FROM faixas
    GROUP BY faixa
)
SELECT
    SUM(ev_sinal)  / SUM(n_sinal)                                          AS taxa_sinalizados,
    SUM(ev_demais) / SUM(n_demais)                                         AS taxa_demais_bruta,
    -- nula se alguma faixa com sinalizados não tem "demais" (não inventar a taxa)
    CASE WHEN bool_or(n_sinal > 0 AND n_demais = 0) THEN NULL
         ELSE SUM(n_sinal * (ev_demais / NULLIF(n_demais, 0))) / SUM(n_sinal) END AS taxa_demais_ajustada,
    100 * (taxa_sinalizados - taxa_demais_ajustada)                        AS diferenca_pp,
    SUM(n_sinal)  AS n_sinalizados,
    SUM(n_demais) AS n_demais
FROM por_faixa;
-- Se o projeto proíbe "/" fora das macros de razão, trocar as divisões pela macro do projeto.
