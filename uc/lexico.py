"""Fase 1 — análise léxica (PLY).

Os erros léxicos encerram a compilação com ``CompileError`` (fase "léxico").
"""
import ply.lex as lex

from .erros import CompileError

reserved = {
    "if": "IF",
    "else": "ELSE",
    "while": "WHILE",
    "do": "DO",
    "read": "READ",
    "break": "BREAK",
    "print": "PRINT",
    "true": "TRUE",
    "false": "FALSE",
    "int": "INT",
    "float": "FLOAT",
    "char": "CHAR",
    "bool": "BOOL",
    "record": "RECORD",
    # Extensão (Módulo 5): comando for
    "for": "FOR",
}

tokens = [
    "ID", "NUM", "REAL", "CHARLIT",
    "EQ", "NE", "LE", "GE", "LT", "GT",
    "AND", "OR", "NOT",
    "ASSIGN",
    # Extensão (Módulo 5): atribuição composta
    "PLUS_ASSIGN", "MINUS_ASSIGN", "TIMES_ASSIGN", "DIV_ASSIGN",
] + list(reserved.values())

literals = "{}()[],;.+-*/#&"

# Regras-string: o PLY as ordena pelo tamanho da expressão (maior primeiro).
t_EQ = r"=="
t_NE = r"!="
t_LE = r"<="
t_GE = r">="
t_AND = r"&&"
t_OR = r"\|\|"
t_NOT = r"!"
t_LT = r"<"
t_GT = r">"
t_ASSIGN = r"="
# Extensão: como regras-string vêm antes dos literais, "+=" nunca vira '+' '='.
t_PLUS_ASSIGN = r"\+="
t_MINUS_ASSIGN = r"-="
t_TIMES_ASSIGN = r"\*="
t_DIV_ASSIGN = r"/="

t_ignore = " \t\r"


def _erro(t, mensagem):
    raise CompileError(t.lexer.lineno, "léxico", mensagem)


# Regras-função são testadas na ordem em que aparecem: o real malformado
# precisa vir antes de t_REAL e t_NUM.
def t_REAL_MALFORMED(t):
    r"(\d+\.\d+|\d+)[eE](?![+-]?\d)[+-]?"
    _erro(t, "expoente sem dígitos")


def t_REAL(t):
    r"\d+\.\d+([eE][+-]?\d+)?|\d+[eE][+-]?\d+"
    t.value = float(t.value)
    return t


def t_NUM(t):
    r"\d+"
    t.value = int(t.value)
    return t


def t_CHARLIT(t):
    r"'[^'\n]'"
    t.value = ord(t.value[1])
    return t


def t_ID(t):
    r"[a-zA-Z_][a-zA-Z0-9_]*"
    t.type = reserved.get(t.value, "ID")
    return t


def t_newline(t):
    r"\n+"
    t.lexer.lineno += len(t.value)


def t_COMMENT_LINE(t):
    r"//[^\n]*"


def t_COMMENT_BLOCK(t):
    r"/\*[\s\S]*?\*/"
    t.lexer.lineno += t.value.count("\n")


# Só casa quando t_COMMENT_BLOCK falhou, isto é, quando não há "*/".
def t_COMMENT_UNCLOSED(t):
    r"/\*[\s\S]*"
    _erro(t, "comentário não fechado")


def t_error(t):
    _erro(t, f"caractere ilegal {t.value[0]!r}")


_base = lex.lex(optimize=False)


def novo_lexer():
    """Lexer independente (estado próprio, linha 1)."""
    lexer = _base.clone()
    lexer.lineno = 1
    return lexer


def listar_tokens(fonte):
    """Lista ``(linha, tipo, lexema)`` de todos os tokens (opção ``--tokens``)."""
    lexer = novo_lexer()
    lexer.input(fonte)
    saida = []
    for tok in lexer:
        lexema = tok.value
        if tok.type == "CHARLIT":
            lexema = repr(chr(tok.value))
        saida.append((tok.lineno, tok.type, str(lexema)))
    return saida
