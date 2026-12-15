-- Exploratória antes de modelo (DuckDB). Copiar para sql/ do projeto e adaptar nomes.
-- Parâmetros via variáveis do DuckDB, definidas pelo Python a partir do config:
--   con.execute("SET VARIABLE inicio = ?", [cfg[...]]) ; idem fim, n_minimo
-- Tabela Delta: registrar como view antes (nunca ler os .parquet da pasta):
--   SELECT * FROM delta_scan('<caminho>')  ou  a função do projeto (ex.: registrar_delta)
-- Memória: rodar uma consulta por vez e trazer só o resultado agregado ao Python.

-- 0. Janela fechada: último período completo (não confiar num número fixo)
SELECT periodo, COUNT(DISTINCT dia) AS dias
FROM vendas
GROUP BY periodo
ORDER BY periodo DESC
LIMIT 5;

-- 1. Distribuição por unidade independente (cliente): percentis, não só média
WITH por_cliente AS (
    SELECT cliente_id,
           SUM(valor)                AS gasto,
           COUNT(DISTINCT compra_id) AS compras
    FROM vendas
    WHERE periodo BETWEEN getvariable('inicio') AND getvariable('fim')
    GROUP BY cliente_id
)
SELECT COUNT(*)                                   AS clientes,
       AVG(gasto)                                 AS media,
       quantile_cont(gasto, [0.1, 0.25, 0.5, 0.75, 0.9, 0.99]) AS percentis_gasto,
       quantile_cont(compras, [0.1, 0.5, 0.9])    AS percentis_compras,
       MIN(gasto) AS minimo, MAX(gasto) AS maximo
FROM por_cliente;

-- 2. n por grupo e marca de amostra pequena
SELECT grupo,
       COUNT(DISTINCT cliente_id)                         AS n_clientes,
       SUM(valor)                                         AS valor,
       COUNT(DISTINCT cliente_id) < getvariable('n_minimo') AS amostra_pequena
FROM vendas
WHERE periodo BETWEEN getvariable('inicio') AND getvariable('fim')
GROUP BY grupo
ORDER BY valor DESC;

-- 3. Série no tempo + sazonalidade: fração do valor nas 4 semanas de pico (uniforme em 52 ≈ 7,7%)
WITH semanal AS (
    SELECT categoria, periodo, SUM(valor) AS valor
    FROM vendas
    WHERE periodo BETWEEN getvariable('fim') - 51 AND getvariable('fim')
    GROUP BY categoria, periodo
), ordenado AS (
    SELECT *, row_number() OVER (PARTITION BY categoria ORDER BY valor DESC, periodo) AS pos
    FROM semanal
)
SELECT categoria,
       SUM(valor) FILTER (WHERE pos <= 4) / SUM(valor) AS fracao_pico_4
FROM ordenado
GROUP BY categoria
ORDER BY fracao_pico_4 DESC;

-- 4. Concentração: quanto os top 20% dos clientes respondem do valor
WITH por_cliente AS (
    SELECT cliente_id, SUM(valor) AS gasto
    FROM vendas
    WHERE periodo BETWEEN getvariable('inicio') AND getvariable('fim')
    GROUP BY cliente_id
), ordenado AS (
    SELECT gasto, ntile(5) OVER (ORDER BY gasto DESC) AS quintil FROM por_cliente
)
SELECT quintil, COUNT(*) AS clientes, SUM(gasto) / SUM(SUM(gasto)) OVER () AS fracao_valor
FROM ordenado
GROUP BY quintil
ORDER BY quintil;

-- 5. Relação entre variáveis candidatas (ex.: risco × valor), antes de combiná-las numa ordem
SELECT corr(probabilidade, ln(1 + gasto)) AS corr_prob_log_gasto,
       median(gasto) FILTER (WHERE evento = 1) AS mediana_gasto_com_evento,
       median(gasto) FILTER (WHERE evento = 0) AS mediana_gasto_sem_evento
FROM base_modelo;
