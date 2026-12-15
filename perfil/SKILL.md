---
name: perfil
description: Faz o perfil de uma base de dados antes de qualquer limpeza (grão e chave provados, cobertura, nulos, zeros, negativos, outliers, valores estranhos, órfãos entre tabelas e significado de negócio) e termina com a tabela de "Regras candidatas". Use quando o Caio disser "conhecer a base", "fazer o perfil", "perfil da bronze", "olhar os dados antes de limpar", "o que tem nessa base?", "quais regras de limpeza?", "chegou base nova" ou antes de escrever qualquer regra de qualidade.
---

# /perfil — conhecer a base antes de limpar

**Objetivo:** descrever cada tabela com números (o que é uma linha, o que cobre, o que tem de estranho) e transformar isso numa lista de **regras candidatas** com a quantidade de linhas afetadas. A regra nasce do dado, não do palpite.

Regras gerais do Caio: `~/.claude/CLAUDE.md` (modo de trabalho, segurança, ambiente). Regras do projeto: `CLAUDE.md` e documento de decisões do projeto. Se divergirem desta skill, valem as do projeto.

## Quando usar / não usar
- **Usar:** base nova; arquivo novo numa base conhecida; antes de escrever regras de limpeza (silver); quando um número "estranho" aparecer e ninguém souber de onde vem.
- **Não usar:** para limpar, para análise de negócio ou para conferir um resultado pronto: esta skill só lê e descreve.
- O perfil **só lê**. Não grava tabela, não altera dado, não corrige nada.

## Antes de começar (etapas anteriores)
Esta skill **não chama** outra skill. Ela **confere** se as etapas anteriores foram feitas. Se faltar alguma, **avisa o Caio e sugere qual rodar antes**. Se ele decidir seguir mesmo assim, siga e registre a limitação no relatório e no documento de decisões.

É a primeira etapa do fluxo `/perfil` → `/limpeza` → `/analise` → `/validar`: não depende de nenhuma.
- Recomendado: saber qual decisão a base vai apoiar (orienta o que olhar com mais cuidado). Se ninguém disse, pergunte.

## Entradas
1. A **decisão** que a base vai apoiar (pergunte se não estiver no `CLAUDE.md` do projeto: sem isso não dá para julgar o que é "estranho").
2. Onde estão os dados (CSV, Parquet, Delta) e o nome da base (`<base>`, usado nos arquivos de saída).
3. Do projeto: `config.yaml` (limites do DuckDB, caminhos), dicionário de dados se existir, **gabarito externo** se existir (relatório de qualidade, totais de outro sistema).

## Restrições de ambiente (notebook com pouca memória)
- DuckDB pelo Python, com `memory_limit` e `threads` do config (padrão `1GB` e `2`) e `SET enable_progress_bar = false`.
- Contar e agregar no DuckDB. **Nunca** carregar tabela grande inteira no pandas; amostra só para olhar.
- Uma consulta pesada por vez. Contagem distinta numa tabela enorme: em faixas (`chave % 10`) se estourar memória.
- Tabela Delta se lê pelo `_delta_log` (`DeltaTable(...).to_pyarrow_dataset()` ou a função do projeto), nunca pelos `.parquet` da pasta.
- Instruções ao Caio: comandos PowerShell, com uma frase do porquê.

