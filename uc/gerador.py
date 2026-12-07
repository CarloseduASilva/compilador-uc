"""Emissão de código MVP com backpatching (listas de pendências).

Cada instrução é um dicionário ``{labels, op, arg, comment}``; desvios para
frente saem com ``arg=None`` e são remendados quando o destino é conhecido.
"""


class Gerador:
    def __init__(self):
        self.code = []
        self.pending_labels = []
        self.label_counter = 0

    def new_label(self):
        self.label_counter += 1
        return f"L{self.label_counter}"

    def emit_here(self, label):
        """Agenda o rótulo para prefixar a próxima instrução emitida.

        O MEPA 5.0 rejeita rótulo sozinho na linha ("Falta código de instrução").
        """
        self.pending_labels.append(label)

    def _consume_labels(self):
        labels, self.pending_labels = self.pending_labels, []
        return labels

    def emit(self, op, arg=None, comment=None):
        self.code.append({"labels": self._consume_labels(), "op": op, "arg": arg, "comment": comment})
        return len(self.code) - 1

    def emit_marked(self, op, comment=None):
        """Emite um desvio com destino pendente e devolve o seu índice."""
        return self.emit(op, None, comment)

    def patch(self, idx, label):
        if not 0 <= idx < len(self.code):
            raise IndexError(f"índice de backpatch fora dos limites: {idx}")
        if self.code[idx]["arg"] is not None:
            raise RuntimeError(f"instrução {idx} ({self.code[idx]['op']}) já foi remendada")
        self.code[idx]["arg"] = label

    def backpatch(self, idxs, label):
        for idx in idxs:
            self.patch(idx, label)

    def cortar(self, desde):
        """Retira e devolve as instruções a partir de ``desde`` (usado pelo ``for``).

        Só é seguro para trechos sem rótulos e sem desvios pendentes — o passo
        do ``for`` é uma atribuição, então atende às duas condições.
        """
        trecho = self.code[desde:]
        for instr in trecho:
            if instr["labels"] or (instr["op"] in ("DSVS", "DSVF") and instr["arg"] is None):
                raise RuntimeError("trecho com rótulo ou desvio pendente não pode ser movido")
        del self.code[desde:]
        return trecho

    def reemitir(self, trecho):
        """Reemite um trecho cortado; rótulos pendentes prefixam a sua 1ª instrução."""
        for instr in trecho:
            self.emit(instr["op"], instr["arg"], instr["comment"])

    def formatar(self):
        """Listagem final no formato do MEPA 5.0 (rótulo na mesma linha da instrução)."""
        if self.pending_labels:
            self.emit("NADA")
        linhas = []
        for instr in self.code:
            prefixo = ""
            if instr["labels"]:
                for extra in instr["labels"][:-1]:
                    linhas.append(f"{extra}: NADA")
                prefixo = f"{instr['labels'][-1]}: "
            texto = instr["op"] if instr["arg"] is None else f"{instr['op']} {instr['arg']}"
            if instr["comment"]:
                texto += f"\t; {instr['comment']}"
            linhas.append(prefixo + texto)
        return linhas
