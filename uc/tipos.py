"""Sistema de tipos do µC (largura em células de memória do MEPA)."""


class Type:
    def __init__(self, name, width):
        self.name = name
        self.width = width

    def __str__(self):
        return self.name

    # Tipos básicos são únicos: identidade basta.
    def matches(self, other):
        return self is other


class Array(Type):
    """``int[3][4]`` vira ``Array(4, Array(3, int))``, como ``dims()`` da referência."""

    def __init__(self, size, of):
        super().__init__(f"{of.name}[{size}]", size * of.width)
        self.size = size
        self.of = of

    # Dois int[3] declarados em lugares diferentes são o mesmo tipo.
    def matches(self, other):
        return isinstance(other, Array) and self.size == other.size and self.of.matches(other.of)


class Pointer(Type):
    def __init__(self, of):
        super().__init__(f"{of.name} #", 4)
        self.of = of

    def matches(self, other):
        return isinstance(other, Pointer) and self.of.matches(other.of)


class Record(Type):
    """Os campos vivem num ambiente próprio, com offsets a partir de 0."""

    def __init__(self, env):
        campos = ", ".join(f"{s.nome}: {s.tipo}" for s in env.table.values())
        super().__init__(f"record {{{campos}}}", env.usage)
        self.env = env


Int = Type("int", 4)
Float = Type("float", 8)
Bool = Type("bool", 1)
Char = Type("char", 1)


def is_numeric(t):
    return t in (Int, Float, Char)


def max_type(a, b):
    """Tipo mais abrangente de dois numéricos (``None`` se algum não for numérico)."""
    if not (is_numeric(a) and is_numeric(b)):
        return None
    if a is Float or b is Float:
        return Float
    if a is Int or b is Int:
        return Int
    return Char


def assign_compatible(target, value):
    return (is_numeric(target) and is_numeric(value)) or target.matches(value)
