---
name: metricas
description: Monta a camada de métricas de um painel ou relatório sobre a gold (um SQL por tabela de métrica, uma definição por métrica, toda razão por macro do DuckDB, parâmetros vindos do config), a exportação que só renomeia/arredonda/ordena validada por contratos JSON Schema, a conferência com gabarito congelado e o dicionário de métricas. Use quando o Caio disser "criar as métricas", "camada de métricas", "KPIs do painel", "definir ticket médio/variação/participação", "exportar os JSONs do painel", "contrato do JSON", "dicionário de métricas", "uma definição por métrica", "o número do painel não bate" ou na fase gold de métricas de um lakehouse.
---

# /metricas: camada de métricas, exportação com contrato e conferência

Extraído de `C:\Dashboard_Lakehouse` (commit 6a3b3c8; decisões G24-G27, G29-G31, G34, G36-G40, G44, G50). Os nomes, os
períodos e os limites vêm do `config.yaml` do projeto novo.

## Objetivo
Cada número que o consumidor vê tem **uma definição, escrita uma vez**. Essa definição é calculada na gold, exportada
sem nenhuma conta nova, validada por contrato e conferida por outro caminho contra um gabarito que não muda.

## Quando usar / quando não usar
- **Usar:** painel, relatório ou API que consome métricas agregadas (KPIs, cubos, rankings) de um lakehouse ou de uma
  base limpa; métrica nova; número do painel que não bate.
- **Não usar:** modelo estatístico (os resultados dele entram aqui só como tabela lida), limpeza,
  uma conta exploratória de uma vez (faça no notebook).

## Ambiente (restrição)
Siga `~/.claude/CLAUDE.md`: Windows/PowerShell, venv, DuckDB pelo Python com `memory_limit` e poucas
threads, um processo pesado por vez. Instruções ao Caio como comandos PowerShell com uma frase de porquê. Plano
aprovado antes de cada fase; commit ao fim de cada fase aprovada; decisões no documento de decisões do projeto
(`### <ID>. Título (data)` + porquê).

## Regras da camada (o porquê está em `referencias/regras_e_armadilhas.md`)
1. **Um SQL por tabela de métrica** em `sql/gold/metrics/<nome>.sql`. Nome com `_` na frente = auxiliar, **não gravada**.
2. **Ordem, tipo e grão declarados num lugar só:** a lista `METRICAS` de `src/gold/build.py`.
3. **Toda razão passa por uma macro** de `sql/gold/metricas.sql`. **Nenhum `/`** no código dos SQL de métricas (há
   teste de texto). Divisão por zero dá NULL (`NULLIF`).
4. **Métrica sem arredondar e em fração (0-1)** na gold. Arredondar é da exportação.
5. **Parâmetros** (períodos, limites, listas) na seção `gold.metricas` do config, entram como variáveis do DuckDB
   (`getvariable`) ou tabelas pequenas (`config_period`). No SQL ficam só rótulos do contrato e valores do dado.
6. **Atributo definido uma vez:** se duas tabelas precisam do mesmo atributo, uma lê da outra.
7. **Exportação só renomeia, arredonda e ordena** (um SQL por arquivo em `sql/gold/export/`). Grava numa pasta
   temporária, valida tudo (contrato, grão, linhas, manifest) e **só troca a pasta se tudo passar**. Se falhar, a
   pasta antiga fica.
8. **Conferência** com gabarito **congelado** + SQL próprio direto da silver (sem macros) + exceções explicadas no config.
9. **Somas de DOUBLE em `DECIMAL(38,12)`**: a gold sai idêntica entre rodadas.

## Antes de começar (etapas anteriores)
Esta skill **não chama** outra skill. Ela **confere** se as etapas anteriores foram feitas. Se faltar alguma, **avisa o Caio e sugere qual rodar antes**. Se ele decidir seguir mesmo assim, siga e registre a limitação no relatório e no documento de decisões.

| Confere | Como | Se faltar |
|---|---|---|
| Base limpa e reconciliada | silver/gold construída (`/lakehouse`) ou `docs/limpeza_<base>.md` | sugerir `/limpeza` (ou `/lakehouse`) antes |
| Métricas decididas | dicionário de métricas ou análise com a decisão (`docs/analise_*`) | sugerir `/analise` ou montar o dicionário na Fase 1 |
| Ao fechar | conferência por outro caminho | sugerir `/validar` no fim |

## Entradas
- A decisão e o consumidor: quais telas e quais números, com o filtro e o período de cada um.
- As fontes: a gold/silver já construída, as tabelas lidas e o grão de cada uma.
- O gabarito: os números publicados que têm de bater, congelados numa pasta.

## Passo a passo (PARADA = o Caio revisa e aprova antes de seguir; commit no fim de cada fase aprovada)

