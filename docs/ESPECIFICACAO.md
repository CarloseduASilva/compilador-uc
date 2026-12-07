# Especificação da extensão — Trilha A

Duas construções novas na linguagem µC, cada uma atravessando as quatro fases do
compilador (léxica, sintática, semântica e geração de código MVP):

1. o comando **`for (init; cond; passo) corpo`**;
2. a **atribuição composta** `x += e`, `x -= e`, `x *= e`, `x /= e`.

Tudo o que não aparece aqui é a linguagem µC do Módulo 4, inalterada: o
compilador gera, para os 13 programas válidos do corpus, as mesmas instruções
MVP do compilador de referência — comparadas sem comentários e indentação, com
rótulos renumerados e sem o `CONV` de `float`, que o MEPA 5.0 não tem
(`tests/test_referencia.py`). Há duas divergências intencionais de código: o
temp de cada bloco em offset absoluto (`docs/ARQUITETURA.md`, decisão 4) e o
`break`, que libera os blocos que abandona (4.3).

---

## 1. Léxico

| Token | Lexema | Observação |
|---|---|---|
| `FOR` | `for` | palavra reservada: `for` deixa de ser um identificador válido |
| `PLUS_ASSIGN` | `+=` | um único token; `+ =` (com espaço) são dois tokens e dá erro de sintaxe |
| `MINUS_ASSIGN` | `-=` | idem |
| `TIMES_ASSIGN` | `*=` | idem |
| `DIV_ASSIGN` | `/=` | idem |

No PLY, regras-string são ordenadas pelo tamanho da expressão regular e vêm
antes dos literais de um caractere, então `x+=1` é sempre `ID PLUS_ASSIGN NUM`,
nunca `ID '+' ASSIGN NUM`.

## 2. Sintaxe

```
stmt      → for_head stmt
          | atrib ';'
          | … (demais comandos do µC, inalterados)

atrib     → lhs '=' bool
          | lhs op_comp bool
op_comp   → '+=' | '-=' | '*=' | '/='

for_head  → FOR '(' for_init ';' for_begin for_cond ';' for_test for_passo ')'
for_init  → atrib | ε
for_cond  → bool  | ε              (ε equivale a true)
for_passo → atrib | ε
for_begin → ε                      (marcador: rótulo de início do laço)
for_test  → ε                      (marcador: desvio de saída; início do passo)
```

- `atrib` foi fatorada de `stmt` (sem o `;`) para ser reaproveitada em
  `for_init` e `for_passo`.
- `lhs` é qualquer l-value do µC: variável, `a[i]…`, `r.campo` ou `#p`.
- Qualquer das três partes do `for` pode ser omitida: `for (;;)` é um laço
  infinito, do qual se sai com `break`.
- A gramática continua **sem conflitos** no PLY (`test_gramatica_sem_conflitos`);
  o `if`/`else` segue resolvido pela precedência `IFX` < `ELSE`.

## 3. Semântica

| Regra | Mensagem de erro |
|---|---|
| A condição do `for` tem de ser `bool`. Condição omitida vale `true`. | `linha N: erro semântico: a expressão não tem valor booleano` (a mesma do `while`) |
| `init` e `passo` são atribuições comuns: mesmas regras de declaração e de tipos. | `variável x não declarada`, `tipos T1 e T2 são incompatíveis` |
| `init`, `cond` e `passo` são resolvidos no escopo **onde o `for` está**. Uma variável declarada no corpo não afeta o passo. | — |
| `break` no corpo sai do `for` mais interno. | `break fora de um laço` (fora de qualquer laço) |
| `x op= e` exige os dois operandos numéricos e o resultado compatível com `x`, como em `x = x op e`. | `tipos T1 e T2 são incompatíveis` |

Exemplos (todos em `exemplos/erros/`):

```
for (i = 10; i; i -= 1)      → linha 4: erro semântico: a expressão não tem valor booleano
for (i = 0, i < 3; i += 1)   → linha 4: erro sintático: token inesperado ','
achou += 1;   (achou: bool)  → linha 5: erro semântico: tipos bool e int são incompatíveis
for (i = 0; i < 3; k += 1)   → linha 4: erro semântico: variável k não declarada
```

## 4. Tradução para MVP

### 4.1 `for`

`for (I; C; P) S` gera **o mesmo MVP** que o `while` equivalente
`I; while (C) { S P; }`:

```
    <I>
L1: <C>             ; C omitida: CRCT 1
    DSVF L2         ; remendado no fim (backpatch), junto com os break
    <S>             ; se S é um bloco, <P> entra antes do DMEM desse bloco
    <P>             ; se S não é um bloco, <P> entra logo depois de S
    DSVS L1
L2: …
```

Como é feito em uma única passada:

1. **`for_begin`** cria `L1`, marca-o para a próxima instrução e empilha um
   contexto de laço `{begin: L1, exits: []}` — a mesma pilha do `while` e do
   `do-while`, por isso o `break` do `for` usa a mesma regra dos outros laços
   (ver 4.3).
2. **`for_test`** emite `CRCT 1` se a condição foi omitida, emite o `DSVF` com
   destino pendente (entra em `exits`) e anota onde começa o código do passo.
