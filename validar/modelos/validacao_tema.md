# Validação — <tema> (<data>)

> Resumo em 2 linhas: <o que foi conferido e o veredito, com o número principal>.
> Escopo: <fase/análise/arquivo> · Origem dos números: <relatório, tabelas, arquivos> · Commit/carga: <id>
> Fontes independentes: <bruto, gabarito congelado (caminho, tag/versão, integridade), projeto anterior (somente leitura)>

## Plano (aprovado pelo Caio em <data>)
| Número | Origem (tabela/arquivo.coluna) | Grão / janela | Checagens | Tolerância |
|---|---|---|---|---|
| <ticket médio> | <metrics/x.ticket> | período | 1, 3, 4 | igualdade em 4 casas |

## Resultado
Status: `OK` = bate na precisão combinada · `EXPLICADA` = difere com motivo registrado · `FALHA` = difere sem motivo ou não conferível.

| # | Verificação | Checagem | Esperado | Obtido | Diferença | Status | Explicação |
|---:|---|---|---:|---:|---:|---|---|
| 1 | Linhas: bruto = limpo + rejeitados (tabela X) | 2 reconciliação | 2.595.732 | 2.581.266 + 14.466 | 0 | OK | |
| 2 | Valor por período: bruto = limpo + ajustes (102 períodos) | 2 reconciliação | máx. 0,00 | máx. 0,00 | 0,00 | OK | |
| 3 | Ticket médio, base inteira | 1 outro caminho + 3 gabarito | 29,3813 | 29,3813 | 0 | OK | |
| 4 | <texto do arquivo X> | 3 gabarito | <publicado> | <novo> | texto | EXPLICADA | <ID da decisão>: <motivo> |
| 5 | Partes somam o todo (segmentos = "todos") | 2 reconciliação | 0 diferenças | 0 | 0 | OK | |
| 6 | Ticket entre US$ <a> e <b> | 4 sanity | faixa | <valor> | dentro | OK | |
| 7 | Nada posterior à foto no teste | 5 vazamento | 0 colunas | 0 | 0 | OK | |

## Detalhe por checagem
### 1. Outro caminho
- Como foi recalculado (fonte, sem reaproveitar código/views/macros de origem): <…>
- Cálculo à mão numa amostra: <unidade X: a, b, c → resultado> = <saída>

### 2. Reconciliação
<contagens por tabela e por motivo; somas por período; chave única>

### 3. Gabarito
- Gabarito: <caminho>, congelado em <tag/data>, integridade <n de n hashes>.
- Arquivos iguais: <a de b>; linhas: <c de d>; diferenças explicadas: <lista de IDs>; sem explicação: <0>.

### 4. Sanity check de negócio
<grandezas, sinais, faixas, benchmark, comparação com o período anterior>

### 5. Vazamento e viés
<foto e janelas; régua mostrada; ajuste de confusão; unidade do bootstrap; múltiplas comparações; amostra pequena; linguagem causal>

### Idempotência / reprodutibilidade (se aplicável)
<duas rodadas: contagem + hash por tabela, comparadas ordenadas pela chave; semente; versões>

## Veredito
**<APROVADO | APROVADO COM RESSALVAS | REPROVADO>** — <uma frase com o porquê>.

## Pendências e pontos para o Caio
- <diferença nova que precisa de decisão; tolerância proposta; checagem que não foi possível>

## Comandos
```powershell
.\venv\Scripts\Activate.ps1      # ativa o ambiente do projeto
python -m <modulo_de_conferencia> # refaz a conferência; sai com 1 se houver FALHA
```
