# NOME_DO_PROJETO

<!-- Modelo da skill /lakehouse. Origem: C:\Dashboard_Lakehouse\CLAUDE.md (commit 6a3b3c8). Troque o que está em
MAIÚSCULAS, apague este comentário e mantenha o arquivo curto: histórico de decisões vai para o documento de decisões. -->

Lakehouse medalhão local sobre BASE_DE_DADOS, alimentando CONSUMIDOR (painel / relatório / modelo).
**Fonte das regras:** `docs/decisoes_arquitetura.md` (decisões com o porquê, to-do e pendências). Leia antes de qualquer
fase. Se algo aqui divergir de lá, vale o documento de decisões.

## Arquitetura em 6 linhas
- **Bronze:** os arquivos como chegaram, tudo como texto, com `_arquivo_origem`, `_data_carga` e `_carregado_em`; uma partição por carga; controle de cargas.
- **Silver `clean`:** uma tabela por arquivo, com tipos, nomes padronizados e regras de qualidade; o que falhar vai para `_rejected` com o motivo.
- **Silver `context`:** star schema por assunto, com membro desconhecido `-1` e órfãos contados.
- **Gold:** `features/` (variáveis dos modelos), `models/` (resultados) e `metrics/` (uma definição por métrica).
- **Formato:** Delta Lake em todas as camadas. **Motor:** DuckDB pelo Python.
- **Ferramentas:** `scripts/espiar.py` (inspeção pelo terminal) e `notebooks/explorando_lakehouse.ipynb` (tour com verificações).

## Regras inegociáveis deste projeto
1. **Tabela Delta se lê como tabela** (`ler_delta`/`registrar_delta`, `DeltaTable`), **nunca** pelos `.parquet` da pasta.
2. **Nada some em silêncio:** toda linha rejeitada vai para `_rejected` com o motivo. Rejeição acima de 1% numa tabela para o pipeline.
3. **Gabarito:** os números de GABARITO têm que bater. Diferença só com explicação registrada.
4. **Uma definição por métrica** na gold (toda razão por macro).
5. **Projetos PROJETO_X são somente leitura.** Deles se reaproveita só: dados brutos, regras já decididas e código (copiado e adaptado, com cabeçalho de origem).
6. **Nomes:** snake_case, minúsculo, em inglês, o mais próximo do original.
7. **Bronze sem tipos e sem limpeza.**
8. **Idempotência:** rodar de novo dá o mesmo resultado, sem duplicar.
9. **A regra nasce do dado:** regras específicas da silver só depois do perfil da bronze.
10. **Rodar só o que mudou:** durante o desenvolvimento, `python -m src.pipeline --etapas ...` só com as etapas que mudaram. A rodada completa só antes de cada commit de entrega.

## Pastas
- `data/raw/`: arquivos brutos (fora do git) · `lake/`: bronze, silver, gold, `_controle` (fora do git) · `export/` (fora do git)
- `src/bronze`, `src/silver`, `src/gold`: código das camadas · `scripts/`: `espiar.py` · `sql/silver`, `sql/gold/{base,metrics,export}`
- `contracts/`: JSON schema dos arquivos exportados · `tests/` · `docs/`: decisões e `validacao/`

## Comandos
```
.\venv\Scripts\Activate.ps1                       # ativar o ambiente
pip install -r requirements.txt -c constraints.txt   # instalar com as versões travadas
python -m src.pipeline                            # tudo, um processo por etapa; para no 1º erro com código 1
python -m src.pipeline --etapas gold,export,reconcile   # só essas, sempre na ordem do pipeline
python -m src.bronze.ingest [--data-carga AAAA-MM-DD]   # bronze (hoje no fuso do config, ou a data escolhida)
python -m src.silver.build                        # silver (clean + context) da carga mais recente
python scripts/espiar.py bronze/TABELA topo 10    # modos: topo N | amostra N | colunas | resumo | contagem | cargas | versoes
python scripts/espiar.py _controle/pipeline_runs  # uma linha por etapa de cada rodada
python -m pytest -q                               # testes (CSVs mínimos em pasta temporária); uma vez, no fim da tarefa
```
- Leitura Delta no código: `src.comum.ler_delta(con, caminho, carga=None, versao=None)`; como view: `src.comum.registrar_delta(con, nome, caminho)`.
- Silver declarada no `config.yaml` (seção `silver`); SQL da `context` em `sql/silver/*.sql`, com parâmetros via `getvariable(...)`.
- DuckDB 2.x: relação não tem `fetchone()` (use `fetchall()[0][0]`); `fetch_record_batch()` virou `to_arrow_reader()`.
