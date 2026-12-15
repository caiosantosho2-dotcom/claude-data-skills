---
name: validar
description: Confere números e resultados de qualquer etapa (perfil, limpeza, camadas, métricas, análise, modelo, painel) por cinco checagens - outro caminho, reconciliação com o bruto, gabarito externo, sanity check de negócio e vazamento/viés - e grava docs/validacao/TEMA.md com a tabela verificação/esperado/obtido/diferença/status/explicação e um veredito. Use quando o Caio disser "valida", "confere", "bate?", "esses números estão certos?", "reconcilia", "compara com o gabarito", "antes de entregar/commitar", "fecha a fase".
---

# /validar — conferir antes de confiar

## Objetivo
Provar, com números mostrados, que um resultado está certo — ou dizer onde não está. Item 7 do CLAUDE.md global: conferir por **outro caminho**, com sanity check de negócio. **Nunca dizer que bate sem mostrar o esperado, o obtido e a diferença.**

## Quando usar / quando não usar
- **Usar:** fim de qualquer fase ou análise; antes de commit de entrega; quando um número vai para painel, relatório ou post; quando um total "parece estranho".
- **Não usar:** para produzir a análise ou para calcular a margem de erro de uma comparação; aqui só se confere que ela existe e está coerente.

## Antes de começar (etapas anteriores)
Esta skill **não chama** outra skill. Ela **confere** se as etapas anteriores foram feitas. Se faltar alguma, **avisa o Caio e sugere qual rodar antes**. Se ele decidir seguir mesmo assim, siga e registre a limitação no relatório e no documento de decisões.

| Confere | Como | Se faltar |
|---|---|---|
| Há um resultado para conferir | relatório ou tabela da etapa (`docs/analise_*`, `docs/limpeza_*`, métricas, exportação) | perguntar o que validar |
| Etapas anteriores registradas | perfil e limpeza da base usada | avisar: sem elas, a reconciliação com o bruto fica limitada |

## Entradas
- Os números a conferir: relatório (`docs/analise_<tema>.md`, `docs/limpeza_<base>.md`), tabelas da camada, arquivos exportados.
- `CLAUDE.md` do projeto e documento de decisões (exceções já explicadas, gabaritos, limites).
- Seção de conferência do `config.yaml` (gabaritos com casas de comparação e exceções com motivo). Nunca ler `.env`/segredos.
- Fontes independentes: dado bruto, gabarito congelado (cópia que não muda), projeto anterior **somente leitura**.

## Passo a passo
1. **Inventário:** listar os números que importam (os que sustentam a decisão ou vão para fora), com origem (tabela/arquivo/coluna), grão e janela. Não validar tudo; validar o que decide.
2. **Plano de checagens** (`modelos/validacao_tema.md`, seção "Plano"): para cada número, qual das 5 checagens se aplica e qual a tolerância (padrão: **igualdade** na precisão publicada; tolerância só com motivo, ex.: último dígito por somar por outro caminho em `DOUBLE`).
   - **PARADA 1:** mostrar o plano ao Caio e esperar aprovação. Gabarito novo ou tolerância nova é decisão dele.
