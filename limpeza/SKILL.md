---
name: limpeza
description: Aplica as regras de limpeza aprovadas no perfil (tipos explícitos, nomes snake_case, rejeitar/corrigir/manter e sinalizar), gravando a tabela limpa, a tabela de rejeitados com _motivo e _regra, o relatório docs/limpeza_<base>.md e a reconciliação bruto = limpo + rejeitado, com limite de rejeição que para o processo. Use quando o Caio disser "limpar a base", "aplicar as regras", "montar a silver clean", "tratar os dados", "tirar o lixo", "rejeitados", "reconciliar com o bruto" ou quando houver regras de limpeza aprovadas.
---

# /limpeza — limpar sem sumir com nada

**Objetivo:** transformar o dado bruto em tabela limpa aplicando **só** as regras aprovadas, com cada linha que sai explicada (`_regra` + `_motivo`), cada correção contada e a conta `bruto = limpo + rejeitado` fechando com número.

Regras gerais do Caio: `~/.claude/CLAUDE.md` (modo de trabalho item 3, segurança, ambiente). Regras do projeto: `CLAUDE.md`, `config.yaml` e documento de decisões. Se divergirem desta skill, valem as do projeto.

## Quando usar / não usar
- **Usar:** com regras candidatas aprovadas (por exemplo, de um `docs/perfil_<base>.md`); ao acrescentar uma regra nova numa limpeza que já existe; na silver `clean` de um lakehouse.
- **Sem perfil aprovado, a regra ainda nasce do dado.** Se o Caio decidir seguir sem o `/perfil`, levante antes, aqui mesmo, só o necessário para cada regra (linhas afetadas, % e exemplos das colunas que ela toca) e mostre para aprovação. Nenhuma regra sem número.
- **Não é aqui:** modelagem (juntar tabelas, star schema), métricas e exclusões de negócio (ex.: "só mercadoria" é filtro da métrica, não da limpeza).

## Antes de começar (etapas anteriores)
Esta skill **não chama** outra skill. Ela **confere** se as etapas anteriores foram feitas. Se faltar alguma, **avisa o Caio e sugere qual rodar antes**. Se ele decidir seguir mesmo assim, siga e registre a limitação no relatório e no documento de decisões.

| Confere | Como | Se faltar |
|---|---|---|
| Perfil feito | existe `docs/perfil_<base>.md` | sugerir `/perfil` antes |
| Regras aprovadas | tabela "Regras candidatas" com a aprovação do Caio | mostrar as regras e pedir aprovação |

## Entradas
1. `docs/perfil_<base>.md` com a tabela **Regras candidatas** (`tabela | coluna | problema | linhas afetadas | % | regra proposta | ação`) **aprovada** pelo Caio.
2. Do projeto: `config.yaml` (limites do DuckDB, `limite_rejeicao`, caminhos), documento de decisões (próximo ID livre), gabarito externo se existir.

## Restrições de ambiente
- DuckDB pelo Python com `memory_limit` e `threads` do config; barra de progresso desligada.
- Tudo em SQL no DuckDB e gravado em lote (`COPY` ou leitor Arrow). **Nunca** a tabela inteira no pandas.
- Uma tabela por vez. Tabela Delta lida pelo `_delta_log`.
- Instruções ao Caio em comandos PowerShell, com uma frase do porquê.

## Princípios (inegociáveis)
- **Nada some em silêncio:** sem `fillna`, `dropna`, `drop_duplicates` ou filtro solto. Toda linha que sai vai para rejeitados com `_regra` e `_motivo`; toda correção é contada.
- **Texto primeiro, tipo depois:** ler como texto, `TRIM`, vazio → nulo, `TRY_CAST`. Texto preenchido que não converte é **rejeitado** (`invalid_number`), nunca vira nulo.
- **Tipos explícitos:** dinheiro em `DECIMAL(18,4)` (nunca `DOUBLE`), IDs em `BIGINT`, contagens em `INTEGER`, código que parece número (CEP, UPC) em `VARCHAR`.
- **Uma linha, um motivo:** a primeira regra que falhar, na ordem fixa `invalid_number` → `null_key` → regras específicas (ordem do config) → `duplicate_key`.
- **Chave repetida:** todas as linhas da chave vão para rejeitados; nenhuma é escolhida.
- **Condição nula não rejeita** (só sai o que comprovadamente falha). Marcação nula fica nula.
- **Limite de rejeição** por tabela (padrão 1%, do config): passou, o processo para com código 1 e a tabela limpa não é gravada.
- **Regra no config, código genérico:** acrescentar regra = declarar, não reescrever.

