-- Conferência por outro caminho (modelo da skill /limpeza). DuckDB.
-- SQL PRÓPRIO, direto do bruto: não reaproveita o código da limpeza, para não ser circular.
-- Copie para sql/conferencia/limpeza_<tabela>.sql e troque os marcadores:
--   {bruto}      leitura do bruto como texto, ex.: read_csv('data/raw/vendas.csv', all_varchar = true)
--   {limpo}      tabela limpa,     ex.: read_parquet('data/clean/vendas.parquet')
--   {rejeitado}  rejeitados,       ex.: read_parquet('data/clean/_rejected/vendas.parquet')
--   {valor}      coluna de dinheiro (nome original no bruto e nos rejeitados; nome novo na limpa: {valor_novo})
--   {periodo}    coluna de período (semana, mês) — original e novo ({periodo_novo})
-- Delta: leia pelo _delta_log (função do projeto), nunca pelos .parquet da pasta.

-- 1. Linhas: bruto = limpo + rejeitado --------------------------------------
SELECT b.n AS bruto, l.n AS limpo, r.n AS rejeitado, b.n - l.n - r.n AS diferenca   -- esperado 0
FROM (SELECT count(*) AS n FROM {bruto}) b,
     (SELECT count(*) AS n FROM {limpo}) l,
     (SELECT count(*) AS n FROM {rejeitado}) r;

-- 2. Dinheiro: soma do bruto = soma limpa + soma rejeitada ----------------
-- DECIMAL(18,4) dos dois lados; diferença tolerada só a de arredondamento declarada (ex.: US$ 0,01).
SELECT b.s AS bruto, l.s AS limpo, r.s AS rejeitado, b.s - l.s - r.s AS diferenca
FROM (SELECT sum(TRY_CAST(TRIM({valor}) AS DECIMAL(18,4))) AS s FROM {bruto}) b,
     (SELECT sum({valor_novo}) AS s FROM {limpo}) l,
     (SELECT sum(TRY_CAST(TRIM({valor}) AS DECIMAL(18,4))) AS s FROM {rejeitado}) r;

-- 3. Por período: onde a diferença mora, se houver --------------------------
WITH b AS (SELECT TRIM({periodo}) AS p, count(*) AS n, sum(TRY_CAST(TRIM({valor}) AS DECIMAL(18,4))) AS s
           FROM {bruto} GROUP BY 1),
     l AS (SELECT CAST({periodo_novo} AS VARCHAR) AS p, count(*) AS n, sum({valor_novo}) AS s FROM {limpo} GROUP BY 1),
     r AS (SELECT TRIM({periodo}) AS p, count(*) AS n, sum(TRY_CAST(TRIM({valor}) AS DECIMAL(18,4))) AS s
           FROM {rejeitado} GROUP BY 1)
SELECT b.p AS periodo, b.n AS linhas_bruto, coalesce(l.n, 0) + coalesce(r.n, 0) AS linhas_saida,
       b.s AS valor_bruto, coalesce(l.s, 0) + coalesce(r.s, 0) AS valor_saida,
       b.s - coalesce(l.s, 0) - coalesce(r.s, 0) AS diferenca
FROM b LEFT JOIN l USING (p) LEFT JOIN r USING (p)
ORDER BY abs(diferenca) DESC NULLS FIRST, periodo
LIMIT 20;   -- esperado: todas com diferença 0 (ou dentro da tolerância)

-- 4. Rejeitados por regra (resumo do relatório, recalculado) -----------------
SELECT _regra, count(*) AS linhas,
       round(100.0 * count(*) / (SELECT count(*) FROM {bruto}), 2) AS pct,
       sum(TRY_CAST(TRIM({valor}) AS DECIMAL(18,4))) AS valor
FROM {rejeitado} GROUP BY 1 ORDER BY linhas DESC;

-- 5. Nenhum rejeitado sem motivo, nenhum limpo que devia ter saído ----------
SELECT count(*) FILTER (WHERE _regra IS NULL OR _motivo IS NULL) AS rejeitado_sem_motivo FROM {rejeitado};
-- Repita aqui a condição de cada regra de rejeição sobre a limpa (esperado 0), ex.:
-- SELECT count(*) FROM {limpo} WHERE quantity = 0;
