-- Consultas do perfil (modelo da skill /perfil). DuckDB.
-- Copie para sql/perfil/<tabela>.sql no projeto e troque os marcadores:
--   {tabela}  view/tabela lida como TEXTO       {chave}  colunas da chave (ex.: order_id, item_id)
--   {fk}      coluna de chave estrangeira       {dim}    tabela de referência (cadastro)
--   {valor}   coluna numérica                   {data}   coluna de data / período
--   {grupo}   coluna de categoria para explicar um achado (ex.: departamento)
-- Tudo é agregação: nada de carregar tabela no pandas. Uma consulta pesada por vez.
-- Rode cada bloco e anote o NÚMERO no docs/perfil_<base>.md, com a conclusão.

-- 1. Tamanho e grão ----------------------------------------------------------
-- O que é uma linha? Escreva em palavras ANTES de rodar ("um produto numa cesta").
SELECT count(*) AS linhas FROM {tabela};

-- 2. Prova da chave: linhas = distintos e 0 nulos -----------------------------
SELECT count(*)                                         AS linhas,
       (SELECT count(*) FROM (SELECT DISTINCT {chave} FROM {tabela})) AS distintos,
       count(*) - (SELECT count(*) FROM (SELECT DISTINCT {chave} FROM {tabela})) AS diferenca,
       count(*) FILTER (WHERE NULLIF(TRIM({fk}), '') IS NULL) AS chave_nula   -- repita para cada coluna da chave
FROM {tabela};
-- Tabela grande demais para o DISTINCT de uma vez? Conte em faixas e some:
--   ... WHERE TRY_CAST({fk} AS BIGINT) % 10 = 0   (faixas 0..9; a diferença tem que dar 0 em todas)

-- Exemplos de chaves repetidas (para entender, não para decidir sozinho):
SELECT {chave}, count(*) AS n FROM {tabela} GROUP BY ALL HAVING count(*) > 1 ORDER BY n DESC LIMIT 20;

-- 3. Duplicatas exatas (linha inteira igual) ---------------------------------
-- Duplicata exata pode ser compra repetida legítima: conte e pergunte, nunca remova em silêncio.
SELECT count(*) AS grupos_duplicados, coalesce(sum(n - 1), 0) AS linhas_excedentes
FROM (SELECT count(*) AS n FROM {tabela} GROUP BY ALL HAVING count(*) > 1);
-- (GROUP BY ALL agrupa por todas as colunas do SELECT; liste-as no SELECT interno)

-- 4. Cobertura ----------------------------------------------------------------
SELECT min(TRY_CAST({data} AS DATE)) AS inicio, max(TRY_CAST({data} AS DATE)) AS fim,
       count(DISTINCT {data}) AS periodos_com_dado,
       count(DISTINCT {fk})   AS entidades
FROM {tabela};
-- Buracos no tempo: períodos sem nenhuma linha
-- (se o período for número, ex.: dia 1..N, compare count(DISTINCT) com max - min + 1)

-- 5. Conversão de texto para o tipo pretendido --------------------------------
-- Texto preenchido que NÃO converte. Esperado 0; se não for, vira regra de rejeição (invalid_number).
SELECT count(*) FILTER (WHERE NULLIF(TRIM({valor}), '') IS NOT NULL
                          AND TRY_CAST(TRIM({valor}) AS DECIMAL(18,4)) IS NULL) AS nao_converte,
       count(*) FILTER (WHERE length(split_part(TRIM({valor}), '.', 2)) > 4)   AS mais_de_4_casas,  -- ruído tipo 5.55E-17 também aparece aqui
       count(*) FILTER (WHERE TRIM({valor}) ILIKE '%e%')                       AS notacao_cientifica
FROM {tabela};

-- 6. Valores estranhos de um número, com o dinheiro envolvido -----------------
WITH v AS (SELECT TRY_CAST({valor} AS DECIMAL(18,4)) AS x FROM {tabela})
SELECT count(*) FILTER (WHERE x < 0)  AS negativos, sum(x) FILTER (WHERE x < 0) AS soma_negativos,
       count(*) FILTER (WHERE x = 0)  AS zeros,
       quantile_cont(x, [0.01, 0.25, 0.5, 0.75, 0.99]) AS quantis,
       max(x) AS maximo
FROM v;

-- 7. Explicar o estranho: em que grupo ele mora? --------------------------------
-- Ex.: outlier de quantidade só em combustível = outra unidade de medida, não erro.
SELECT {grupo}, count(*) AS linhas,
       count(*) FILTER (WHERE TRY_CAST({valor} AS DECIMAL(18,4)) <= 0) AS zero_ou_negativo,
       max(TRY_CAST({valor} AS DECIMAL(18,4))) AS maximo,
       round(sum(TRY_CAST({valor} AS DECIMAL(18,4))), 2) AS soma
FROM {tabela} GROUP BY 1 ORDER BY linhas DESC;

-- 8. Textos de "sem informação" ------------------------------------------------
-- Procure os vários jeitos de dizer "não sei": vazio, 'Unknown', 'None/Unknown', 'U', 'N/A', '-', '0'.
SELECT {grupo} AS valor, count(*) AS n FROM {tabela} GROUP BY 1 ORDER BY n DESC;
SELECT count(*) FILTER (WHERE upper(TRIM({grupo})) IN ('UNKNOWN', 'NONE/UNKNOWN', 'U', 'N/A', 'NA', '-', 'NULL', '')) AS sem_informacao
FROM {tabela};

-- 9. Órfãos entre tabelas (nos dois sentidos) ----------------------------------
SELECT count(*) AS linhas_sem_cadastro, count(DISTINCT t.{fk}) AS chaves_sem_cadastro
FROM {tabela} t ANTI JOIN {dim} d ON TRIM(t.{fk}) = TRIM(d.{fk});
SELECT count(*) AS cadastros_nunca_usados
FROM {dim} d ANTI JOIN {tabela} t ON TRIM(t.{fk}) = TRIM(d.{fk});

-- 10. Cardinalidade esperada (ex.: cada cesta tem 1 cliente, 1 loja, 1 dia) -----
SELECT count(*) AS grupos_com_problema FROM (
  SELECT {fk} FROM {tabela} GROUP BY {fk}
  HAVING count(DISTINCT {grupo}) > 1          -- repita para cada atributo que deveria ser único no grupo
);

-- 11. Regra candidata: medir ANTES de propor -----------------------------------
-- Para cada regra candidata, uma contagem com linhas, % e dinheiro afetado:
SELECT count(*) AS linhas_afetadas,
       count(*) / (SELECT count(*) FROM {tabela}) AS pct,        -- no relatório, em %
       round(sum(TRY_CAST({valor} AS DECIMAL(18,4))), 2) AS valor_afetado
FROM {tabela}
WHERE /* condição da regra candidata, ex.: */ TRY_CAST({valor} AS DECIMAL(18,4)) = 0;
