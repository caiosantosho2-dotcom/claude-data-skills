# Regras da camada de métricas: o porquê e as lições

Origem: `C:\Dashboard_Lakehouse` (commit 6a3b3c8), decisões G4, G10, G17, G24-G31, G34-G38, G50 e a seção "Grãos e
dimensões" do documento de decisões. Versões de referência: `duckdb==2.0.0`, `deltalake==1.6.6`, `jsonschema==4.26.0`.

## As regras, com o porquê
| Regra | Por quê | Como é garantida |
|---|---|---|
| Um SQL por tabela de métrica (`sql/gold/metrics/<nome>.sql`) | Cada número tem um endereço; revisar é ler um arquivo | Teste: todo SQL está em `METRICAS` e vice-versa |
| Toda razão por macro; nenhum `/` nos SQL de métricas (G24) | "Ticket médio" escrito em dois lugares diverge um dia. A macro é a definição; o comentário dela é o dicionário | Teste de texto (ignora comentários `--`) |
| Macro com `NULLIF` no denominador | Divisão por zero vira nulo ("sem dado"), não erro nem infinito | Teste das macros com caso à mão |
| Repetir a ordem das operações do gabarito | Em ponto flutuante, `a*b/c` ≠ `a/c*b` no último dígito, e a conferência é por igualdade | Conferência linha a linha |
| Métrica sem arredondar e em fração 0-1 (G25) | Arredondar duas vezes muda o número; a escala é decisão do contrato | O export arredonda; teste "exportado = round(gold)" |
| Percentual 0-100 vindo de código copiado (G17) | O código estatístico de origem trabalha em 0-100; mudar lá muda o resultado | Fica 0-100 em `models/`; ÷ 100 na exportação, num lugar só |
| Variações (`*_growth`) prontas na gold (G25) | Se o export calcula a variação, a conta mora fora da gold | O export só renomeia |
| Auxiliares com `_`, não gravadas (G26) | Etapas intermediárias grandes (todos os pares, por exemplo) não viram contrato nem ocupam o lake | Tipo `auxiliar`/`view` em `METRICAS` |
| Parâmetros em `gold.metricas` como variáveis (G27) | Mudar período ou limite não exige mexer em SQL; o número fica visível no config | `SET VARIABLE` + `getvariable`; tabelas pequenas (`config_period`) para listas com várias colunas |
| No SQL, só rótulos do contrato (`'todos'`) e valores do dado (`'Private'`) | São nomes, não regras | Revisão |
| Atributo definido uma vez (G30) | A ficha e o cubo mostravam o "mesmo" atributo; um lê do outro | Uma tabela calcula; as outras fazem `JOIN` nela |
| Uma definição de "dinheiro em risco" (G4) | O mesmo nome com duas contas é o erro mais caro num painel | Uma tabela é a única conta; a outra métrica parecida ganha OUTRO nome (ex.: `priority_score` só ordena) |
| Ordem das linhas é da exportação (G31) | A leitura Delta não garante ordem; guardar ordem na gold é ilusão | `ORDER BY` só nos SQL de `sql/gold/export/` |
| Somas de DOUBLE em `DECIMAL(38,12)` (G50) | A soma paralela muda de ordem e o último bit varia entre rodadas | Macro `exact_sum`; teste de gold idêntica entre rodadas |
| Grão declarado e conferido | Linha repetida infla o total sem ninguém ver | `conferir_grao` antes de gravar + teste |
| Checagem dentro do build | Invariantes de negócio ("todos = soma das partes", "participações somam 1") pegam erro de junção na hora | Tipo `checagem`: uma linha por problema para a gold |

## Exportação (G34, G36-G38)
- **Um SQL por arquivo** em `sql/gold/export/`: renomeia para o contrato (os nomes do consumidor podem ser em
  português; os da gold, em inglês), arredonda nas casas do dicionário e ordena como o contrato.
- **Ordenar pelo arredondado quando o gabarito ordenava pelo arredondado** (pelo apelido da coluna exportada). Onde o
  gabarito ordenava pelo valor cheio, ordene pelo cheio. Empates no arredondado trocam linhas de lugar e a conferência
  linha a linha acusa.
- **Arredondamento do Python × do DuckDB podem diferir no último dígito.** Se uma parte vem de Python (resultados de
  modelo), exporte com a MESMA expressão do exportador de referência (ex.: `round()` do Python), não com o DuckDB.
- **Arquivo de um período sem linha** ainda leva as colunas/estrutura do contrato (achado nos dados sintéticos: o
  exportador antigo gravava só as dimensões e o arquivo falhava no contrato).
- **Contrato** (JSON Schema 2020-12): `additionalProperties: false`, `required` com todas as colunas, frações com
  `minimum: 0, maximum: 1`, nulo permitido só onde faz sentido (ex.: sem ano anterior). Contrato copiado de outro
  projeto vai sem mudança (conferido byte a byte); contrato novo, gerado com as mudanças registradas.
- **Manifest**: versão do contrato, data, commit (+ "sujo"), versões Delta das fontes, `base_hash` (12 primeiros
  caracteres do sha256 das versões: muda quando a silver muda), etapas da rodada e, por arquivo, bytes, sha256 e linhas.
- **Pasta temporária + troca**: grava em `<destino>.tmp`, valida tudo, renomeia o destino para `.old`, a `.tmp` para o
  destino e apaga a `.old`. Erro = apaga a `.tmp`, código 1, destino intacto (teste).
- **Recusar gold velha**: o controle da gold guarda a versão da fonte principal lida; se a silver mudou depois, a
  exportação para e pede o build.
- **Orçamento de bytes** (ex.: 1,5 MB do que o navegador baixa na abertura) validado junto com o contrato.
- No `.gitignore`, `/export/` com a barra: sem ela, `sql/gold/export/` também some do git.

## Armadilhas técnicas
| Armadilha | Versão | O que fazer |
|---|---|---|
| `sum()` de inteiro devolve `HUGEINT`, que o Delta não grava | DuckDB 1.x/2.x | `gravar_duckdb` converte `HUGEINT` em `BIGINT` |
| `/` dentro de um comentário `--` reprova o teste se o teste não tirar comentários | qualquer | O teste remove o que vem depois de `--` |
| `1e-9`, `0.5` e outros literais no SQL | qualquer | Tolerância de ponto flutuante e constantes matemáticas podem; número de REGRA vai para o config |
| `window` como nome de coluna | DuckDB | Palavra reservada: use outro nome |
| Etapa de métricas estoura a memória | notebook com pouca RAM | `_item` enxuta materializada uma vez; `LIBERAR` faz `DROP` das auxiliares depois do último uso; contas pesadas (pares, redes) rodam um período por vez (`por_periodo`). Na origem: 279 s → ~80 s, pico 1.161 → ~1.000 MB |
| Modelos e métricas no mesmo processo | qualquer | Um processo por etapa; imports pesados dentro das funções da etapa |
| `SET VARIABLE` com tipo errado (ex.: inteiro lido como VARCHAR) | DuckDB | Declare o tipo: `SET VARIABLE x = ?::INTEGER` |
| Métrica que não soma somada de recortes menores (ticket, distintos) | qualquer | Calcule em cada recorte; a checagem "todos = soma" vale só para o que soma |
| Filtro com vários valores numa métrica que não soma | negócio | Defina com o Caio (G10: com 2+ departamentos, o card mostra "selecione um departamento") |

## Grão: documente numa tabela
No documento de decisões, uma tabela "Grãos": grão em palavras → chave → tabelas. Toda tabela nova entra nela e em
`METRICAS`; o teste reprova tabela gravada sem grão declarado.
