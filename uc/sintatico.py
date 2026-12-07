"""Fases 2, 3 e 4 — análise sintática LALR (PLY) com ações semânticas e
geração de código MVP em uma única passada.

Cada ação ``p_*`` verifica tipos/escopos (fase semântica) e emite as
instruções do trecho reconhecido (geração), usando backpatching para os
desvios para frente.
"""
from dataclasses import dataclass

import ply.yacc as yacc

from . import arvore
from .erros import CompileError
from .gerador import Gerador
from .lexico import literals, novo_lexer, tokens  # noqa: F401  (o PLY lê ``tokens``)
from .simbolos import Env, Simbolo, registrar
from .tipos import (Array, Bool, Char, Float, Int, Pointer, Record,
                    assign_compatible, is_numeric, max_type)


# ============================================================
# ESTADO DE UMA COMPILAÇÃO
# ============================================================

class Estado:
    def __init__(self):
        self.g = Gerador()
        self.env = None          # escopo corrente
        self.top = 0             # próximo offset livre (absoluto)
        self.blocos = []         # pilha: {env, prev_top, temp, for_ctx, ordem}
        self.n_blocos = 0        # blocos já abertos (ordem de abertura, para --tabela)
        self.ifs = []            # pilha de listas de pendências dos if
        self.lacos = []          # pilha: {begin, exits, nivel}  (while, do-while e for)
        self.fors = []           # pilha de contextos de for (passo a reemitir)
        self.registros = []      # pilha: (env, top) ao entrar em "record {"
        self.acessos = []        # pilha de tipos em acessos a arranjo
        self.escopos = []        # EscopoInfo de cada bloco fechado (--tabela)
        self.fim_programa = False


E = Estado()


@dataclass
class Resultado:
    codigo: list        # linhas MEPA
    escopos: list       # EscopoInfo
    arvore: object      # arvore.No ou None


# ============================================================
# AUXILIARES SEMÂNTICOS
# ============================================================

def semantic_error(linha, mensagem):
    raise CompileError(linha, "semântico", mensagem)


def declare_symbol(nome, tipo, linha):
    """Registra no escopo corrente; fora de registro, reserva memória com AMEM."""
    try:
        E.env.put(Simbolo(nome, tipo, E.top, linha))
    except KeyError:
        semantic_error(linha, f"variável redeclarada {nome}")
    if not E.registros:
        E.g.emit("AMEM", str(tipo.width), comment=f"{nome} address: {E.top}")
    E.top += tipo.width
    E.env.usage += tipo.width


def lookup_symbol(nome, linha):
    simbolo = E.env.get(nome) if E.env is not None else None
    if simbolo is None:
        semantic_error(linha, f"variável {nome} não declarada")
    simbolo.usos.append(linha)
    return simbolo


def temp_offset():
    """Offset absoluto da célula temporária do bloco corrente."""
    return E.blocos[-1]["temp"]


def store_address_in_temp():
    E.g.emit("ARMZ", f"0,{temp_offset()}", comment="temp <- endereço")


def require_bool(tipo, linha):
    if tipo is not Bool:
        semantic_error(linha, "a expressão não tem valor booleano")


def arith_check(p, instr):
    a, b = p[1], p[3]
    if not (is_numeric(a) and is_numeric(b)):
        semantic_error(p.lineno(2), f"tipos {a} e {b} são incompatíveis")
    E.g.emit(instr)
    return max_type(a, b)


def cmp_check(p, instr):
    a, b = p[1], p[3]
    if not (is_numeric(a) and is_numeric(b)) and not a.matches(b):
        semantic_error(p.lineno(2), f"tipos {a} e {b} são incompatíveis")
    # A referência emite CONV ao comparar float; o MEPA 5.0 não tem CONV.
    E.g.emit(instr)
    return Bool


def store_into(alvo, tipo_valor, linha):
    if tipo_valor is not None and not assign_compatible(alvo["type"], tipo_valor):
        semantic_error(linha, f"tipos {alvo['type']} e {tipo_valor} são incompatíveis")
    if alvo["indirect"]:
        E.g.emit("ARMI", f"0,{alvo['temp']}", comment="grava via temp")
    else:
        s = alvo["symbol"]
        E.g.emit("ARMZ", f"0,{s.offset}", comment=s.nome)


