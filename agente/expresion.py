"""Números exactos de la forma a + bM, con M simbólica y positiva."""

from __future__ import annotations

from decimal import Decimal
from fractions import Fraction


class Expr:
    """Término a + bM. M se trata como un número positivo muy grande."""

    __slots__ = ("a", "b")

    def __init__(self, a: Fraction | int | str = 0, b: Fraction | int | str = 0) -> None:
        self.a = a if isinstance(a, Fraction) else Fraction(a)
        self.b = b if isinstance(b, Fraction) else Fraction(b)

    def __add__(self, otro: Expr | Fraction | int) -> Expr:
        otro = como_expr(otro)
        return Expr(self.a + otro.a, self.b + otro.b)

    def __radd__(self, otro: Expr | Fraction | int) -> Expr:
        return self + otro

    def __sub__(self, otro: Expr | Fraction | int) -> Expr:
        otro = como_expr(otro)
        return Expr(self.a - otro.a, self.b - otro.b)

    def __rsub__(self, otro: Expr | Fraction | int) -> Expr:
        return como_expr(otro) - self

    def __mul__(self, otro: Expr | Fraction | int) -> Expr:
        otro = como_expr(otro)
        if self.b != 0 and otro.b != 0:
            raise ValueError("No se admite el producto de dos términos con M")
        return Expr(self.a * otro.a, self.a * otro.b + self.b * otro.a)

    def __rmul__(self, otro: Expr | Fraction | int) -> Expr:
        return self * otro

    def __truediv__(self, otro: Expr | Fraction | int) -> Expr:
        otro = como_expr(otro)
        if otro.b != 0 or otro.a == 0:
            raise ZeroDivisionError("Solo se divide entre un número distinto de cero")
        return Expr(self.a / otro.a, self.b / otro.a)

    def __neg__(self) -> Expr:
        return Expr(-self.a, -self.b)

    def __eq__(self, otro: object) -> bool:
        if not isinstance(otro, (Expr, int, Fraction)):
            return NotImplemented
        otro = como_expr(otro)
        return self.a == otro.a and self.b == otro.b

    def __lt__(self, otro: Expr | Fraction | int) -> bool:
        otro = como_expr(otro)
        if self.b != otro.b:
            return self.b < otro.b
        return self.a < otro.a

    def __le__(self, otro: Expr | Fraction | int) -> bool:
        return self == otro or self < otro

    def __hash__(self) -> int:
        return hash((self.a, self.b))

    def es_cero(self) -> bool:
        return self.a == 0 and self.b == 0

    def es_positivo(self) -> bool:
        return self.b > 0 or (self.b == 0 and self.a > 0)

    def es_negativo(self) -> bool:
        return self.b < 0 or (self.b == 0 and self.a < 0)

    def es_no_positivo(self) -> bool:
        """a + bM ≤ 0 cuando M es muy grande."""
        return self.b < 0 or (self.b == 0 and self.a <= 0)

    def es_no_negativo(self) -> bool:
        """a + bM ≥ 0 cuando M es muy grande."""
        return self.b > 0 or (self.b == 0 and self.a >= 0)

    def __str__(self) -> str:
        return formatear(self)

    def __repr__(self) -> str:
        return f"Expr({self})"


def como_expr(valor: Expr | Fraction | int) -> Expr:
    if isinstance(valor, Expr):
        return valor
    return Expr(valor)


def a_fraccion(valor: Fraction | int | float | str) -> Fraction:
    """Convierte un dato de entrada sin arrastrar el error binario de un float."""
    if isinstance(valor, Fraction):
        return valor
    if isinstance(valor, str):
        texto = valor.strip()
        if not texto:
            raise ValueError("Hay un coeficiente vacío")
        return Fraction(texto)
    if isinstance(valor, float):
        return Fraction(Decimal(str(valor)))
    if isinstance(valor, int) and not isinstance(valor, bool):
        return Fraction(valor)
    raise ValueError(f"Coeficiente no numérico: {valor!r}")


def formatear(expr: Expr) -> str:
    if expr.b == 0:
        return _fraccion(expr.a)
    if expr.a == 0:
        return _coeficiente_m(expr.b)
    if expr.b > 0:
        return f"{_fraccion(expr.a)}+{_coeficiente_m(expr.b)}"
    return f"{_fraccion(expr.a)}{_coeficiente_m(expr.b)}"


def _fraccion(valor: Fraction) -> str:
    if valor.denominator == 1:
        return str(valor.numerator)
    return f"{valor.numerator}/{valor.denominator}"


def _coeficiente_m(valor: Fraction) -> str:
    if valor == 1:
        return "M"
    if valor == -1:
        return "-M"
    return f"{_fraccion(valor)}M"
