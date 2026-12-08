# Compilador µC → MVP — Módulo 5, Trilha A

ECOI2219 Compiladores · Projeto do Módulo 5.

Compilador da linguagem µC para a máquina virtual MEPA (MVP), em Python com
PLY, estendido com duas construções que atravessam todas as fases:

- o comando **`for (init; cond; passo) corpo`**, traduzido para exatamente o
  mesmo código MVP do `while` equivalente;
- a **atribuição composta** `+= -= *= /=`, em variáveis, arranjos, campos de
  registro e ponteiros.

A especificação está em [`docs/ESPECIFICACAO.md`](docs/ESPECIFICACAO.md) e a
organização do código em [`docs/ARQUITETURA.md`](docs/ARQUITETURA.md); a
proposta de trilha (escopo e riscos) em [`docs/PROPOSTA.md`](docs/PROPOSTA.md).

```
$ python uc.py exemplos/crivo.uc --run --entrada 30
2
3
5
…
29

(1370 instruções executadas pelo MEPA)
```

## Requisitos e instalação

- Python 3.10 ou mais novo
- PLY 3.11 (única dependência externa)

O interpretador MEPA 5.0 já vem na pasta `mepa/`.

Windows (PowerShell):

```powershell
git clone <url-do-repositório> compilador-uc
cd compilador-uc
python -m pip install -r requirements.txt
python -m unittest
```

Linux/macOS:

```bash
git clone <url-do-repositório> compilador-uc
cd compilador-uc
python3 -m pip install -r requirements.txt
python3 -m unittest
```

## Uso

```
python uc.py prog.uc                     # imprime o código MVP
python uc.py prog.uc -o prog.mepa        # grava o MVP em arquivo
python uc.py prog.uc --run               # compila e executa no MEPA
python uc.py prog.uc --run --entrada 30  # valores para os read(...) ("3,4" para dois)
```

Inspeção de cada fase:

| Opção | Fase | Mostra |
|---|---|---|
| `--tokens` | léxica | os tokens de cada linha do fonte |
| `--arvore` | sintática | a árvore sintática (cadeias unitárias colapsadas: `bool ⇒ … ⇒ factor`) |
| `--arvore-for` | sintática | só a subárvore do primeiro `for` |
| `--arvore-completa` | sintática | a árvore sem colapsar nada |
| `--tabela` | semântica | a tabela de símbolos de cada escopo: tipo, offset, linha da declaração e linhas de uso |
| (padrão) | geração | o código MVP |
| `--run` | execução | a saída do programa no MEPA e o número de instruções executadas |
| `--fases` | todas | as cinco fases em sequência, com um cabeçalho para cada; num erro, para no cabeçalho da fase que falhou |

Sem `--entrada`, um programa que usa `read` lê a entrada padrão (por pipe ou
pelo teclado; no teclado, todos os valores numa linha só, separados por espaço). Erros de compilação saem na saída de erro, no formato
`linha N: erro <fase>: <mensagem>`, com código de saída 1.

## Exemplos

| Arquivo | O que mostra | Execução |
|---|---|---|
| `exemplos/crivo.uc` | Crivo de Eratóstenes: `for` aninhado com passo `j += i`, corpo sem chaves, arranjo | `--entrada 30` → primos até 29 · `--entrada 50` → até 47 |
| `exemplos/soma_for.uc` | soma de 1 a 10 com `for` | `55` |
| `exemplos/soma_while.uc` | o mesmo com `while`: gera **o mesmo MVP** do `soma_for.uc` | `55` |
| `exemplos/tabuada.uc` | `for` aninhado, `for` com partes omitidas | `--entrada 7` → `7 14 … 70` |
| `exemplos/for_break.uc` | `break` dentro do `for` | `--entrada 91` → `7` |
| `exemplos/compostas.uc` | `+= -= *= /=` em variável, `a[i]`, `r.campo` e `#p` | `15 12 24 4 21 42 104` |
| `exemplos/erros/*.uc` | um erro sintático ou semântico da extensão por arquivo | mensagem com a linha |

Para conferir a equivalência `for` × `while`:

```powershell
python uc.py exemplos/soma_for.uc   -o for.mepa
python uc.py exemplos/soma_while.uc -o while.mepa
git diff --no-index --exit-code for.mepa while.mepa   # nenhuma diferença, código 0
```

## Testes

```
python -m unittest -v
```

| Arquivo | Verifica |
|---|---|
| `tests/test_corpus.py` | os 13 programas válidos do corpus compilam e (os 9 sem `float`) executam com a saída esperada; os 7 de erro são rejeitados com a mensagem e a linha certas |
| `tests/test_referencia.py` | o MVP dos 13 válidos tem as mesmas instruções do compilador de referência (`corpus/referencia/`), comparado sem comentários e indentação, com rótulos renumerados e sem o `CONV` de `float`; a gramática não tem conflitos LALR |
| `tests/test_for.py` | o `for` em cada fase: aninhado, `break`, partes omitidas, corpo com e sem chaves, passo indireto, escopo do passo, erros |
| `tests/test_compostas.py` | `+= -= *= /=` em cada tipo de alvo, a forma do código gerado e os erros de tipo |
| `tests/test_equivalencia.py` | `for` e `while` reescrito geram MVP idêntico (7 pares) e as duas exceções documentadas |
| `tests/test_exemplos.py` | cada programa de `exemplos/` com a saída esperada |
| `tests/test_cli.py` | cada opção de inspeção, incluindo `--fases` parando na fase do erro |
| `tests/test_mepa.py` | entrada de dados para o MEPA |
| `tests/test_regressao.py` | os achados da revisão independente de código: `break` liberando os blocos, forma da árvore, BOM/UTF-16, entrada fechada, ordem da tabela |

## Limitações conhecidas

- **`float` não executa no MEPA.** Os programas com constantes reais compilam
  (com o mesmo MVP da referência), mas o MEPA 5.0 só aceita constantes
  inteiras: `CRCT 1.5` é recusado com `Argumento inválido ou rótulo
  indefinido`. Vale igualmente para o compilador de referência.
- `--run` executa com limite de 100 000 instruções e pilha de 2 000 posições.
- O compilador para no primeiro erro (sem recuperação).

## Estrutura

```
uc.py              ponto de entrada
uc/                o compilador (ver docs/ARQUITETURA.md)
mepa/              interpretador MEPA 5.0 (cópia do material da disciplina)
corpus/            programas do corpus do Módulo 4 e saídas do compilador de referência
exemplos/          programas da extensão (usados no vídeo)
tests/             testes (unittest)
docs/              proposta, especificação e arquitetura
```
