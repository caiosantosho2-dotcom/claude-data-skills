-- metricas.sql — modelo da skill /metricas (vai para sql/gold/metricas.sql).
-- Origem: C:\Dashboard_Lakehouse\sql\gold\metricas.sql (commit 6a3b3c8), decisões G24, G25, G50.
-- O que adaptar: deixe SÓ as macros que o dicionário de métricas usa, com a definição de negócio do projeto no
-- comentário. Nomes em inglês (regra de nomes); a explicação em português.
--
-- Macros do DuckDB: a definição de cada métrica, escrita UMA vez. Todo SQL de sql/gold/metrics/ usa estas macros e
-- nunca reescreve a conta (há um teste de texto: nenhum "/" nos SQL das métricas). Este arquivo é o único lugar com
-- divisão. Divisão por zero dá NULL (NULLIF), nunca erro nem infinito.
-- Percentuais em FRAÇÃO (0-1); arredondar é da exportação.
-- Se houver um gabarito (painel antigo), repita a ORDEM das operações dele: em ponto flutuante,
-- a * b / c pode diferir de a / c * b no último dígito, e a conferência é por igualdade.

-- Ticket médio = faturamento ÷ pedidos (cestas).
CREATE OR REPLACE MACRO avg_ticket(revenue, orders) AS revenue / NULLIF(orders, 0);

-- Itens por pedido = quantidade de itens ÷ pedidos.
CREATE OR REPLACE MACRO items_per_order(items, orders) AS items / NULLIF(orders, 0);

-- % de desconto = desconto ÷ valor bruto (valor antes do desconto).
CREATE OR REPLACE MACRO discount_rate(discount, gross_value) AS discount / NULLIF(gross_value, 0);

-- Variação = atual ÷ comparação − 1 (ex.: ano anterior nas lojas comparáveis).
CREATE OR REPLACE MACRO growth(current_value, prior_value) AS current_value / NULLIF(prior_value, 0) - 1;

-- Participação = parte ÷ total.
CREATE OR REPLACE MACRO share(part, total) AS part / NULLIF(total, 0);

-- Taxa genérica de contagem (conversão, adoção, penetração): casos ÷ população, em DOUBLE.
CREATE OR REPLACE MACRO rate(hits, population) AS hits::DOUBLE / NULLIF(population, 0);

-- Frequência = eventos ÷ clientes que tiveram o evento.
CREATE OR REPLACE MACRO frequency(events, customers) AS events::DOUBLE / NULLIF(customers, 0);

-- Índice contra a referência = valor do recorte ÷ valor de todos × 100 (100 = igual).
CREATE OR REPLACE MACRO index_vs_all(subset_value, all_value) AS 100 * subset_value / NULLIF(all_value, 0);

-- Diferença em pontos percentuais entre duas frações (0-1): 100 × (a − b).
CREATE OR REPLACE MACRO difference_pp(rate_a, rate_b) AS 100 * (rate_a - rate_b);

-- Análise de cesta: suporte = pedidos com A e B ÷ total; confiança A→B = com A e B ÷ com A;
-- lift = confiança ÷ (com B ÷ total), simétrico; Jaccard = com A e B ÷ com A ou B.
CREATE OR REPLACE MACRO support(orders_ab, orders_total) AS orders_ab::DOUBLE / NULLIF(orders_total, 0);
CREATE OR REPLACE MACRO confidence(orders_ab, orders_a) AS orders_ab::DOUBLE / NULLIF(orders_a, 0);
CREATE OR REPLACE MACRO lift(orders_ab, orders_a, orders_b, orders_total) AS
    orders_ab::DOUBLE * orders_total / NULLIF(orders_a::DOUBLE * orders_b, 0);
CREATE OR REPLACE MACRO jaccard(orders_ab, orders_a, orders_b) AS
    orders_ab::DOUBLE / NULLIF(orders_a + orders_b - orders_ab, 0);

-- Mediana com regra explícita (o do meio, ou a média dos dois do meio quando n é par). Recebe o menor e o maior dos
-- valores nas posições (n + 1) // 2 e n // 2 + 1. Em DECIMAL, × 0.5 não arredonda.
CREATE OR REPLACE MACRO median_middle(low_middle, high_middle) AS (low_middle + high_middle) * 0.5;
CREATE OR REPLACE MACRO is_median_position(position, n) AS position IN ((n + 1) // 2, n // 2 + 1);

-- Soma de DOUBLE que não depende da ordem (G50): a soma paralela de DOUBLE muda o último bit entre rodadas;
-- em DECIMAL(38,12) é exata. Use no lugar de sum(x) sempre que x for DOUBLE.
CREATE OR REPLACE MACRO exact_sum(x) AS sum(x::DECIMAL(38, 12))::DOUBLE;
