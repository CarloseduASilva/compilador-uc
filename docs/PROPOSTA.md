# Proposta de trilha

ECOI2219 Compiladores · Módulo 5

**Equipe:** Carlos Eduardo Abreu da Silva, Eduarda Zorzete, Gabriel Bragança
de Oliveira e Vinícius Pereira dos Santos.

> Esta página não foi entregue no fim do Sprint 1. Foi redigida no Sprint 4,
> no formato pedido na Seção 3 do enunciado, para registrar o escopo que a
> equipe seguiu e confrontá-lo com o que foi entregue (seção 5 abaixo).

## 1. Trilha escolhida

**Trilha A — estender a linguagem**, com o comando `for` e a atribuição
composta (`+= -= *= /=`).

As duas construções são açúcar sintático, que não alteram o alvo: cabem nas
quatro semanas sem reestruturar a geração de código, e ainda assim atravessam
todas as fases do compilador. O `for` também tem um problema de tradução
real — o passo vem antes do corpo no texto, mas executa depois —, que é o
tipo de decisão que a disciplina quer ver explicada.

## 2. Escopo mínimo

O que estaria pronto mesmo se o tempo apertasse:

- compilador base conforme ao corpus: os 13 programas válidos geram o mesmo
  MVP do compilador de referência e os 7 de erro são rejeitados;
- o comando `for (init; cond; passo) corpo` nas quatro fases (léxico,
  sintaxe, semântica e geração), executando no MEPA com resultado correto;
- testes automatizados do `for` e do corpus, com instruções no README.

## 3. Escopo desejado

O que a equipe pretendia entregar se tudo corresse bem:

- atribuição composta `+= -= *= /=` em todos os alvos do µC: variável,
  `a[i]`, `r.campo` e `#p`;
- `for` com qualquer das três partes omitida, e `break` dentro dele;
- o `for` gerando exatamente o mesmo MVP do `while` equivalente, conferível
  com `diff`;
- especificação da extensão (gramática e semântica) documentada;
- exibição de cada fase na linha de comando (tokens, árvore, tabela de
  símbolos, MVP e execução), para a demonstração.

Fora do escopo: declaração de variável no cabeçalho
(`for (int i = 0; …)`), `continue` e recuperação de erros.

## 4. Riscos

| Risco | O que a equipe faria |
|---|---|
| A base dos Labs 2 e 3 não passar no corpus | Sprint 1 inteiro dedicado à conformidade antes de tocar na trilha. |
| Gerar o passo do `for` depois do corpo numa tradução de uma passada | Plano B: layout com desvios que pulam o passo, mais simples e com dois desvios a mais por volta. |
| Ambiguidade nova na gramática LALR | Teste automatizado de "gramática sem conflitos" desde o início. |
| Alvo indireto na composta (`a[i] += e`) calcular o endereço duas vezes | Guardar o endereço no temp do bloco e usar `CRVI`/`ARMI`, que o MEPA já tem. |
| Falta de tempo no fim do semestre | Entregar o escopo mínimo (`for`) completo antes de começar a composta. |

## 5. O que foi entregue

| Item | Situação |
|---|---|
| Conformidade com o corpus | entregue (`tests/test_corpus.py`, `tests/test_referencia.py`) |
| `for` nas quatro fases | entregue (`tests/test_for.py`) |
| Atribuição composta nos quatro alvos | entregue (`tests/test_compostas.py`) |
| `for` com partes omitidas e `break` | entregue |
| MVP do `for` idêntico ao do `while` | entregue, em 7 pares (`tests/test_equivalencia.py`) |
| Especificação documentada | entregue (`docs/ESPECIFICACAO.md`) |
| Fases na linha de comando | entregue (`--tokens`, `--arvore`, `--tabela`, `--run`, `--fases`) |

O risco do passo do `for` se resolveu sem o plano B: o código do passo é
recortado no fim do cabeçalho e reemitido no fim do corpo
(`docs/ARQUITETURA.md`, decisão 2). O que ficou fora do escopo está em
"Limitações conhecidas", no README.
