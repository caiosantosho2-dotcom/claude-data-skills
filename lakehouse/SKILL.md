---
name: lakehouse
description: Monta ou evolui um lakehouse medalhão local (bronze, silver clean/context e gold em Delta Lake, DuckDB pelo Python), com o pipeline por etapas, os controles de carga, o espiar.py e os testes com CSVs mínimos, a partir de modelos de código prontos. Use quando o Caio disser "criar o lakehouse", "montar bronze/silver/gold", "projeto novo de dados com camadas", "carregar os CSVs na bronze", "acrescentar uma tabela na silver", "montar o pipeline", "rodar só o que mudou", "registro de rodadas", "espiar a tabela" ou quando um projeto precisar de camadas medalhão.
---

# /lakehouse: lakehouse medalhão local com pipeline

Extraído do projeto `C:\Dashboard_Lakehouse` (commit 6a3b3c8). Os nomes de tabela, colunas e parâmetros vêm do
`config.yaml` do projeto novo: nada aqui é específico de uma base.

## Objetivo
Sair de CSVs brutos e chegar a uma gold confiável. O caminho é reprodutível com um comando, e nenhuma linha some em
silêncio. Cada camada é conferida pela anterior.

## Quando usar / quando não usar
- **Usar:** projeto novo com arquivos que chegam em lote (CSV) e alimentam painel, relatório ou modelo; acrescentar
  tabela, regra ou etapa num lakehouse que já segue este padrão.
- **Não usar:** análise pontual num CSV só (não precisa de camadas); dados que já moram num banco gerenciado
  (Databricks, BigQuery): lá as ideias valem, mas o código não.

## Ambiente (restrição)
Siga o `~/.claude/CLAUDE.md`: Windows, PowerShell, VS Code, `venv` por projeto, DuckDB **pelo Python**,
notebook com **pouca memória** (`memory_limit` + poucas threads, um processo pesado por vez, nada de tabela grande
inteira no pandas). Toda instrução ao Caio é um **comando PowerShell com uma frase de porquê**.

## Regras inegociáveis (valem em todo projeto que usar esta skill)
1. **Tabela Delta se lê como tabela** (`DeltaTable`/`ler_delta`, ou `delta_scan`), **nunca** pelos `.parquet` da
   pasta: arquivos de versões antigas continuam lá e contariam em dobro.
2. **Nada some em silêncio:** toda linha rejeitada vai para `_rejected/<tabela>` com o motivo. Acima do limite (1% por
   padrão) o pipeline para. Nenhum `JOIN` que perca linha, nenhum `TRY_CAST` que vire nulo calado.
3. **Bronze sem tipos e sem limpeza:** tudo texto, como chegou, com `_arquivo_origem`, `_data_carga`, `_carregado_em`.
4. **Idempotência:** rodar de novo dá o mesmo resultado, sem duplicar.
5. **A regra da silver nasce do dado:** nenhuma regra específica antes do perfil da bronze.
6. **Uma definição por métrica** na gold.
7. **Nomes:** snake_case, minúsculo, inglês, o mais perto do original. Parâmetros no `config.yaml`, nunca no código.

## Antes de começar (etapas anteriores)
Esta skill **não chama** outra skill. Ela **confere** se as etapas anteriores foram feitas. Se faltar alguma, **avisa o Caio e sugere qual rodar antes**. Se ele decidir seguir mesmo assim, siga e registre a limitação no relatório e no documento de decisões.

Não depende de nenhuma skill para começar (cria o projeto). Cada fase sugere a skill que cobre aquela etapa; o Caio decide se chama:
| Fase | Skill sugerida antes de seguir |
|---|---|
| 2a perfil da bronze | `/perfil` |
| 2b silver clean | `/limpeza` |
| 3 gold (métricas, exportação) | `/metricas`; modelos estatísticos: `/analise` |
| 5 conferência | `/validar` |

## Entradas
- Os arquivos brutos (pasta e nomes) e o **cabeçalho real** de cada um.
- A decisão que o lakehouse apoia e quem consome a gold (painel, relatório, modelo).
- Um gabarito, se existir: números de um projeto anterior que têm que bater.

## Passo a passo (cada fase termina numa PARADA: o Caio revisa, aprova e só então vem o commit)

**Fase 0: decisões e esqueleto.**
Entenda a decisão e o consumidor. Proponha o documento de decisões (`docs/decisoes_arquitetura.md`, formato
`### <ID>. Título (data)` + porquê; modelo em `modelos/decisoes_modelo.md`). Crie a estrutura com
`modelos/estrutura_pastas.ps1`, o `.gitignore`, o `requirements.txt`, o `config.example.yaml` e o `CLAUDE.md` do projeto.
**PARADA 0:** plano + estrutura aprovados → `chore: esqueleto do lakehouse`.

**Fase 1: bronze + espiar.py.**
Copie `comum.py`, `bronze_ingest.py` e `espiar.py`. Declare as tabelas em `bronze.tabelas`, com as colunas iguais ao
cabeçalho real; se divergir da documentação, pare e mostre. Testes em `tests/` com CSVs mínimos (ver
`modelos/tests/`). Rode a ingestão e mostre as contagens contra o gabarito.
**PARADA 1** → `feat: bronze`.

