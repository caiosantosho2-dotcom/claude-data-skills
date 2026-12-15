# Arquitetura do lakehouse medalhão (detalhe)

Origem: `C:\Dashboard_Lakehouse\docs\decisoes_arquitetura_lakehouse.md` (L1, B1-B18, F1-F3, S0-S20, G8, G12-G14, G33,
G42, G57, G60) e as specs das fases 1-3. Os códigos entre parênteses são as decisões de lá, para consulta.

## Visão geral
```
data/raw/*.csv ──> bronze/<tabela>             (texto, partição _data_carga, _controle_cargas)
                ──> silver/clean/<tabela>      (tipos, nomes, regras; _rejected/<tabela> com _regra e _motivo; _controle_silver)
                ──> silver/context/<assunto>/  (star schema: dim_*, fact_*, membro -1; dimensão conformada em shared/)
                ──> gold/features|models|metrics  (_controle_gold)
                ──> export/<consumidor>/*.json (contratos em contracts/, manifest)
lake/_controle/pipeline_runs                   (uma linha por etapa de cada rodada)
```
Tudo em **Delta Lake** (`deltalake` grava; `DeltaTable(...).to_pyarrow_dataset()` entregue ao DuckDB lê). Por quê: sem
formato de tabela é um data lake em camadas, não um lakehouse. O Delta acrescenta transação (grava inteiro ou nada),
versões (*time travel*) e esquema garantido (L1). Retenção sugerida: 30 dias de versões, depois `vacuum`.

## Bronze
- **Tudo como texto** (`read_csv(..., all_varchar = true)`), nomes iguais ao arquivo (B6). Zeros à esquerda,
  notação científica e texto com vírgula entram como vieram.
- **Rastreio em cada linha** (B4): `_arquivo_origem`, `_data_carga` (texto `AAAA-MM-DD`, data LOCAL no fuso do config,
  coluna de partição; B12) e `_carregado_em` (timestamp com fuso explícito).
- **Uma partição por carga** (B10). Se a tabela já existe, grava com `mode="overwrite", predicate="_data_carga = 'X'"`:
  substitui só aquele dia (idempotência, B7) e não toca nos outros. Na primeira vez, `partition_by=["_data_carga"]`.
- **Validação antes de ler** (B3, B15, B18): o arquivo existe, não está vazio, o cabeçalho é igual ao esperado e na
  mesma ordem, e tem ao menos 1 linha de dado. As colunas esperadas no config vêm do cabeçalho REAL. Se divergir da
  documentação, pare e mostre.
- **Lido = gravado**, contando pela tabela Delta. Se não bater, desfaz (B16): `restore` da versão anterior; se a tabela
  foi criada nesta execução, `delete` da partição.
- **Erro numa tabela não para as outras** (B11): registra e segue; no fim, código 1.
- **`--data-carga AAAA-MM-DD`** (B17) para reprocessar ou simular outro dia (base da carga incremental).
- **Controle** `bronze/_controle_cargas` (Delta, append, uma linha por tabela por execução, gravada logo depois de cada
  tabela; B13): `tabela, arquivo, data_carga, carregado_em, linhas_lidas, linhas_gravadas, colunas_esperadas_ok,
  status, mensagem`.
- Leitura em lotes (`to_arrow_reader(batch_rows)`) e escrita em lotes: o arquivo nunca fica inteiro na memória.

## Silver clean (S2, S3, S8, S10, S11, S14, S16)
- **Uma tabela por arquivo da bronze**, grão igual ao da origem, lida da **carga mais recente** (ou de uma escolhida).
- **Reconstrução completa** a cada execução (P8): `mode="overwrite", schema_mode="overwrite"`. Cada execução gera uma
  versão nova; o histórico fica.
- **Declarada no config** (S8): tabela nova = declarar + rodar. Formato de cada entrada:
  | chave | o que é |
  |---|---|
  | `tabela`, `origem` | nome na silver e tabela da bronze |
  | `colunas` | `{origem, nome, tipo, descartar?}`: texto original → snake_case + tipo |
  | `derivadas` | `{nome, expressao}`, calculadas sobre as tipadas |
  | `obrigatorias` | colunas que não podem ser nulas (`null_key`) |
  | `chave` | dimensão: não nula e única; repetida → TODAS as linhas vão para `_rejected` (`duplicate_key`, S10) |
  | `rejeicoes` | `{regra, condicao, motivo}` em ordem; só depois do perfil da bronze |
  | `marcacoes` | `{nome, condicao}`: linha estranha mas legítima fica, com uma coluna booleana |
- **Um motivo por linha**, o da primeira regra que falhar, nesta ordem: `invalid_number` → `null_key` → rejeições do
  config → `duplicate_key`. Assim bronze = clean + rejeitadas fecha sem contar linha duas vezes.
