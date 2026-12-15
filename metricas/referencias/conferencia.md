# Conferência das métricas: gabarito congelado, dois caminhos e exceções explicadas

Origem: `C:\Dashboard_Lakehouse\src\gold\reconcile.py` (commit 6a3b3c8), decisões G35, G40, G44 e a regra 3 do
`CLAUDE.md` do projeto ("os números têm que bater; diferença só com explicação registrada"). A metodologia geral de
validação (outro caminho, reconciliação, sanity check, viés) fica fora desta skill. Aqui fica o que é próprio das
métricas.

## 1. Congele o gabarito (G44)
- **Gabarito vivo não serve.** No projeto de origem, o painel passou a ler a exportação do lakehouse. Comparar com a
  pasta dele virou comparar a exportação com ela mesma: daria tudo igual mesmo com a gold errada. O gabarito precisa
  ser **independente** e **imutável**.
- Congele uma versão publicada (tag ou commit) numa pasta própria, fora do git (`data/gabarito/<versao>/`), e aponte
  `paths.gabarito` para ela. Extraia sem tocar no repositório de origem (somente leitura), sem pipe binário no
  PowerShell:
  ```
  New-Item -ItemType Directory -Force data\gabarito\v1
  git -C C:\REPO_DE_ORIGEM archive --format=tar -o "$PWD\data\gabarito\v1.tar" TAG caminho/da/pasta
  tar -xf data\gabarito\v1.tar -C data\gabarito\v1 --strip-components=N
  Remove-Item data\gabarito\v1.tar
  ```
  Por que `-o` e não `| tar`: o pipe do PowerShell pode corromper dados binários.
- **Confira a cópia**: cada arquivo igual ao blob do git na tag (e, se houver, ao sha256 do manifest de lá). Registre
  tag, commit e data no documento de decisões e os comandos no `CLAUDE.md` (num clone novo é preciso recriar).
- Gabarito ausente = conferência com código 1, nunca "passou".

## 2. Caminho 1: exportado × gabarito, linha a linha
- Expanda os formatos (se houver formato compacto) e compare **linha i com linha i, na ordem, valor a valor**, com o
  grão e as colunas. A ordem faz parte do contrato.
- **Igualdade exata, não tolerância** (G6/G40): `7 == 7.0` vale; booleano só é igual a booleano (no Python,
  `True == 1`). A ordem das colunas também conta.
- Mostre por arquivo: linhas no gabarito, exportadas, iguais, **iguais pela chave** (independentemente da posição:
  separa erro de VALOR de erro de ORDEM), nº de diferenças e a primeira diferença.
- Manifest: compare só as seções de conteúdo (períodos, parâmetros). Data, commit, versões e bytes mudam por definição.
- Arquivo novo, sem par no gabarito: confira pelo caminho 2 (refazendo o número por outro caminho).

## 3. Caminho 2: SQL próprio direto da silver
- Para cada gabarito fixo do config (`{nome, valor, casas}`), um SQL **escrito de novo**, direto da silver: sem as
  macros e sem as views da gold (refaça até os períodos). Se reaproveitasse o código da gold, a conferência seria
  circular.
- Mostre esperado × SQL próprio × gold, nas casas indicadas, com ✅/❌.
- Gabaritos típicos: KPIs principais da base inteira e do período mais usado, nº de lojas/clientes no recorte,
  variação contra o ano anterior, participação do maior segmento, totais de dinheiro.
- Uma série inteira (ex.: faturamento no tempo) pode ser refeita no grão inteiro (ponto × grupo × categoria) e
  comparada linha a linha.

## 4. Exceções explicadas
- Uma diferença só passa se estiver em `gold.conferencia.excecoes` (`verificacao` = nome do arquivo, `coluna` opcional, `decisao`, `motivo`) **e** registrada no
  documento de decisões com o porquê (ex., G35 na origem: um texto de descrição mudou de propósito).
- O motivo aparece no quadro ("explicada (...)"). Diferença sem exceção = código 1.
- Diferença com o gabarito por janela diferente (ex.: o relatório antigo somava uma semana incompleta a mais que a gold) não vira
  exceção: os dois números estão certos para as suas janelas, e a decisão diz qual vale onde (G1 na origem).
- Não ajuste a regra para o número bater. Investigue, explique e decida com o Caio.

## 5. Quadro de saída e relatório
- Terminal: o quadro do caminho 1, o resumo ("arquivos iguais X de Y; linhas iguais; diferenças sem explicação: 0"), o
  quadro do caminho 2 ("gabaritos N de N") e "Conferência OK" ou a contagem de problemas.
- Relatório `docs/validacao/<fase>.md` (formato da /validar): a primeira linha diz "tudo verde" ou o que precisa de
  atenção; depois o quadro, as exceções, os testes e o pico de memória.
- Rode a conferência no fim de toda rodada do pipeline (etapa `reconcile`). Ela só lê.