**Fase 2a: perfil da bronze.** Sobre a bronze, lida pelo `espiar.py` ou por `ler_delta`: grão e chave provados, nulos,
negativos, zeros, outliers e órfãos. Sai a tabela de regras candidatas, cada uma com a contagem de linhas. **PARADA 2a:** o Caio decide as regras, que vão para o
documento de decisões.

**Fase 2b: silver clean.** Declare cada tabela em `silver.clean` (tipos, chave, obrigatórias,
rejeições em ordem, marcações) e copie `silver_build.py`. Conferência: bronze = clean + rejeitadas, por tabela.

**Fase 2c: silver context.** Monte o star schema por assunto (`sales/`, `customer/`, `product/`, `shared/`) com um SQL
por tabela em `sql/silver/` e o membro desconhecido `-1`. Os órfãos são contados e têm limite.
**PARADA 2** → `feat: silver`.

**Fase 3: gold.** São três áreas: `features/` (as variáveis dos modelos), `models/` (os resultados) e `metrics/` (as
métricas do consumidor). A base comum fica em `sql/gold/base/NN_nome.sql`, como views. Métricas com uma definição cada (toda razão por
macro), exportação que só renomeia/arredonda/ordena e contratos JSON. Se a fase for grande, divida em paradas (3a modelos,
3b métricas, 3c exportação e conferência).
**PARADA 3 (uma por sub-parada)** → `feat: gold ...`.

**Fase 4: pipeline + registro de rodadas.** Copie `pipeline.py` e `registro_rodadas.py`. Ajuste a lista `ETAPAS`.
Mostre a primeira rodada completa, com o tempo e o código de cada etapa. **PARADA 4** → `feat: pipeline`.

**Fase 5: conferência.** Gabarito congelado, um segundo caminho por SQL próprio e as exceções
explicadas. Rode os testes uma vez, só no fim. **PARADA 5** → `docs: validação`.

## Saídas
`src/comum.py`, `src/bronze/ingest.py`, `src/silver/build.py`, `src/gold/...`, `src/pipeline.py`,
`src/registro_rodadas.py`, `scripts/espiar.py`, `sql/silver/*.sql`, `config.example.yaml`, `tests/`, o documento de
decisões, `docs/validacao/faseN_*.md` (a primeira linha diz "tudo verde" ou o que precisa de atenção) e o `CLAUDE.md`
do projeto com os comandos.

## Comandos que o projeto ganha
```
python -m src.pipeline                              # tudo, cada etapa num processo; para no 1º erro (código 1)
python -m src.pipeline --etapas gold,export,reconcile   # só o que mudou, sempre na ordem do pipeline
python -m src.bronze.ingest [--data-carga AAAA-MM-DD]
python -m src.silver.build
python scripts/espiar.py bronze/<tabela> topo 10    # topo N | amostra N | colunas | resumo | contagem | cargas | versoes
python scripts/espiar.py _controle/pipeline_runs    # uma linha por etapa de cada rodada
python -m pytest -q                                 # uma vez, no fim da tarefa
```

## Checklist de entrega
- [ ] Nenhuma leitura de `.parquet` direto (procure `read_parquet` e `*.parquet` no código).
- [ ] Bronze: linhas lidas = gravadas; rodar 2x no mesmo dia não duplica; outra data gera outra partição.
- [ ] Silver: bronze = clean + rejeitadas em todas as tabelas; % rejeitado abaixo do limite; chave das `dim_` sem nulo
      nem repetição; órfãos contados.
- [ ] Gold idêntica entre duas rodadas, comparando o conteúdo ordenado (a leitura Delta não garante ordem).
- [ ] Pipeline: código 1 no primeiro erro; `--etapas` recusa pular uma camada cujas tabelas faltam no lake.
- [ ] `git status` sem `data/`, `lake/`, `export/`, `venv/` nem `config.yaml`.
- [ ] Toda decisão pequena registrada no documento de decisões; números do gabarito batendo (ou a diferença explicada).

## Referências (leia sob demanda)
- `referencias/arquitetura.md`: as camadas em detalhe, os controles e as colunas, o formato do config da silver, o
  membro -1, a gold e o catálogo das decisões que valem copiar.
- `referencias/pipeline_e_ferramentas.md`: o pipeline, `--etapas`, o registro de rodadas, o espiar.py, o padrão de
  testes, o notebook de tour, as dependências e a CI.
- `referencias/armadilhas.md`: lições que custaram caro, com a versão a que se aplicam (DuckDB 2.0, deltalake 1.x,
  Windows).

## Modelos (`modelos/`, copiar e adaptar; o cabeçalho de cada um diz a origem e o que mudar)
`estrutura_pastas.ps1` · `comum.py` · `bronze_ingest.py` · `silver_build.py` · `sql/dim_exemplo.sql` ·
`sql/fact_exemplo.sql` · `pipeline.py` · `registro_rodadas.py` · `espiar.py` · `config.example.yaml` ·
`gitignore.txt` · `requirements.txt` · `CLAUDE_projeto.md` · `decisoes_modelo.md` · `tests/conftest.py` ·
`tests/test_ingest.py` · `tests/test_silver.py` · `tests/test_pipeline.py`

