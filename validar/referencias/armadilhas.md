# Armadilhas da /validar (vindas de episódios reais)

1. **Gabarito que virou cópia da própria saída.** O painel passou a ler a exportação nova; a pasta que servia de gabarito
   passou a ser cópia dela. Comparar ali daria tudo igual mesmo com a saída errada.
   - Regra: gabarito congelado numa versão fixa (tag), com integridade conferida por hash; se faltar, a conferência falha.
2. **Mesmo nome, janelas diferentes.** 29,39 × 29,38 de ticket: períodos 1–102 × 1–101. Os dois certos.
   - Regra: antes de marcar FALHA, conferir janela, universo e filtros das duas fontes; se a diferença for de definição,
     registrar a explicação (exceção + decisão) e manter cada número com o nome da sua fonte.
3. **Diferença de texto, não de número.** Uma descrição mudou ("do X" saiu porque o modelo passou a rodar em outro lugar).
   - Regra: toda diferença entra na tabela, mesmo de texto; passa só como EXPLICADA, com ID da decisão no config.
4. **Conferência circular.** Recalcular com as mesmas views/macros só confirma que o código roda igual duas vezes.
   - Regra: SQL próprio direto da fonte crua. Pode compartilhar só a fonte e os parâmetros.
5. **Tipo que muda o total.** Dinheiro em 2 casas fez a soma divergir centavos do CSV; 4 casas bateu.
   - Regra: no outro caminho, converter com o mesmo tipo da camada; arredondar só na exibição.
6. **Ruído de ponto flutuante.** Valores com 5,55E-17 no bruto; uma razão mudando no último bit entre rodadas por soma
   paralela de `DOUBLE`.
   - Regra: comparar na precisão publicada; somas em `DECIMAL`; idempotência por hash do conteúdo ordenado.
7. **Ordem × valor.** Um arquivo "diferente" podia ter os mesmos valores em outra ordem.
   - Regra: comparar na ordem (o contrato) e também pela chave (diagnóstico); dizer qual dos dois falhou.
8. **Igualdade frouxa.** `True == 1` passa em Python.
   - Regra: booleano nunca é igual a número; 7 = 7,0 sim.
9. **"Não mercadoria" como sujeira.** Rejeitar vendas reais de outro tipo (combustível, cupons) levaria a rejeição acima
   do limite e mudaria o total.
   - Regra: antes de aceitar uma rejeição grande, perguntar se é dado sujo ou regra de negócio (marcar com coluna e deixar
     a exclusão para a métrica).
10. **Calendário reconstruído.** A semana do arquivo não coincidia com `ceil(dia/7)`.
    - Regra: conferir a derivação de período contra a coluna original, nunca recalcular por fórmula sem checar.
11. **Lista de hoje no teste de ontem.** Atributo calculado depois da foto (lista, ranking, segmento) vaza o futuro. Na validação: refazer a regra na janela da foto e
    conferir que ela reproduz a lista de hoje na janela de hoje; senão, parar.
12. **Intervalo sem coerência.** Conferir `baixo ≤ ponto ≤ alto`, repetições válidas (ex.: 1.000 de 1.000) e que, com
    pesos iguais a 1, o bootstrap reproduz exatamente o ponto calculado no SQL.
13. **Partes que não fecham.** Segmentos que deveriam somar o "todos" e não somam por falta de linhas com zero.
    - Regra: grade completa (todo item × segmento, com zero) e checagem de soma em toda linha.
14. **Recorte vazio quebrando contrato.** Arquivo de período sem linhas saiu sem colunas e falharia no contrato.
    - Regra: testar o caso vazio (dados sintéticos) e garantir as colunas mesmo sem linhas.
15. **Afirmar sem rodar.** Validação escrita a partir do que "deveria" dar.
    - Regra: cada número da tabela veio de um comando que rodou; o comando fica na seção "Comandos" do relatório.
16. **Resultado contra a expectativa tratado como erro.** Um modelo perdendo da régua não é bug de validação.
    - Regra: a validação confere se o número está certo, não se é o desejado. Registrar e levar ao Caio.
