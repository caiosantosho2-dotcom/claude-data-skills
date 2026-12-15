# Armadilhas: lições que custaram caro

Origem: `C:\Dashboard_Lakehouse` (commit 6a3b3c8), seções "Decisões tomadas na construção..." do documento de
decisões. Cada item diz **a versão ou o ambiente a que se aplica**. Ambiente de referência: Windows 10, Python 3.14.7,
`duckdb==2.0.0`, `deltalake==1.6.6`, `pyarrow==26.0.0`, `pandas==3.0.6` (dez/2026). Numa versão diferente, confira
antes de confiar.

## Leitura e formato (qualquer versão)
| Armadilha | O que acontece | O que fazer |
|---|---|---|
| Ler `pasta/*.parquet` de uma tabela Delta (F3) | Os arquivos de versões antigas continuam na pasta até o `vacuum`: conta em dobro | Sempre `ler_delta`/`registrar_delta` (`DeltaTable`) ou `delta_scan`. Procure `read_parquet` no código antes de entregar |
| Esperar ordem na leitura Delta (G20) | Duas leituras da mesma versão podem vir em ordens diferentes: o teste de idempotência falha à toa | Compare o conteúdo ORDENADO (ou um hash das linhas ordenadas). A ordem é da exportação |
| Soma de DOUBLE na gold (G50) | A soma paralela muda de ordem e o último bit varia entre rodadas (ex.: 5,55e-17): a gold "muda" sem mudar | Some DOUBLE em `DECIMAL(38,12)` e volte a DOUBLE. Arredondar a 10 casas NÃO resolve: valores perto do degrau caem para lados diferentes |
| Dinheiro em DOUBLE ou com 2 casas (A2) | Ruído de ponto flutuante na origem (`5.55E-17`) e soma divergindo centavos do CSV | `DECIMAL(18,4)` na silver; arredondar só na exportação |
| `JOIN` fato × dimensão | A linha sem dimensão some em silêncio | `LEFT JOIN` + membro -1 + contagem de órfãos com limite |
| `TRY_CAST` puro | Texto inválido vira NULL calado | Comparar texto preenchido × convertido nulo → motivo `invalid_number` |
| Condição com NULL na regra | `NOT (x > 0)` com x nulo dá nulo e a linha some do `WHERE` | `COALESCE(cond, false)` para rejeitar; marcação nula fica nula |
| Calcular uma coluna que a fonte já traz (ex.: semana a partir do dia) | Calendário da fonte não bate com a conta (`ceil(day/7)` ≠ semana do arquivo) | Use a coluna da fonte; pré-condição "um dia, uma semana" antes de gravar a dimensão de data |
| Data da carga em UTC (B12) | Carga às 22h em São Paulo cai na partição do dia seguinte | `_data_carga` = data local no fuso do config; `_carregado_em` com fuso explícito; teste das 22h |
| Cabeçalho com as mesmas colunas em outra ordem (B18) | Passa numa checagem por conjunto e a silver lê coluna trocada | Compare a LISTA, na ordem |
| Arquivo só com cabeçalho (B15) | "Sucesso" com 0 linhas | É erro |

## DuckDB 2.0 (`duckdb==2.0.0`; não vale para 1.x)
| Armadilha | O que fazer |
|---|---|
| `DuckDBPyRelation` não tem mais `fetchone()` | `rel.fetchall()[0][0]` |
| `fetch_record_batch()` saiu | `rel.to_arrow_reader(batch_rows)` (lotes para o `write_deltalake`) |
| Depois de `con.execute(...).fetchone()` na conexão, `con.sql(...)` falha na mesma conexão (código copiado de outro projeto que usa `execute`) | Use só `con.execute(...)` nessa conexão (G19) |
| `sum()` de contagem devolve `HUGEINT`, que o Delta não grava | `CAST(... AS BIGINT)` antes de gravar |
| String do Arrow em `string_view` incomoda o deltalake | `SET produce_arrow_string_view = false` na conexão |
| Barra de progresso trava o notebook no VS Code (S19) | `SET enable_progress_bar = false` em TODA conexão (`conectar_duckdb`) |
| `window` como nome de coluna | Palavra reservada: use `spend_window` ou parecido (G19) |