# ============================================================
# GRAMÁTICA
# ============================================================

precedence = (
    ("nonassoc", "IFX"),
    ("nonassoc", "ELSE"),
)
start = "program"


def p_program(p):
    """program : block"""
    E.g.emit("PARA")
    E.g.emit("FIM")


# ------------------------------------------------------------
# Blocos: escopo novo, TOP cumulativo, temp do bloco após as declarações
# ------------------------------------------------------------

def p_block(p):
    """block : block_open decls block_temp stmts block_close"""


def p_block_open(p):
    """block_open : '{'"""
    E.env = Env(prev=E.env, nivel=len(E.blocos) + 1)
    E.blocos.append({"env": E.env, "prev_top": E.top, "temp": None, "for_ctx": None,
                     "ordem": E.n_blocos})
    E.n_blocos += 1
    # Extensão: se este bloco é o corpo direto de um for, o passo do for será
    # reemitido no fim dele, antes do DMEM (como no while equivalente).
    # p.stack já não contém o '{': o topo é o símbolo anterior ao bloco.
    if p.stack[-1].type == "for_head":
        E.blocos[-1]["for_ctx"] = E.fors[-1]


def p_block_temp(p):
    """block_temp :"""
    E.blocos[-1]["temp"] = E.top
    E.g.emit("AMEM", "4", comment="temp (ponteiro)")
    E.top += 4
    E.env.usage += 4


def p_block_close(p):
    """block_close : '}'"""
    ctx = E.blocos.pop()
    if ctx["for_ctx"] is not None:
        reemitir_passo(ctx["for_ctx"])
    E.escopos.append(registrar(ctx["env"], ctx["ordem"]))
    E.g.emit("DMEM", str(ctx["env"].usage))
    E.top = ctx["prev_top"]
    E.env = E.env.prev
    if not E.blocos:
        E.fim_programa = True


# ------------------------------------------------------------
# Declarações e tipos
# ------------------------------------------------------------

def p_decls_many(p):
    """decls : decls decl"""


def p_decls_empty(p):
    """decls : empty"""


def p_decl(p):
    """decl : type id_list ';'"""
    for nome, linha in p[2]:
        declare_symbol(nome, p[1], linha)


def p_type_basic(p):
    """type : INT
            | FLOAT
            | CHAR
            | BOOL"""
    p[0] = {"INT": Int, "FLOAT": Float, "CHAR": Char, "BOOL": Bool}[p.slice[1].type]


def p_type_array(p):
    """type : type '[' NUM ']'"""
    p[0] = Array(p[3], p[1])


def p_type_pointer(p):
    """type : type '#'"""
    p[0] = Pointer(p[1])


def p_type_record(p):
    """type : RECORD '{' record_start decls '}'"""
    campos = E.env
    E.env, E.top = E.registros.pop()
    p[0] = Record(campos)


def p_record_start(p):
    """record_start :"""
    E.registros.append((E.env, E.top))
    E.env = Env(prev=None, nivel=-1)
    E.top = 0


def p_id_list_many(p):
    """id_list : ID ',' id_list"""
    p[0] = [(p[1], p.lineno(1))] + p[3]


def p_id_list_single(p):
    """id_list : ID"""
    p[0] = [(p[1], p.lineno(1))]


def p_stmts_many(p):
    """stmts : stmts stmt"""


def p_stmts_empty(p):
    """stmts : empty"""


# ------------------------------------------------------------
# L-values e atribuição
# ------------------------------------------------------------

def p_lhs_scalar(p):
    """lhs : ID"""
    s = lookup_symbol(p[1], p.lineno(1))
    p[0] = {"indirect": False, "type": s.tipo, "symbol": s}


# Nos casos indiretos o endereço é calculado antes do lado direito e
# guardado no temp do bloco; depois ARMI grava nele.
def p_lhs_array(p):
    """lhs : array_access"""
    store_address_in_temp()
    p[0] = {"indirect": True, "type": p[1], "temp": temp_offset()}


