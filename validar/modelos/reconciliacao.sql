-- Reconciliação entre camadas (DuckDB). Copiar para sql/conferencia/ do projeto e adaptar.
-- Regra: SQL próprio, direto da camada mais crua; não usar as views/macros que geraram o número (seria circular).
-- Tabelas Delta registradas como view antes (delta_scan / função do projeto), nunca lidas pelos .parquet da pasta.
-- Cada consulta devolve linhas no formato da tabela de validação: verificacao, esperado, obtido, diferenca.

-- 1. Linhas: bruto = limpo + rejeitados, por tabela
SELECT 'linhas: bruto = limpo + rejeitados (' || t.tabela || ')'  AS verificacao,
       b.n                                                       AS esperado,
       l.n + COALESCE(r.n, 0)                                    AS obtido,
       (l.n + COALESCE(r.n, 0)) - b.n                            AS diferenca
FROM (VALUES ('<tabela>')) t(tabela)
CROSS JOIN (SELECT COUNT(*) AS n FROM bruto_tabela)     b
CROSS JOIN (SELECT COUNT(*) AS n FROM limpo_tabela)     l
LEFT JOIN  (SELECT COUNT(*) AS n FROM rejeitados WHERE tabela = '<tabela>') r ON TRUE;

-- 2. Rejeitados por motivo, com % (limite do projeto, ex.: > 1% para o pipeline)
SELECT motivo, COUNT(*) AS linhas,
       COUNT(*) / (SELECT COUNT(*) FROM bruto_tabela) AS fracao
FROM rejeitados
WHERE tabela = '<tabela>'
GROUP BY motivo
ORDER BY linhas DESC;

-- 3. Valor por período: bruto (convertido aqui, à parte da limpeza) = limpo + rejeitados
--    Converter com o MESMO tipo da camada limpa (ex.: DECIMAL(18,4)); com 2 casas a soma já divergiu centavos.
WITH bruto AS (
    SELECT CAST(periodo AS INTEGER) AS periodo, SUM(CAST(valor AS DECIMAL(18,4))) AS v
    FROM bruto_tabela GROUP BY 1
), limpo AS (
    SELECT periodo, SUM(valor) AS v FROM limpo_tabela GROUP BY 1
), rej AS (
    SELECT CAST(periodo AS INTEGER) AS periodo, SUM(CAST(valor AS DECIMAL(18,4))) AS v
    FROM rejeitados WHERE tabela = '<tabela>' GROUP BY 1
)
SELECT 'valor por período: bruto = limpo + rejeitados'          AS verificacao,
       COUNT(*)                                                 AS periodos,
       MAX(ABS(b.v - (COALESCE(l.v, 0) + COALESCE(r.v, 0))))    AS diferenca_maxima,
       COUNT(*) FILTER (WHERE b.v <> COALESCE(l.v, 0) + COALESCE(r.v, 0)) AS periodos_diferentes
FROM bruto b
LEFT JOIN limpo l USING (periodo)
LEFT JOIN rej   r USING (periodo);

-- 4. Chave única no grão declarado
SELECT 'chave única em <tabela>' AS verificacao, 0 AS esperado,
       COUNT(*) - COUNT(DISTINCT (chave1, chave2)) AS obtido
FROM limpo_tabela;

-- 5. Órfãos: fato apontando para dimensão inexistente (ou para o membro "desconhecido")
SELECT 'órfãos de <dim> na fato' AS verificacao, 0 AS esperado, COUNT(*) AS obtido
FROM fato f
LEFT JOIN dimensao d USING (chave_dim)
WHERE d.chave_dim IS NULL OR f.chave_dim = -1;

-- 6. Partes somam o todo (ex.: segmentos = 'todos'; com B + sem B = total), em todas as linhas
SELECT 'segmentos somam o todos' AS verificacao, 0 AS esperado, COUNT(*) AS obtido
FROM (
    SELECT chave, SUM(n) FILTER (WHERE segmento <> 'todos') AS partes,
                  MAX(n) FILTER (WHERE segmento =  'todos') AS todo
    FROM metrica GROUP BY chave
) WHERE partes IS DISTINCT FROM todo;

-- 7. Idempotência: contagem + hash do conteúdo ordenado (rodar antes e depois de uma 2ª execução)
SELECT COUNT(*) AS linhas,
       md5(string_agg(md5(CAST(t AS VARCHAR)), '' ORDER BY md5(CAST(t AS VARCHAR)))) AS hash_conteudo
FROM tabela t;
