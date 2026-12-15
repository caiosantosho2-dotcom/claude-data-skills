# Pipeline e ferramentas (detalhe)

Origem: `C:\Dashboard_Lakehouse` (commit 6a3b3c8): `src/pipeline.py`, `src/registro_rodadas.py`, `scripts/espiar.py`,
`tests/`, `requirements.txt`, `constraints.txt` e as decisões F1, F2, G42, G57, G58, G59, G60.

## Pipeline: `python -m src.pipeline`
- **Etapas em ordem fixa** (lista `ETAPAS`): bronze → silver → gold build → export → reconcile. Cada uma roda como
  `python -m <módulo>` num **processo novo** (a memória volta ao sistema entre etapas). `--config` passa para todas.
- **Para no 1º erro** com código 1; as seguintes aparecem como "não rodou". O resumo final mostra o tempo e o status de
  cada etapa, mais o total.
- **Processo que orquestra leve:** só `yaml`, `subprocess`, `json`. Nada de pyarrow, deltalake, duckdb ou pandas.
- **`--etapas gold,export,reconcile`**: roda só essas, sempre na ordem do pipeline (a ordem digitada não importa); nome
  desconhecido é erro de uso. Se uma camada pulada (bronze/silver) antes de uma etapa escolhida não tiver todas as
  tabelas no lake, **nada roda** e o código é 1, com a lista do que falta.
- **Regra de trabalho:** durante o desenvolvimento, rode só as etapas que mudaram (mudança na gold =
  `gold,export,reconcile`). A rodada completa só uma vez, antes do commit de entrega. A segunda rodada, depois do
  commit (para o rastro ter o commit limpo), pode ser parcial se bronze e silver não mudaram.
- **Lição medida:** num notebook, a variação de tempo entre rodadas (462 s × 593 s) foi maior que o tempo economizado ao
  pular bronze e silver. Pular serve para não mexer no que não mudou, não para ganhar minutos. Meça pela tabela de
  rodadas, não pela memória.
- As etapas da rodada vão para os filhos em `PIPELINE_ETAPAS`; a exportação pode gravá-las no manifest.

## Registro de rodadas: `lake/_controle/pipeline_runs`
- Uma linha por etapa de cada rodada, **gravada ao fim da etapa, inclusive quando ela falha**. Etapa pulada ou "não
  rodou" não ganha linha; `etapas_rodada` diz o que foi pedido.
- Colunas: `rodada_id` (uuid), `etapas_rodada`, `etapa`, `inicio`, `fim` (com o fuso do config), `duracao_s`, `status`,
  `codigo_saida`, `linhas_gravadas`, `commit`, `commit_sujo`.
- `linhas_gravadas` vem do controle da própria etapa, só desta rodada (hora ≥ início e status sucesso); a exportação usa
  o manifest (se ele for desta rodada); a conferência fica nula (só lê).
- Gravado por `src.registro_rodadas` **num processo próprio** (o orquestrador continua leve). **Falha no registro para o
  pipeline**: uma rodada sem rastro seria uma linha sumindo em silêncio.
- Colunas de controle em português (como os outros controles); a regra de nomes em inglês vale para as tabelas de dado.

## `scripts/espiar.py` (só leitura)
`python scripts/espiar.py <camada>/<tabela> [modo] [N] [--carga AAAA-MM-DD] [--versao N] [--csv saida.csv]`

| Modo | Mostra | Lê a tabela inteira? |
|---|---|---|
| `topo N` (padrão) | primeiras N linhas; nos controles, a execução mais recente primeiro | não |
| `amostra N` | N linhas aleatórias (`USING SAMPLE reservoir`) | não |
| `colunas` | `DESCRIBE` | não |
| `resumo` | `SUMMARIZE`: mín., máx., nulos, distintos | sim, sem carregar na RAM |
| `contagem` | `count(*)` | sim |
| `cargas` | cargas da tabela (bronze), pelo controle | só o controle |
| `versoes` | histórico Delta (versão, data, operação, modo, predicado) | não |

