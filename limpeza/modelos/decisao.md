# Formato da entrada no documento de decisões

Uma entrada por regra (ou por grupo de regras do mesmo assunto), na seção da camada/fase, com o **próximo ID livre** do projeto (veja o índice do documento; se não houver padrão, use `L` de limpeza: L1, L2...). Se o documento tiver índice, acrescente uma linha nele também.

```markdown
### <ID>. <Título curto da regra> (<dd/mm/aaaa>)
- **Decisão:** <regra em uma frase, com a condição exata, ex.: `quantity = 0` → rejeitar, `_regra = quantity_zero`>.
- **Por quê:** <significado de negócio; número do perfil: n linhas (x%), US$ y; o que acontece se não fizer>.
- **Alternativa descartada:** <ex.: corrigir para 1; manter e sinalizar> — <por quê>.
- **Quem decidiu:** <Caio, na parada 2 do perfil> | <Claude, opção mais conservadora; revisar>.
- **Efeito esperado:** <linhas, %, dinheiro; abaixo do limite de 1%>.
```

## Exemplos (generalizados do lakehouse do Caio)

```markdown
### L3. Quantidade zero é rejeitada (dd/mm/aaaa)
- **Decisão:** `quantity = 0` → rejeitar, `_regra = quantity_zero`.
- **Por quê:** ~14 mil linhas (0,6%) somando só ~US$ 20: registro vazio, não venda. Metade delas é de produtos sem categoria.
- **Alternativa descartada:** manter e sinalizar — inflaria "itens por cesta" sem venda real.
- **Quem decidiu:** Caio, na revisão do perfil.
- **Efeito esperado:** ~14 mil rejeitadas, abaixo do limite de 1%.

### L4. Venda de outro tipo fica e é marcada (dd/mm/aaaa)
- **Decisão:** categorias de combustível, taxas e cupons → manter, `is_merchandise = false`.
- **Por quê:** são vendas reais (8% do faturamento), não sujeira; quem exclui é a métrica que pede só mercadoria. Rejeitar daria 1,8% e pararia o processo.
- **Quem decidiu:** Caio.
```

Decisão pequena tomada sozinho (sem estar na spec): registrar com "Quem decidiu: Claude" e avisar o Caio no fim da fase.
