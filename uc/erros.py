"""Erro de compilação comum às três fases de análise."""


class CompileError(Exception):
    """Erro com linha, fase e mensagem.

    ``str(e)`` produz ``linha 3: erro semântico: variável y não declarada``
    (sem o prefixo de linha quando ela é desconhecida).
    """

    def __init__(self, linha, fase, mensagem):
        super().__init__(mensagem)
        self.linha = linha
        self.fase = fase  # "léxico" | "sintático" | "semântico"
        self.mensagem = mensagem

    def __str__(self):
        prefixo = f"linha {self.linha}: " if self.linha is not None else ""
        return f"{prefixo}erro {self.fase}: {self.mensagem}"