- Camadas: `bronze`, `silver` (`clean/<t>`, `context/<assunto>/<t>`, `_rejected/<t>`, `_controle_silver`), `gold`
  (`features/<t>`, `models/<t>`, `metrics/<t>`, `_controle_gold`), `_controle` (`pipeline_runs`).
- Bronze: a carga mais recente por padrão. Erros amigáveis: tabela, carga ou versão inexistente → lista as
  disponíveis (código 2). `--csv` nunca grava dentro do lake.

## Testes com CSVs mínimos (padrão)
- `tests/conftest.py` escreve **CSVs pequenos feitos à mão** numa pasta temporária (`tmp_path`) e monta o config a
  partir do **`config.example.yaml` real** (só troca os caminhos, a memória e os lotes). As regras testadas são as que o
  projeto declarou.
- **Uma linha por caso**: cada regra de rejeição tem a sua linha, e uma linha que falha em várias regras prova a ordem
  dos motivos. Valores que provam que a bronze não converte nada: `5.55E-17`, zeros à esquerda, `"texto, com vírgula"`.
- `batch_rows` menor que o arquivo (2 ou 3) para exercitar a gravação em vários lotes.
- `agora=` injetado (ex.: 22h no fuso local = dia seguinte em UTC) para testar a data da carga.
- **Idempotência** comparando o conteúdo **ordenado** (a leitura Delta não garante a ordem).
- Fixture com `scope="module"` para construir a silver/gold UMA vez nos testes que só leem.
- Pipeline testado com `subprocess.run` simulado (monkeypatch): ordem, parada no erro, `--etapas`, registro.
- Teste de texto quando a regra é sobre o código (ex.: nenhum `/` nos SQL das métricas).
- Regra do Caio: **testes só no fim da tarefa, uma vez**; se falhar, rode de novo só o que falhou.

## Notebook de tour (`notebooks/explorando_lakehouse.ipynb`, F2)
- Percorre as camadas, **uma verificação por célula**, mostrando ✅/❌ com o esperado e o encontrado, e termina num
  quadro-resumo. Serve para entender e mostrar (vitrine no GitHub). Os testes e o `espiar.py` são a verificação do dia a dia.
- Verificações típicas: contagem = `linhas_gravadas` do controle; última carga com sucesso; colunas = config; tudo
  texto na bronze; rastreio sem nulos; bronze = clean + rejeitadas; % rejeitado < limite; chaves das `dim_`; órfãos no
  -1; soma por período bronze × silver por SQL próprio; números do gabarito.
- Desligar a barra de progresso (`SET enable_progress_bar = false`): ela trava o notebook no VS Code. Rodar com
  `jupyter nbconvert --to notebook --execute --inplace notebooks/explorando_lakehouse.ipynb` e salvar com as saídas.
- **Se um número não bater:** não ajuste a regra para forçar. Investigue, explique e deixe o ❌ visível.

## Config, git e dependências
- `config.yaml` (fora do git) = cópia do `config.example.yaml` (no git) com os caminhos desta máquina. `paths` é
  relativo à pasta do config: é o que deixa os testes usarem uma pasta temporária.
- `.gitignore`: `config.yaml`, `.env`, `venv/`, `data/`, `lake/`, `*.duckdb`, `/export/` (com a barra: sem ela, some
  também `sql/gold/export/`).
- **`requirements.txt`**: só o que o código e os testes importam, com `==` (G58). **`constraints.txt`**: o `pip freeze`
  do venv de referência, sem o que só existe no Windows (`pywinpty`), para reproduzir byte a byte
  (`pip install -r requirements.txt -c constraints.txt`; G59). Jupyter vai num `requirements-dev.txt`.
- **CI** (opcional): GitHub Actions rodando `pytest` em Linux, instalando com o constraints. Os testes usam dados
  sintéticos e o `config.example.yaml`; a gold real é conferida pelo reconcile, não pela CI.
- Validação de cada fase em `docs/validacao/faseN_<camada>.md`: a primeira linha diz "tudo verde" ou o que precisa de
  atenção; depois contagens, conferências, testes e o pico de memória.