3. **(1) Outro caminho:** recalcular com SQL próprio direto da fonte mais crua possível, **sem reaproveitar** o código, as views ou as macros que geraram o número (senão é circular). Variações: outra agregação (somar por semana e comparar com o total), outra ordem de junção, cálculo à mão numa amostra pequena (2–3 unidades conhecidas). `modelos/conferencia.py` organiza isso.
4. **(2) Reconciliação com o bruto** (`modelos/reconciliacao.sql`): linhas de entrada = saída + rejeitados, por tabela e por motivo; somas de valor por período batem entre camadas (bruto = limpo + ajustes/rejeitados); partes somam o todo (segmentos = "todos"; com + sem = total); chave única no grão declarado.
5. **(3) Gabarito externo**, se existir: comparar com o gabarito congelado (nunca com uma cópia da própria saída). Diferença só passa se estiver **registrada com motivo** (lista de exceções no config + decisão no documento); senão, **FALHA**. Ver `referencias/checagens.md`.
6. **(4) Sanity check de negócio:** ordens de grandeza (ticket, itens por compra, % de desconto), sinais (desconto ≤ 0, quantidade > 0), totais plausíveis, faixas (proporções em 0–1, probabilidades somam o esperado), comparação com benchmark conhecido ou com o período anterior. Lista em `referencias/checagens.md`.
7. **(5) Vazamento e viés na análise:** dado posterior à foto (inclusive atributos e listas escolhidas depois), régua presente e mostrada, comparação justa (ajuste de confusão), unidade do bootstrap, comparações múltiplas, amostra pequena, sobrevivência/seleção, linguagem causal sem experimento.
8. **Idempotência e reprodutibilidade** (quando a saída é tabela/arquivo): rodar duas vezes dá o mesmo conteúdo, comparado **ordenado** pela chave (contagem + hash); semente fixa; versões travadas.
9. **Classificar cada linha:** `OK` (bate na precisão combinada), `EXPLICADA` (difere, com motivo registrado e ID da decisão), `FALHA` (difere sem explicação, ou não foi possível conferir). Diagnóstico de falha: separar erro de valor de erro de ordem (comparar também pela chave).
10. **Veredito:** `APROVADO` (só OK/EXPLICADA), `APROVADO COM RESSALVAS` (pendências que não mudam a decisão, listadas) ou `REPROVADO` (qualquer FALHA em número que decide).
    - **PARADA 2:** apresentar a tabela e o veredito. Uma FALHA não se "conserta" na validação: volta para a etapa de origem. Explicação nova para uma diferença é **decisão do Caio** e vai para o documento de decisões e para a lista de exceções do config.
11. Registrar no documento de decisões as decisões pequenas da validação (`### <ID>. Título (data)` + porquê).

## Saídas
- `docs/validacao/<tema>.md` — tabela `verificação | esperado | obtido | diferença | status | explicação`, comandos usados e veredito (`modelos/validacao_tema.md`).
- Script/SQL de conferência no projeto (ex.: `src/.../reconcile.py`, `sql/conferencia/`), para rodar de novo — conferência que só roda uma vez não protege a próxima mudança.
- Exceções explicadas em `config.yaml` (seção de conferência) quando o Caio aprovar.

## Ambiente
Seguir o CLAUDE.md global: DuckDB pelo Python com `memory_limit` e poucas threads; agregar no DuckDB e trazer só o resultado; um processo pesado por vez; comandos PowerShell com uma frase de porquê. Testes automáticos só no fim da tarefa, uma vez. Tabela Delta se lê como tabela, nunca pelos arquivos da pasta.

## Checklist final
- [ ] Cada número que decide tem pelo menos uma checagem por outro caminho, não circular.
- [ ] Reconciliação de linhas e de valor entre camadas, com rejeitados por motivo.
- [ ] Gabarito congelado e independente; toda diferença com motivo registrado ou marcada FALHA.
- [ ] Sanity check de negócio feito (grandeza, sinal, faixa, benchmark).
- [ ] Vazamento/viés conferidos (foto, régua, confusão, unidade, múltiplas comparações, causalidade).
- [ ] Toda linha da tabela mostra esperado, obtido e diferença — nenhum "bate" sem número.
- [ ] Veredito explícito e pendências listadas.

## Depois do veredito
Se `APROVADO`: commit da fase (`feat:`/`docs:`). Se `REPROVADO`: voltar à etapa que gerou o número, com a lista de falhas.

## Referências (ler quando precisar)
- `referencias/checagens.md` — as 5 checagens em detalhe, tolerâncias, gabarito e sanity checks.
- `referencias/armadilhas.md` — erros reais de conferência transformados em regras.