## Passo a passo
1. **Entender a decisão e a base.** Ler `CLAUDE.md`, documento de decisões e dicionário. Listar tabelas, tamanho dos arquivos e colunas esperadas.
2. **Plano.** Mostrar ao Caio: tabelas que entram, ordem (menor para maior), consultas previstas, gabarito que será usado. **PARADA 1: esperar aprovação.**
3. **Ler tudo como texto** (`all_varchar = true` no CSV, ou a bronze se ela já for texto). Tipo é inferido medindo, não presumido.
4. **Perfil automático por coluna** com `modelos/perfil.py` (uma coluna por vez, só agregações): nulos, vazios, distintos, mín/máx, % que converte para número e para data, negativos, zeros, quantis, comprimento, top valores.
5. **Grão e chave** de cada tabela: dizer em palavras o que é uma linha e **provar** com `count(*) = count(DISTINCT chave)` e chave sem nulo. Duplicata exata contada à parte. Ver `modelos/perfil_consultas.sql` (blocos 1 a 3).
6. **Cobertura:** período (mín/máx de data), entidades distintas (clientes, lojas, produtos), buracos no tempo.
7. **Valores estranhos com significado de negócio:** negativos, zeros, outliers e textos de "sem informação". Para cada um, perguntar **o que significa no negócio** antes de chamar de erro (devolução? cupom? brinde? outra unidade de medida?). Cruzar com outra coluna para explicar (ex.: outlier só em uma categoria). Ver `referencias/catalogo_verificacoes.md`.
8. **Relações entre tabelas:** órfãos de chave nos dois sentidos, cardinalidade (1 cesta = 1 cliente, 1 loja, 1 dia?).
9. **Gabarito externo:** se existir, comparar contagens e totais. Diferença só com explicação.
10. **Salvar as consultas** em `sql/perfil/<tabela>.sql` no projeto (adaptadas de `modelos/perfil_consultas.sql`), para o perfil ser reproduzível.
11. **Escrever `docs/perfil_<base>.md`** a partir de `modelos/perfil_base.md`: tudo com número, cada seção termina em conclusão.
12. **Perguntas para o dono do dado** e **Regras candidatas** (formato abaixo). **PARADA 2: o Caio revisa o perfil, responde as perguntas e aprova, corta ou muda cada regra candidata.**
13. Registrar no documento de decisões do projeto as decisões que o Caio tomou na parada 2 (`### <ID>. Título (data)` + o porquê).

## Saídas
| Arquivo (no projeto) | Conteúdo |
|---|---|
| `docs/perfil_<base>.md` | grão, cobertura, perfil por coluna, relações, significado de negócio, comparação com gabarito, perguntas, regras candidatas |
| `sql/perfil/*.sql` | as consultas que geraram cada número |
| notebook (opcional) | se o projeto usar notebook de perfil: consulta, resultado e conclusão juntos |

**A tabela "Regras candidatas"**, exatamente com estas colunas:

| tabela | coluna | problema | linhas afetadas | % | regra proposta | ação |
|---|---|---|---|---|---|---|

- `ação` é uma de: **rejeitar**, **corrigir**, **manter e sinalizar**.
- Linhas com 0 casos que valem como guarda para cargas futuras entram também (ação "rejeitar", 0 linhas): viram regra e teste.
- O que o perfil confirmou como correto (chave única, 0 órfãos) entra numa lista "Vira teste automático", não como regra.

## Checklist final
- [ ] Cada tabela tem grão em palavras **e** a prova numérica da chave (linhas = distintos, 0 nulos).
- [ ] Toda coluna tem tipo inferido com % que converte, nulos, distintos, mín/máx.
- [ ] Todo negativo, zero e outlier tem uma hipótese de significado de negócio (ou virou pergunta).
- [ ] Órfãos entre tabelas contados nos dois sentidos.
- [ ] Comparado com o gabarito, se existir, com as diferenças explicadas.
- [ ] Regras candidatas com linhas e % reais (não estimadas) e a ação proposta.
- [ ] Consultas salvas em `sql/perfil/`; nada foi gravado nos dados.
- [ ] Nenhum `.env`, `secrets.toml` ou chave lido.


## Arquivos desta skill
- `modelos/perfil.py` — perfil automático por coluna (DuckDB, pouca memória), saída em Markdown.
- `modelos/perfil_consultas.sql` — consultas de grão, chave, duplicatas, cobertura, valores estranhos e órfãos.
- `modelos/perfil_base.md` — esqueleto do `docs/perfil_<base>.md`.
- `referencias/catalogo_verificacoes.md` — o que verificar por tipo de coluna e como interpretar.
- `referencias/armadilhas.md` — lições aprendidas (ler só quando for escrever conclusões ou regras).