- **`TRY_CAST` que falha não vira nulo em silêncio**: texto preenchido que não converte = `invalid_number`.
- **Nulo nas regras (S11):** condição que dá nulo não rejeita (`COALESCE(cond, false)`); marcação que dá nulo fica nula.
- **Rejeitados** em `silver/_rejected/<tabela>`: as colunas ORIGINAIS (texto) + `_regra` (código) + `_motivo` (frase de negócio) + `_data_carga` +
  `_processado_em`.
- **Limite** (P6): rejeitados acima de `limite_rejeicao` (1%) = erro; a context não é montada; os rejeitados ficam
  gravados para investigar.
- **Marcar em vez de rejeitar** (A1): uma linha que é real mas de outro tipo (ex.: taxa, combustível, cupom) não é dado
  sujo. Ela fica na silver com uma marcação, e a gold decide onde excluir. Rejeitar o legítimo faz o limite de 1% estourar
  e esconde receita.
- **Dinheiro em `DECIMAL(18,4)`** (A2), nunca DOUBLE nem 2 casas: em 2 casas a soma já divergiu US$ 0,10 do CSV.
- **Parâmetros** (faixas, listas, data-base) do config para o DuckDB com `SET VARIABLE`, e o SQL lê
  `getvariable('x')` (S14).
- **Controle** `silver/_controle_silver`: `tabela, camada, data_carga_bronze, processado_em, linhas_entrada,
  linhas_saida, linhas_rejeitadas, pct_rejeitado, status, mensagem`.

## Silver context (S2, P2, S12, S13, S18, S20)
- **Star schema por assunto**: `sales/`, `customer/`, `product/`, `shared/` (dimensão conformada, ex.: `dim_date`).
  Prefixos `fact_`, `dim_`, `bridge_`. Um SQL por tabela em `sql/silver/`, rodados na ordem da lista do config
  (dimensões antes do fato). Por que duas etapas na silver: a regra de limpeza muda sem mexer na modelagem, e vice-versa.
- **Membro desconhecido `-1`** em cada dimensão (P2): a venda órfã aponta para ele em vez de ser rejeitada. Valores do
  -1: textos `'UNKNOWN'`, marcações NULAS (não se sabe; S12).
- **Órfãos contados e com limite** (S20): acima de `limite_rejeicao` das linhas do fato = erro e nada gravado.
- **Chave da dimensão** conferida (não nula, única) ANTES de gravar; **pré-condições** (consultas que têm de dar 0)
  também; **fato = linhas da clean de origem** depois de gravar (`grao_de`).
- **Falha** (S13): clean com erro → nada da context; na context, para na 1ª tabela com erro. A versão anterior continua
  no lake.
- Na gold, **toda junção fato × dimensão é `LEFT JOIN`**: um `JOIN` comum some com a linha sem dimensão, e para a data
  não há contagem de órfãos.
- **Grão do fato provado por teste** (contagem = pares distintos da chave candidata), não suposto.

## Gold (G8, G12-G14, G21, G33)
- **Três áreas:** `features/` (as variáveis que entraram nos modelos, no valor original: padronizar é etapa do modelo,
  G21), `models/` (resultados) e `metrics/` (as métricas do consumidor, no grão dos cubos, uma definição cada).
- **Base comum** como views do DuckDB (`sql/gold/base/NN_nome.sql`, criadas em ordem pelo prefixo); as views lidas
  muitas vezes viram `TEMP TABLE`.
- **Fontes da silver** registradas com `registrar_delta` (nome da view → caminho), declaradas em `gold.fontes`.
- **Um processo por etapa** (modelos, métricas; G33): a memória que o Python e o DuckDB pegam não volta inteira ao
  sistema enquanto o processo vive. O processo que orquestra fica leve: os imports pesados ficam dentro das funções.
- **Controle** `gold/_controle_gold`: `tabela, etapa, processado_em, versao_<fato>, linhas, segundos, status,
  mensagem`. A versão do fato lido deixa a exportação recusar uma gold feita com outra versão da silver.
- Métricas, exportação, contratos e conferência: ver a fase 3 e a fase 5 do SKILL.md.

## Decisões do projeto de origem que valem copiar para o documento de decisões do projeto novo
L1 (Delta), B3/B4/B6/B7/B10-B18 (bronze), F1-F3 (ferramentas e leitura), S0 (perfil antes), S1 (nomes), S2 (clean +
context), S3/P6 (rejeitados e limite), S8 (config declarativo), S10-S16 e S20 (detalhes da silver), A1/A2 (marcar em vez
de rejeitar; dinheiro em DECIMAL), G12 (três áreas), G33 (processo por etapa), G42/G57/G60 (pipeline, etapas,
registro). Registre cada uma com a data do projeto novo e o porquê dele: não copie números.