def p_lhs_field(p):
    """lhs : field_access"""
    store_address_in_temp()
    p[0] = {"indirect": True, "type": p[1], "temp": temp_offset()}


def p_lhs_deref(p):
    """lhs : '#' ID"""
    s = lookup_symbol(p[2], p.lineno(2))
    if not isinstance(s.tipo, Pointer):
        semantic_error(p.lineno(2), f"a variável {p[2]} não é um ponteiro")
    E.g.emit("CRVL", f"0,{s.offset}", comment=p[2])
    store_address_in_temp()
    p[0] = {"indirect": True, "type": s.tipo.of, "temp": temp_offset()}


def p_stmt_atrib(p):
    """stmt : atrib ';'"""


def p_atrib_simples(p):
    """atrib : lhs ASSIGN bool"""
    store_into(p[1], p[3], p.lineno(2))


# Extensão (Módulo 5): x op= e  equivale a  x = x op e.
# op_comp reduz depois do lhs e ANTES do lado direito, então é o lugar de
# carregar o valor atual do alvo (p[-1] é o lhs na pilha do parser).
def p_op_comp(p):
    """op_comp : PLUS_ASSIGN
               | MINUS_ASSIGN
               | TIMES_ASSIGN
               | DIV_ASSIGN"""
    alvo = p[-1]
    if alvo["indirect"]:
        E.g.emit("CRVI", f"0,{alvo['temp']}", comment="valor atual via temp")
    else:
        E.g.emit("CRVL", f"0,{alvo['symbol'].offset}", comment=alvo["symbol"].nome)
    p[0] = {"PLUS_ASSIGN": "SOMA", "MINUS_ASSIGN": "SUBT",
            "TIMES_ASSIGN": "MULT", "DIV_ASSIGN": "DIVI"}[p.slice[1].type]


def p_atrib_composta(p):
    """atrib : lhs op_comp bool"""
    alvo, tipo_valor, linha = p[1], p[3], p.lineno(2)
    if not (is_numeric(alvo["type"]) and is_numeric(tipo_valor)):
        semantic_error(linha, f"tipos {alvo['type']} e {tipo_valor} são incompatíveis")
    E.g.emit(p[2])
    store_into(alvo, max_type(alvo["type"], tipo_valor), linha)


def p_stmt_read(p):
    """stmt : READ '(' lhs ')' ';'"""
    E.g.emit("LEIT")
    store_into(p[3], None, p.lineno(1))


def p_stmt_print(p):
    """stmt : PRINT '(' bool ')' ';'"""
    if not is_numeric(p[3]):
        semantic_error(p.lineno(1), "a expressão deveria ter valor numérico")
    E.g.emit("IMPR")


def p_stmt_block(p):
    """stmt : block"""


def p_stmt_empty(p):
    """stmt : ';'"""


# ------------------------------------------------------------
# Acesso a arranjos e registros
# ------------------------------------------------------------

def p_array_base(p):
    """array_base : ID '['"""
    s = lookup_symbol(p[1], p.lineno(1))
    if not isinstance(s.tipo, Array):
        semantic_error(p.lineno(1), f"a variável {p[1]} não é um arranjo")
    E.g.emit("CREN", f"0,{s.offset}", comment=f"&{p[1]}[0]")
    E.acessos.append(s.tipo)