## Delta / deltalake 1.x
| Armadilha | O que fazer |
|---|---|
| Extensão `delta` do DuckDB precisa ser baixada (sem internet ou com versão nova, quebra) (B14) | `DeltaTable(...).to_pyarrow_dataset(file_pruning_predicate=...)` entregue ao DuckDB (`con.from_arrow` / `con.register`): lê pelo `_delta_log` e só puxa colunas e partições usadas |
| Overwrite apaga as outras cargas da bronze | 1ª gravação com `partition_by=["_data_carga"]`; depois `mode="overwrite", predicate="_data_carga = 'X'"` |
| Mudar colunas no config quebra o overwrite da silver/gold | `schema_mode="overwrite"` (gera versão nova com o esquema novo; S16) |
| Contagem não bate depois de gravar | `restore(versao_antes)`; se a tabela é nova, `delete(predicado)` (B16) |
| View sobre dataset some entre funções | `con.register(nome, dataset)`: a conexão guarda a referência (S15) |

## Memória (notebook com pouca RAM; qualquer versão)
| Lição | Medido no projeto de origem |
|---|---|
| Um processo por etapa: a memória do Python/DuckDB não volta ao sistema enquanto o processo vive (G33) | Gold em um processo: pico 1.016-1.032 MB; em dois processos: 885 MB |
| Imports pesados no topo do orquestrador pioram (o orquestrador carrega pandas à toa) | 1ª tentativa: orquestrador 173 MB + etapa 950 MB = 1.120 MB, pior que antes. Imports dentro das funções: orquestrador 16 MB |
| Auxiliares grandes: materialize uma cópia enxuta UMA vez e `DROP` depois do último uso (G29) | Etapa de métricas de 279 s para ~80 s; pico de 1.161 para ~1.000 MB |
| `memory_limit` limita só o DuckDB; o resto é o Python | Defina 1 GB e meça o processo inteiro (amostrando a cada 0,1 s) |
| CSV e tabela grande nunca inteiros no pandas | Lote a lote: `read_csv` → `to_arrow_reader` → `write_deltalake` |
| Contagens pesadas em faixas | Ex.: provar o grão em 10 faixas de `id % 10` |

## Windows / PowerShell
| Armadilha | O que fazer |
|---|---|
| Acento quebrado no terminal | `sys.stdout.reconfigure(encoding="utf-8", errors="replace")` no `__main__` |
| `pip freeze > arquivo` no PowerShell 5 grava UTF-16 e o pip não lê | `pip freeze \| Set-Content -Encoding ascii constraints.txt` |
| Pipe do PowerShell corrompe dados binários (ex.: `git archive \| tar`) | Grave em arquivo e extraia: `git -C <repo> archive --format=tar -o "$PWD\x.tar" <tag> <pasta>` e depois `tar -xf x.tar -C destino --strip-components=N` |
| `pip freeze` do Windows traz pacote só de Windows (`pywinpty`) e quebra a instalação no Linux/CI | Tire do `constraints.txt`; no `requirements-dev.txt`, `; sys_platform == "win32"` |
| Dependências transitivas soltas mudam a gold | `constraints.txt` com todas as versões (G59). Byte a byte vale para o mesmo sistema e o mesmo Python |
| `winget` não existe na máquina do Caio | Instale por pip/instalador oficial; não sugira winget |

## Processo (qualquer projeto)
- **Gabarito vivo não é gabarito** (G44): depois que o consumidor passou a ler a SUA exportação, comparar com a pasta
  dele é comparar consigo mesmo e dá tudo igual mesmo com a gold errada. Congele o gabarito (tag/commit) numa pasta
  própria fora do git.
- **Regra com número só depois do perfil**: o "óbvio" (`valor > 0`) estava errado na origem (itens grátis legítimos com
  valor 0 → a regra certa era `>= 0`).
- **Rejeitar o legítimo estoura o limite**: na origem, rejeitar a "não mercadoria" daria 1,8% e o pipeline pararia. Era
  uma marcação, não uma rejeição (A1).
- **Número esperado errado na spec**: quando o resultado não bate, investigue antes de mexer na regra. Na origem, o
  esperado "2 / 10" contava antes de outra regra; o certo era "2 / 2", e quem foi corrigido foi o esperado.
- **Medir antes de otimizar**: pular etapas não economizou tempo de verdade (G57). Meça pela tabela de rodadas.
