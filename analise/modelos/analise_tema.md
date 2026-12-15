# Análise — <tema> (<data>)

> Projeto: <nome> · Base: <tabelas/camada lidas, versão ou carga> · Janela: <início–fim, último período completo>
> Parâmetros: `config.yaml` → `<seção>` · Semente: <n> · Status: rascunho | em revisão | aprovada pelo Caio em <data>

## 1. A decisão (preencher antes de abrir os dados)
| Item | Resposta |
|---|---|
| Pergunta | <ex.: se o CRM só consegue acionar N clientes, quem priorizar?> |
| Quem decide | <time / cargo> |
| Ação que muda com o resultado | <se X, faz A; se Y, faz B> |
| Restrição | <capacidade N, orçamento, nº de campanhas, atenção limitada a k itens> |
| Horizonte | <quando a ação acontece e quando se mede> |
| Sucesso medido por | <métrica da decisão, a mesma usada para comparar com a régua> |
| Fora do escopo | <o que esta análise não responde> |

## 2. Base usada
- Grão: <uma linha = …> · Unidade independente: <cliente / loja>
- Universo e filtros: <ex.: só itens de mercadoria, quantidade > 0>
- Cobertura: <ex.: atributo X só existe para 32% dos clientes; conclusões com X valem para essa parte>
- Origem dos números do perfil/limpeza: `docs/perfil_<base>.md`, `docs/limpeza_<base>.md`

## 3. Métricas usadas
Definições em `docs/metricas.md` (não repetir a fórmula aqui; só citar o nome).
| Métrica | Papel nesta análise | Observação |
|---|---|---|
| <nome> | principal / apoio / régua | <ex.: com 1 departamento, cestas = cestas que têm o departamento> |

## 4. Exploratória
- Distribuições (p10/p50/p90, não só média): <tabela>
- n por grupo e amostras pequenas marcadas (mínimo = <n do config>)
- Tempo e sazonalidade: <picos, eventos que caem só numa janela>
- Concentração: <top X% = Y% do valor>
- Relações entre variáveis candidatas: <ex.: correlação −0,75 entre risco e valor — afeta a ordem que combina as duas>

## 5. Régua (regra simples) e método
- Régua: <regra simples, ordem e desempate>
- Método: <modelo / regra / ranking> — por que é preciso além da régua
- Validação: corte em <foto/data>; escolha/treino só com dados até lá; medição em <janela depois>
- Comparação justa: <grupo de comparação; ajuste por faixa de atividade; outros controles>

## 6. Resultados
| Recorte / N | Método | Régua | Diferença | IC 95% | n | Lê-se |
|---|---:|---:|---:|---|---:|---|
| | | | | | | zero dentro / fora |

- Comparações múltiplas: <quantas; correção usada (Holm/BH) ou por que não muda a conclusão>
- Resultado contra a expectativa (se houver): <o que, por quê, com números>

## 7. E daí?
- **Conclusão:** <uma frase>
- **Ação recomendada:** <quem faz o quê, dentro de qual restrição>
- **Impacto estimado:** <ponto> (faixa: <pessimista = limite inferior> a <otimista>) — <teto ou estimativa?>
- **Próximo passo:** <ex.: campanha com grupo de controle para medir o efeito causal>
- **Limitações:**
  - não é causal (observacional) / <é causal porque houve grupo de controle>;
  - <cobertura, uma foto só, sem custo/margem/conversão, confusão residual, amostra pequena em X>.

## 8. Decisões registradas
| ID | Decisão | Quem | Onde |
|---|---|---|---|
| <G..> | <…> | Caio / Claude (pequena) | documento de decisões |

## 9. Reprodução
```powershell
.\venv\Scripts\Activate.ps1          # ativa o ambiente do projeto
python -m <modulo_da_analise>        # refaz a análise com os parâmetros do config
```
Validação: `docs/validacao/<tema>.md` (/validar).