3. **`for_head`**, ao reconhecer o `)`, **recorta** do código tudo o que veio
   depois daquela anotação: é o passo, que o parser já analisou e gerou na
   ordem do texto. O recorte é seguro porque o passo é uma atribuição — não
   tem rótulos nem desvios pendentes (`Gerador.cortar` verifica isso).
4. **Reemissão:** se o corpo é um bloco, o passo é reemitido no fechamento
   desse bloco, antes do `DMEM`, exatamente onde o `while` reescrito o teria.
   O bloco é reconhecido como corpo do `for` porque, quando o `{` é reduzido,
   o símbolo no topo da pilha do parser é `for_head`. Se o corpo não é um
   bloco, o passo é reemitido logo depois do comando.
5. Rótulos pendentes (por exemplo, o fim de um `if` que termina o corpo) se
   prendem à primeira instrução do passo, como no `while`.
6. **`stmt → for_head stmt`** emite `DSVS L1`, cria `L2` e remenda todos os
   desvios de saída para `L2`.

Exemplo real — `for (i = 0; i < 4; i += 1) s += i;` (corpo sem bloco):

```
L1: CRVL 0,0   ; i          ← condição
    CRCT 4
    CMME
    DSVF L2
    CRVL 0,4   ; s          ← corpo: s += i
    CRVL 0,0   ; i
    SOMA
    ARMZ 0,4   ; s
    CRVL 0,0   ; i          ← passo, reemitido depois do corpo
    CRCT 1
    SOMA
    ARMZ 0,0   ; i
    DSVS L1
L2: …
```

**Propriedade verificada** (`tests/test_equivalencia.py`): com corpo em bloco,
`for (I; C; P) { S }` e `I; while (C) { S P; }` geram MVP idêntico, byte a
byte, incluindo numeração de rótulos e offsets — em `soma_for.uc`/`soma_while.uc`
e em seis pares de regressão (`for` aninhado, `if` e `if-else` no fim do corpo,
bloco interno e `do-while` como último comando, `for(;;)` com `break`).

**Exceções** (corretas, mas textualmente diferentes do `while` reescrito):

- **Passo indireto** (`a[0] += 1`): o endereço do alvo vai para o temp do bloco
  que contém o `for`; no `while` reescrito iria para o temp do corpo. Muda o
  offset do temp, não o resultado.
- **Corpo que redeclara a variável do passo**
  (`for (i = 0; i < 3; i += 1) { int i; … }`): o passo incrementa o `i` de
  fora, como em C. Reescrito como `while`, o `i += 1` ficaria no escopo do
  corpo e incrementaria o `i` de dentro — o laço não terminaria.

### 4.2 Atribuição composta

`x op= e` gera o mesmo código que `x = x op e`, mas o endereço de um alvo
indireto é calculado **uma vez só**:

| Alvo | MVP |
|---|---|
| escalar | `CRVL 0,x` · `<e>` · `instr` · `ARMZ 0,x` |
| `a[i]`, `r.campo`, `#p` | `<endereço>` · `ARMZ 0,temp` · `CRVI 0,temp` · `<e>` · `instr` · `ARMI 0,temp` |

`instr` é `SOMA`, `SUBT`, `MULT` ou `DIVI`. O valor atual é carregado quando o
operador é reconhecido (`op_comp`), antes do lado direito — por isso a ordem na
pilha do MEPA fica `valor_atual, e`, a mesma de `x op e`.

`CRVI` (carga indireta) já existia no MEPA; o temp é a célula de 4 posições
que todo bloco reserva logo depois das suas declarações.

Exemplo real — `a[i] -= 2;` com `a: int[3]` em 0, `i` em 12 e temp em 16:

```
CREN 0,0     ; &a[0]
CRVL 0,12    ; i
INDX 4
ARMZ 0,16    ; temp <- endereço
CRVI 0,16    ; valor atual via temp
CRCT 2
SUBT
ARMI 0,16    ; grava via temp
```

### 4.3 `break` libera os blocos que abandona (correção da base)

Um bloco reserva memória ao entrar (`AMEM` das declarações e do temp) e a
devolve no `DMEM` do fecho. Um `break` dentro de blocos aninhados no laço
pula esses `DMEM`; sem correção, cada saída por `break` deixava memória
presa, e um programa válido que saísse ~1000 vezes por `break` estourava a
pilha do MEPA. Agora o `break` emite, antes do desvio, um `DMEM` com o tamanho
de todos os blocos abertos dentro do laço:

```
{ while (true) { int x; { int y; break; } } }

    DMEM 16    ; break: libera os blocos que deixa (x + temp, y + temp)
    DSVS L2    ; break
```

O tamanho já é conhecido em uma passada, porque as declarações de um bloco
vêm antes dos seus comandos. Vale para `while`, `do-while` e `for` (a mesma
regra), então a equivalência `for` × `while` continua. O compilador de
referência não emite desvio nenhum para o `break`; nenhum programa do corpus
usa `break`, então a conformidade da seção 1 não muda
(`tests/test_regressao.py`, `TestBreakLiberaBlocos`).