def index_step(tipo_indice, linha):
    atual = E.acessos[-1]
    if tipo_indice is not Int:
        semantic_error(linha, "o índice do arranjo deve ser inteiro")
    E.g.emit("INDX", str(atual.width // atual.size))
    E.acessos[-1] = atual.of


def p_array_access_first(p):
    """array_access : array_base bool ']'"""
    index_step(p[2], p.lineno(3))
    p[0] = E.acessos.pop()


def p_array_access_next(p):
    """array_access : array_access '[' push_access bool ']'"""
    index_step(p[4], p.lineno(2))
    p[0] = E.acessos.pop()


def p_push_access(p):
    """push_access :"""
    atual = p[-2]
    if not isinstance(atual, Array):
        semantic_error(p.lexer.lineno, "acesso com índices demais no arranjo")
    E.acessos.append(atual)


def p_field_access(p):
    """field_access : ID '.' ID"""
    s = lookup_symbol(p[1], p.lineno(1))
    if not isinstance(s.tipo, Record):
        semantic_error(p.lineno(1), f"a variável {p[1]} não é um registro")
    campo = s.tipo.env.get(p[3])
    if campo is None:
        semantic_error(p.lineno(3), f"campo {p[3]} não encontrado no registro")
    E.g.emit("CREN", f"0,{s.offset}", comment=f"&{p[1]}")
    E.g.emit("CRCT", str(campo.offset))
    E.g.emit("INDX", "1")
    p[0] = campo.tipo


# ------------------------------------------------------------
# Controle com backpatching
# ------------------------------------------------------------

def p_if_head(p):
    """if_head : IF '(' bool ')'"""
    require_bool(p[3], p.lineno(1))
    E.ifs.append({"falses": [E.g.emit_marked("DSVF")]})


def p_stmt_if(p):
    """stmt : if_head stmt %prec IFX"""
    l1 = E.g.new_label()
    E.g.emit_here(l1)
    E.g.backpatch(E.ifs.pop()["falses"], l1)


def p_if_else_head(p):
    """if_else_head : if_head stmt ELSE"""
    idx = E.g.emit_marked("DSVS")      # pula o ramo else
    l1 = E.g.new_label()
    E.g.emit_here(l1)                  # aqui começa o else
    E.g.backpatch(E.ifs[-1]["falses"], l1)
    E.ifs[-1]["exits"] = [idx]


def p_stmt_if_else(p):
    """stmt : if_else_head stmt"""
    l2 = E.g.new_label()
    E.g.emit_here(l2)
    E.g.backpatch(E.ifs.pop()["exits"], l2)


def novo_laco(inicio):
    """Contexto de laço (while, do-while, for). ``nivel`` = blocos abertos fora do laço."""
    return {"begin": inicio, "exits": [], "nivel": len(E.blocos)}


def p_while_start(p):
    """while_start :"""
    l1 = E.g.new_label()
    E.g.emit_here(l1)
    E.lacos.append(novo_laco(l1))


def p_while_head(p):
    """while_head : WHILE '(' while_start bool ')'"""
    require_bool(p[4], p.lineno(1))
    E.lacos[-1]["exits"].append(E.g.emit_marked("DSVF"))


def p_stmt_while(p):
    """stmt : while_head stmt"""
    laco = E.lacos.pop()
    E.g.emit("DSVS", laco["begin"])
    l2 = E.g.new_label()
    E.g.emit_here(l2)
    E.g.backpatch(laco["exits"], l2)


def p_do_start(p):
    """do_start : DO"""
    l1 = E.g.new_label()
    E.g.emit_here(l1)
    E.lacos.append(novo_laco(l1))


def p_stmt_do(p):
    """stmt : do_start stmt WHILE '(' bool ')' ';'"""
    require_bool(p[5], p.lineno(3))
    laco = E.lacos.pop()
    l2 = E.g.new_label()
    E.g.emit("DSVF", l2)
    E.g.emit("DSVS", laco["begin"])
    E.g.emit_here(l2)
    E.g.backpatch(laco["exits"], l2)


# ------------------------------------------------------------
# Extensão (Módulo 5): for (init; cond; passo) corpo
#
# Traduzido para o MVP do while equivalente  init; while (cond) { corpo passo; }
#
#   init                 for_init
#   L1: cond             for_begin + for_cond   (cond vazia: CRCT 1)
#   DSVF L2              for_test
#   corpo                stmt
#   passo                cortado em for_head e reemitido aqui
#   DSVS L1
#   L2: ...
#
# O passo é analisado (e gerado) na ordem do texto, antes do corpo; o código
# dele é recortado e guardado em E.fors até o fim do corpo. Se o corpo é um
# bloco, o passo entra antes do DMEM desse bloco, exatamente onde o while o
# teria; senão, logo depois do comando do corpo.
# ------------------------------------------------------------

def p_for_init(p):
    """for_init : atrib
                | empty"""


def p_for_begin(p):
    """for_begin :"""
    l1 = E.g.new_label()
    E.g.emit_here(l1)
    E.lacos.append(novo_laco(l1))


def p_for_cond(p):
    """for_cond : bool"""
    require_bool(p[1], p.lineno(1))
    p[0] = True


def p_for_cond_vazia(p):
    """for_cond : empty"""
    p[0] = False


def p_for_test(p):
    """for_test :"""
    if not p[-2]:                       # p[-2] é for_cond: condição omitida = verdadeiro
        E.g.emit("CRCT", "1")
    E.lacos[-1]["exits"].append(E.g.emit_marked("DSVF"))
    p[0] = len(E.g.code)                # o código do passo começa aqui


def p_for_passo(p):
    """for_passo : atrib
                 | empty"""


def p_for_head(p):
    """for_head : FOR '(' for_init ';' for_begin for_cond ';' for_test for_passo ')'"""
    E.fors.append({"passo": E.g.cortar(p[8]), "reemitido": False})


def reemitir_passo(ctx):
    E.g.reemitir(ctx["passo"])
    ctx["reemitido"] = True


def p_stmt_for(p):
    """stmt : for_head stmt"""
    ctx = E.fors.pop()
    if not ctx["reemitido"]:            # corpo sem bloco
        reemitir_passo(ctx)
    laco = E.lacos.pop()
    E.g.emit("DSVS", laco["begin"])
    l2 = E.g.new_label()
    E.g.emit_here(l2)
    E.g.backpatch(laco["exits"], l2)


def p_stmt_break(p):
    """stmt : BREAK ';'"""
    if not E.lacos:
        semantic_error(p.lineno(1), "break fora de um laço")
    laco = E.lacos[-1]
    # O break abandona os blocos abertos dentro do laço: libera a memória deles
    # (senão o DMEM desses blocos nunca roda e a pilha cresce a cada saída).
    # O tamanho de cada bloco já é final: as declarações vêm antes dos comandos.
    abandonada = sum(b["env"].usage for b in E.blocos[laco["nivel"]:])
    if abandonada:
        E.g.emit("DMEM", str(abandonada), comment="break: libera os blocos que deixa")
    laco["exits"].append(E.g.emit_marked("DSVS", comment="break"))


# ------------------------------------------------------------
# Expressões: bool -> bool_and -> bool_not -> relation -> expr -> term
#             -> unary -> factor (cada nível sintetiza um tipo)
# ------------------------------------------------------------

def p_bool_or(p):
    """bool : bool OR bool_and"""
    if p[1] is not Bool or p[3] is not Bool:
        semantic_error(p.lineno(2), "operandos de || devem ser booleanos")
    E.g.emit("DISJ")
    p[0] = Bool


def p_bool_single(p):
    """bool : bool_and"""
    p[0] = p[1]


def p_bool_and(p):
    """bool_and : bool_and AND bool_not"""
    if p[1] is not Bool or p[3] is not Bool:
        semantic_error(p.lineno(2), "operandos de && devem ser booleanos")
    E.g.emit("CONJ")
    p[0] = Bool


def p_bool_and_single(p):
    """bool_and : bool_not"""
    p[0] = p[1]


def p_bool_not(p):
    """bool_not : NOT bool_not"""
    if p[2] is not Bool:
        semantic_error(p.lineno(1), "operando de ! deve ser booleano")
    E.g.emit("NEGA")
    p[0] = Bool


def p_bool_not_relation(p):
    """bool_not : relation"""
    p[0] = p[1]


def p_relop(p):
    """relop : EQ
             | NE
             | LT
             | GT
             | LE
             | GE"""
    p[0] = p.slice[1].type


def p_relation_cmp(p):
    """relation : expr relop expr"""
    instr = {"EQ": "CMIG", "NE": "CMDG", "LT": "CMME",
             "GT": "CMMA", "LE": "CMEG", "GE": "CMAG"}[p[2]]
    p[0] = cmp_check(p, instr)


def p_relation_expr(p):
    """relation : expr"""
    p[0] = p[1]


def p_expr_plus(p):
    """expr : expr '+' term"""
    p[0] = arith_check(p, "SOMA")


def p_expr_minus(p):
    """expr : expr '-' term"""
    p[0] = arith_check(p, "SUBT")


def p_expr_term(p):
    """expr : term"""
    p[0] = p[1]


def p_term_times(p):
    """term : term '*' unary"""
    p[0] = arith_check(p, "MULT")


def p_term_divide(p):
    """term : term '/' unary"""
    p[0] = arith_check(p, "DIVI")


def p_term_unary(p):
    """term : unary"""
    p[0] = p[1]


def p_unary_minus(p):
    """unary : '-' unary"""
    if not is_numeric(p[2]):
        semantic_error(p.lineno(1), f"tipo {p[2]} incompatível com '-'")
    E.g.emit("INVR")
    p[0] = p[2]


def p_unary_plus(p):
    """unary : '+' unary"""
    if not is_numeric(p[2]):
        semantic_error(p.lineno(1), f"tipo {p[2]} incompatível com '+'")
    p[0] = p[2]


def p_unary_factor(p):
    """unary : factor"""
    p[0] = p[1]


def p_factor_num(p):
    """factor : NUM"""
    E.g.emit("CRCT", str(p[1]))
    p[0] = Int


def p_factor_real(p):
    """factor : REAL"""
    E.g.emit("CRCT", str(p[1]))
    p[0] = Float


def p_factor_charlit(p):
    """factor : CHARLIT"""
    E.g.emit("CRCT", str(p[1]))
    p[0] = Char


def p_factor_bool_literal(p):
    """factor : TRUE
              | FALSE"""
    E.g.emit("CRCT", "1" if p.slice[1].type == "TRUE" else "0")
    p[0] = Bool


def p_factor_id(p):
    """factor : ID"""
    s = lookup_symbol(p[1], p.lineno(1))
    E.g.emit("CRVL", f"0,{s.offset}", comment=p[1])
    p[0] = s.tipo


def p_factor_array(p):
    """factor : array_access"""
    E.g.emit("CONT")
    p[0] = p[1]


def p_factor_field(p):
    """factor : field_access"""
    E.g.emit("CONT")
    p[0] = p[1]


def p_factor_address(p):
    """factor : '&' ID"""
    s = lookup_symbol(p[2], p.lineno(2))
    E.g.emit("CREN", f"0,{s.offset}", comment=f"&{p[2]}")
    p[0] = Pointer(s.tipo)


def p_factor_deref(p):
    """factor : '#' ID"""
    s = lookup_symbol(p[2], p.lineno(2))
    if not isinstance(s.tipo, Pointer):
        semantic_error(p.lineno(2), f"a variável {p[2]} não é um ponteiro")
    E.g.emit("CRVL", f"0,{s.offset}", comment=p[2])
    E.g.emit("CONT")
    p[0] = s.tipo.of


def p_factor_group(p):
    """factor : '(' bool ')'"""
    p[0] = p[2]


def p_empty(p):
    """empty :"""


def p_error(p):
    if p is None:
        raise CompileError(None, "sintático", "fim inesperado do arquivo")
    if E.fim_programa:
        raise CompileError(p.lineno, "sintático", "token inesperado após o fim do programa")
    raise CompileError(p.lineno, "sintático", f"token inesperado {p.value!r}")


def construir_parser(**opcoes):
    """Constrói o parser LALR a partir das funções ``p_*`` deste módulo."""
    import sys
    return yacc.yacc(module=sys.modules[__name__], write_tables=False, **opcoes)


_parser = construir_parser(debug=False)
arvore.instrumentar(_parser)


# ============================================================
# COMPILAÇÃO
# ============================================================

def compilar(fonte, *, arvore_sintatica=False):
    """Compila um programa µC. Levanta ``CompileError`` no primeiro erro."""
    global E
    E = Estado()
    E.g.emit("INPP")
    with arvore.capturando(arvore_sintatica) as captura:
        _parser.parse(fonte, lexer=novo_lexer(), tracking=True)
    return Resultado(codigo=E.g.formatar(), escopos=E.escopos, arvore=captura.raiz)
