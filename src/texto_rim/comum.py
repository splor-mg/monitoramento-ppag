"""Períodos, blocos de texto e rankings usados pelos demonstrativos."""

from dataclasses import dataclass
from functools import cache
import json
from pathlib import Path
import re

from src.config import MESES_BIMESTRAIS


MESES = ("fevereiro", "abril", "junho", "agosto", "outubro", "dezembro")
ORDINAIS = ("primeiro", "segundo", "terceiro", "quarto", "quinto", "sexto")


@dataclass(frozen=True)
class Periodo:
    ano: int
    bimestre: int

    def __post_init__(self):
        if self.bimestre not in range(1, 7):
            raise ValueError("O bimestre deve estar entre 1 e 6.")

    @property
    def anual(self):
        return self.bimestre == 6

    @property
    def ordinal(self):
        return ORDINAIS[self.bimestre - 1]

    @property
    def ate_o_periodo(self):
        return f"no ano de {self.ano}" if self.anual else f"até o {self.ordinal} bimestre de {self.ano}"

    @property
    def no_periodo(self):
        return f"em {self.ano}" if self.anual else f"no {self.ordinal} bimestre de {self.ano}"

    @property
    def janela(self):
        return f"em {self.ano}" if self.anual else f"no período de janeiro a {MESES[self.bimestre - 1]} de {self.ano}"

    @property
    def janela_curta(self):
        return str(self.ano) if self.anual else f"Jan - {MESES_BIMESTRAIS[self.bimestre - 1]}"


@dataclass(frozen=True)
class Bloco:
    id: str
    ancora: str
    texto: str
    tipo: str = "D"
    ramo: str | None = None
    alertas: tuple[str, ...] = ()


@cache
def _modelos():
    return json.loads(Path(__file__).with_name("modelos_2026.json").read_text(encoding="utf-8"))


def molde(id, **valores):
    return re.sub(r"\{\{(\w+)\}\}", lambda campo: str(valores[campo[1]]), _modelos()[id])


def fixo(id, ancora, **valores):
    return Bloco(id, ancora, molde(id, **valores), tipo="F")


def revisar(id, ancora, codigo):
    return Bloco(id, ancora, "", tipo="C", alertas=(codigo,))


def juntar(itens):
    itens = list(itens)
    return " e ".join((", ".join(itens[:-1]), itens[-1])) if len(itens) > 1 else "".join(itens)


def ranking(dados, nome, valor, limite):
    """Mantém nome e valor da mesma linha, inclusive empates no corte."""
    itens = dados[[nome, valor]].dropna().loc[lambda linhas: linhas[valor].ne(0)]
    itens = itens.sort_values([valor, nome], ascending=[False, True]).drop_duplicates(nome)
    return itens.nlargest(limite, valor, keep="all")


def lista_valores(itens, formatar, *, prefixo=""):
    return prefixo + juntar(f"{nome} ({formatar(valor)})" for nome, valor in itens.itertuples(index=False, name=None))


def texto_com_alertas(bloco):
    alertas = " ".join(f"[REVISAR: {codigo}]" for codigo in bloco.alertas)
    return " ".join(filtro for filtro in (bloco.texto, alertas) if filtro)
