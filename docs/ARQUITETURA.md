# Arquitetura

O compilador é o do Módulo 4 (léxico e tradução do Lab 3 com o sistema de
tipos do Lab 2), organizado em módulos, mais a extensão da Trilha A. As fases
2, 3 e 4 acontecem juntas, **em uma única passada** do parser LALR: cada ação
semântica verifica tipos e emite o MVP do trecho que acabou de reconhecer.

```
                 prog.uc
                    │
 ┌──────────────────▼──────────────────┐
 │ 1. LÉXICA          uc/lexico.py     │  + FOR, PLUS_ASSIGN, MINUS_ASSIGN,
 │    PLY lex: texto → tokens          │    TIMES_ASSIGN, DIV_ASSIGN
 └──────────────────┬──────────────────┘
                    │ tokens
 ┌──────────────────▼──────────────────┐
 │ 2. SINTÁTICA       uc/sintatico.py  │  + for_head, for_init, for_cond,
 │    PLY yacc (LALR), uma passada     │    for_passo, for_begin, for_test,
 │                                     │    op_comp; atrib fatorada de stmt
 │  ┌───────────────────────────────┐  │
 │  │ 3. SEMÂNTICA  (nas ações p_*) │  │  + condição do for é bool;
 │  │  uc/simbolos.py  escopos      │  │    op= só com operandos numéricos;
 │  │  uc/tipos.py     tipos        │  │    passo resolvido no escopo do for
 │  └───────────────┬───────────────┘  │
 │  ┌───────────────▼───────────────┐  │
 │  │ 4. GERAÇÃO DE MVP             │  │  + passo recortado e reemitido
 │  │  uc/gerador.py  backpatching  │  │    (Gerador.cortar / reemitir);
 │  │                 rótulos       │  │    op= com CRVI pelo temp do bloco
 │  └───────────────────────────────┘  │
 └──────────────────┬──────────────────┘
                    │ código MVP
 ┌──────────────────▼──────────────────┐
 │ 5. EXECUÇÃO        uc/mepa.py       │  roda mepa/mepa_pt.py (MEPA 5.0)
 └─────────────────────────────────────┘

 uc/arvore.py  captura a árvore sintática durante o parse (só para --arvore)
 uc/cli.py     linha de comando: uma opção de inspeção por fase
 uc/erros.py   CompileError(linha, fase, mensagem) — para no primeiro erro
```

## Módulos

| Arquivo | Responsabilidade |
|---|---|
| `uc/lexico.py` | Regras de tokens do PLY. Erros léxicos levantam `CompileError` (fase "léxico"). `listar_tokens` alimenta `--tokens`. |
| `uc/sintatico.py` | Gramática LALR com as ações semânticas e de geração. Guarda o estado de uma compilação em `Estado` (pilhas de blocos, `if`, laços, `for`, acessos a arranjo), recriado a cada `compilar()`. |
| `uc/simbolos.py` | `Env` encadeado por escopo, `Simbolo` com offset absoluto e linhas de uso (para `--tabela`). |
| `uc/tipos.py` | `int`, `float`, `char`, `bool`, `Array`, `Pointer`, `Record` com larguras; compatibilidade de atribuição e tipo resultante de operações. |
| `uc/gerador.py` | Lista de instruções com rótulos pendentes (o MEPA 5.0 não aceita rótulo sozinho na linha), desvios marcados e `backpatch`. `cortar`/`reemitir` existem para o passo do `for`. |
| `uc/arvore.py` | Envolve o `callable` de cada produção depois de `yacc.yacc()` para montar a árvore a partir de `p.slice`, sem tocar nas funções `p_*`. |
| `uc/mepa.py` | Executa uma listagem no interpretador de `mepa/` e interpreta o resultado: o MEPA sempre sai com código 0, então o sucesso é a última linha do stderr `N instruções executadas`. |
| `uc/cli.py` | `python uc.py` e as opções `--tokens --arvore --tabela --run --fases`. |

## Onde a extensão mexe em cada fase

| Fase | `for` | `+= -= *= /=` |
|---|---|---|
| Léxica | palavra reservada `for` → `FOR` | quatro tokens novos |
| Sintática | `for_head stmt`, com dois marcadores ε (`for_begin`, `for_test`) que dão pontos de ação no meio da regra | `atrib → lhs op_comp bool`; `op_comp` reduz entre o alvo e o lado direito |
| Semântica | condição `bool`; o passo é analisado antes do corpo, no escopo do `for` | operandos numéricos; resultado compatível com o alvo |
| Geração | `L1`/`DSVF`/`DSVS` como no `while`; passo recortado ao fim do cabeçalho e reemitido no fim do corpo | carrega o valor atual (`CRVL`, ou `CRVI` pelo temp), opera, grava (`ARMZ`/`ARMI`) |

## Decisões de projeto

1. **Base antes da extensão.** Primeiro o compilador foi deixado igual ao de
   referência nos 13 programas do corpus (mesmo MVP, normalizado) e nos 7
   erros; só depois a trilha. Assim, uma regressão causada pela extensão
   aparece em `tests/test_referencia.py`.
2. **O `for` vira o MVP do `while`.** Em vez de pular o passo na primeira
   volta (layout clássico, com dois desvios a mais por iteração), o código do passo é
   movido para depois do corpo. Resultado: o mesmo MVP do `while` equivalente,
   verificável com `diff`.
3. **Composta indireta pelo temp.** Reescrito como `a[i] = a[i] + e`, o
   `a[i] += e` calcularia o endereço de `a[i]` duas vezes; em vez disso, o
   endereço é calculado uma vez, vai para o temp do bloco e é lido com `CRVI`
   e gravado com `ARMI`.
4. **Temp em offset absoluto.** O compilador de referência calcula o offset do
   temp de blocos internos de forma relativa e pode sobrescrever variáveis;
   aqui o temp de cada bloco fica no offset absoluto logo depois das suas
   declarações (`test_escrita_indireta_depois_de_bloco_aninhado`).
5. **Árvore sem alterar as ações.** A captura para `--arvore` envolve as
   produções já construídas pelo PLY, então ligá-la ou não nunca muda o código
   gerado.
