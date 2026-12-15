-- dim_exemplo.sql — modelo da skill /lakehouse (vai para sql/silver/dim_<assunto>.sql).
-- Origem: C:\Dashboard_Lakehouse\sql\silver\dim_product.sql (commit 6a3b3c8), decisões P2, S9.7, S12, A1.
-- O que adaptar: nomes da tabela clean (clean_<tabela>), colunas, a lista do config e os valores do membro -1.
--
-- Uma linha por <entidade>. Grão = <chave> (o build confere chave não nula e única ANTES de gravar).
-- Texto nulo de classificação vira 'UNKNOWN' (existe, só não está classificado).
-- Marcação de negócio vinda de uma lista do config (getvariable), nunca escrita aqui.
-- Membro desconhecido -1: a venda órfã aponta para ele em vez de ser rejeitada; o faturamento não muda e o órfão
-- fica contado no controle. Colunas que não se sabem no -1 ficam NULAS (não "false").
SELECT
    entity_id,
    COALESCE(category, 'UNKNOWN') AS category,
    description,
    NOT COALESCE(list_contains(getvariable('categorias_fora'), category), false) AS is_regular
FROM clean_entity
UNION ALL
SELECT -1, 'UNKNOWN', NULL, NULL