## Passo a passo
1. **Conferir a entrada.** Existe o perfil? As regras candidatas estão aprovadas (com data e quem aprovou)? Se não, parar (ver "Não usar").
2. **Traduzir cada regra aprovada** para a declaração (`modelos/regras_config.yaml`): `ação = rejeitar` → `rejeicoes`; `corrigir` → `correcoes`; `manter e sinalizar` → `marcacoes`. Tipos e nomes snake_case de todas as colunas. Ver `referencias/padroes_regras.md`.
3. **Registrar as decisões** no documento de decisões do projeto (`modelos/decisao.md`): uma por regra ou por grupo, com o porquê e o número do perfil. O ID entra no `motivo` da regra.
4. **Plano.** Mostrar ao Caio: declaração, ordem das regras, rejeição esperada por tabela (soma do perfil) vs. limite, formato e pasta de saída. **PARADA 1: esperar aprovação.**
5. **Implementar.** Copiar `modelos/limpar.py` para o projeto (ou adaptar o build da camada, se for lakehouse) e a seção `limpeza` no `config.yaml` e no `config.example.yaml` (sem caminho pessoal).
6. **Rodar uma vez** e ler o resultado: por tabela, bruto, limpo, rejeitado, %, por regra. Comparar cada número com o "linhas afetadas" do perfil. **Diferença = parar e explicar** (sobreposição de regras? ordem?). Nunca ajustar a regra para forçar.
7. **Conferir por outro caminho** (`modelos/reconciliar.sql`): contagem e soma do dinheiro direto do bruto, com SQL próprio, sem reaproveitar o código da limpeza; por período, se houver. Comparar com o gabarito externo, se existir.
8. **Idempotência:** rodar de novo e mostrar que os números não mudam.
9. **Relatório** `docs/limpeza_<base>.md` (`modelos/limpeza_base.md`): o bloco de números é gerado pelo script; o resto (conferência, "e daí?", limitações) é escrito.
10. **Testes** (no fim da tarefa, uma vez): cada regra pega a linha certa com o motivo certo, a ordem dos motivos, `bruto = limpo + rejeitado`, o limite para o processo, idempotência. CSVs mínimos em pasta temporária.
11. **PARADA 2:** mostrar ao Caio o relatório, a reconciliação com o número e o que ficou pendente. Commit só depois da aprovação (`feat:`).

## Saídas
| Saída | Onde | Conteúdo |
|---|---|---|
| tabela limpa | `<saida.pasta>/<tabela>` (ou `silver/clean/<tabela>`) | colunas tipadas, snake_case, derivadas, marcações, `_processado_em` (+ rastreio) |
| rejeitados | `<saida.pasta>/_rejected/<tabela>` | **colunas originais, como texto** + `_regra` + `_motivo` + `_processado_em` |
| relatório | `docs/limpeza_<base>.md` | reconciliação, regra, ação, linhas afetadas, %, motivo; conferência; "e daí?" |
| decisões | documento de decisões do projeto | `### <ID>. Título (data)` + o porquê, uma por regra |
| config | `config.yaml` e `config.example.yaml` | seção `limpeza` com a declaração |

## Checklist final
- [ ] Toda regra aplicada veio de uma linha aprovada do perfil e tem decisão registrada.
- [ ] `bruto = limpo + rejeitado` com os três números escritos no relatório, por tabela.
- [ ] % rejeitado abaixo do limite em todas as tabelas (ou processo parado e explicado).
- [ ] Linhas afetadas de cada regra = perfil (ou diferença explicada).
- [ ] Conferência por outro caminho (contagem e soma do dinheiro) e gabarito, se houver.
- [ ] Nenhum `fillna`/`dropna`/dedupe/filtro em silêncio; nenhum `DOUBLE` em dinheiro; nomes snake_case.
- [ ] Rodou duas vezes com o mesmo resultado.
- [ ] Testes passando (no fim, uma vez). Dados e `config.yaml` com caminho pessoal fora do git.


## Arquivos desta skill
- `modelos/limpar.py` — limpeza declarativa genérica (DuckDB, Parquet ou Delta), rejeitados, limite, reconciliação e bloco do relatório.
- `modelos/regras_config.yaml` — exemplo comentado da seção `limpeza` do config.
- `modelos/reconciliar.sql` — conferência por outro caminho, direto do bruto.
- `modelos/limpeza_base.md` — esqueleto do `docs/limpeza_<base>.md`.
- `modelos/decisao.md` — formato da entrada no documento de decisões.
- `referencias/padroes_regras.md` — catálogo de regras (rejeitar, corrigir, sinalizar) e como declarar cada uma.
- `referencias/armadilhas.md` — lições aprendidas na limpeza.