**Fase 1: dicionário de métricas.** Para cada número do consumidor, preencha `modelos/dicionario_metricas.md`: nome,
definição de negócio, fórmula (qual macro), grão, filtros/universo, período, unidade, casas na exportação e decisão.
Ambiguidade de negócio (ex.: "cliente ativo" é quem comprou em quantas semanas?) é pergunta ao Caio, não escolha sua.
**PARADA 1:** dicionário aprovado → `docs: dicionário de métricas`.

**Fase 2: macros + base.** Copie `modelos/metricas.sql` e deixe só as macros do dicionário. Escreva a base comum
(`sql/gold/base/NN_nome.sql`: universo, calendário, períodos). Teste cada macro com um caso feito à mão, incluindo a
divisão por zero.

**Fase 3: tabelas de métrica.** Uma por cubo/grão do consumidor (`modelos/metrica_exemplo.sql`, `_auxiliar_exemplo.sql`,
`dim_period.sql`), declaradas em `METRICAS` com tipo e grão (`modelos/build_metricas.py`). Rode só a etapa
(`python -m src.pipeline --etapas gold`) e mostre contagens, grão único e 2-3 números contra o gabarito.
**PARADA 2** → `feat: métricas da gold`.

**Fase 4: exportação e contratos.** Um SQL por arquivo (`modelos/export_exemplo.sql`), um contrato por arquivo
(`modelos/contrato_exemplo.schema.json`, `manifest.schema.json`) e `modelos/export.py`. Mostre o tamanho de cada
arquivo e a validação. **PARADA 3** → `feat: exportação com contrato`.

**Fase 5: conferência.** Congele o gabarito (cópia que não muda, nunca a pasta viva), configure `gold.conferencia` (gabaritos fixos + exceções com
motivo) e copie `modelos/reconcile.py`. Mostre o quadro: arquivos iguais, linhas iguais, diferenças sem explicação (tem
de ser 0) e gabaritos batendo. Rode os testes uma vez (`modelos/test_metricas.py`). **PARADA 4** → `feat: conferência`.

## Saídas
`sql/gold/metricas.sql`, `sql/gold/metrics/*.sql`, `sql/gold/export/*.sql`, `contracts/*.schema.json`,
`src/gold/build.py` (lista `METRICAS`), `src/gold/export.py`, `src/gold/reconcile.py`, a seção `gold` do config,
`docs/dicionario_metricas.md`, `tests/test_metricas.py` e `docs/validacao/<fase>.md`.

## Checklist
- [ ] Nenhum `/` nos SQL de `sql/gold/metrics/` (fora dos comentários); toda razão com macro.
- [ ] Cada métrica do dicionário aparece em UMA tabela; as outras leem dela.
- [ ] Grão de cada tabela gravada declarado, único e sem nulo.
- [ ] Nenhum número de regra escrito no SQL (procure dígitos soltos nos `WHERE`/`HAVING`).
- [ ] Export: nenhum `sum(`/`count(`/`avg(` nem `/` nos SQL de `sql/gold/export/`; o valor exportado = `round(gold)`.
- [ ] Contrato falhando → código 1 e a pasta antiga intacta (teste).
- [ ] Arquivo sem linhas ainda leva as colunas do contrato.
- [ ] Duas rodadas = gold idêntica (conteúdo ordenado); somas de DOUBLE em DECIMAL.
- [ ] Conferência: 0 diferenças sem explicação; cada exceção com o motivo no config E no documento de decisões.

## Referências
- `referencias/regras_e_armadilhas.md`: o porquê de cada regra e as lições (ordenar pelo arredondado, `round` do
  Python × DuckDB, HUGEINT, arquivo vazio, memória das auxiliares).
- `referencias/conferencia.md`: gabarito congelado, os dois caminhos, igualdade exata, exceções e o quadro de saída.

## Modelos (`modelos/`, copiar e adaptar; cabeçalho com origem e o que mudar)
`metricas.sql` → `sql/gold/metricas.sql` · `dim_period.sql`, `_auxiliar_exemplo.sql`, `metrica_exemplo.sql`,
`_checagem_exemplo.sql` → `sql/gold/metrics/` · `base_exemplo.sql` → `sql/gold/base/01_sales_item.sql` ·
`export_exemplo.sql` → `sql/gold/export/` · `contrato_exemplo.schema.json`, `manifest.schema.json` → `contracts/` ·
`build_metricas.py` → `src/gold/build.py` · `export.py` → `src/gold/export.py` · `reconcile.py` →
`src/gold/reconcile.py` · `test_metricas.py` → `tests/` · `config_gold.example.yaml` (trecho para o config) ·
`dicionario_metricas.md` → `docs/`

