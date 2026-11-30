"""Infactible, no acotado, empates, fracciones y datos incompletos."""

from __future__ import annotations

import pytest

from agente.expresion import Expr
from agente.simplex import ProblemaInvalido, resolver


def test_infactible():
    resultado = resolver(
        {
            "sentido": "min",
            "objetivo": [1],
            "restricciones": [
                {"coef": [1], "relacion": ">=", "rhs": 4},
                {"coef": [1], "relacion": "<=", "rhs": 2},
            ],
        }
    )
    assert resultado.estado == "infactible"
    assert resultado.z is None
    assert "infactible" in resultado.mensaje
    assert "coinciden: el problema es infactible" in resultado.verificacion_texto


def test_no_acotado():
    resultado = resolver(
        {
            "sentido": "max",
            "objetivo": [1, 1],
            "restricciones": [
                {"coef": [1, -1], "relacion": "<=", "rhs": 1},
            ],
        }
    )
    assert resultado.estado == "no_acotado"
    assert resultado.z is None
    assert any(tabla.no_acotada for tabla in resultado.tablas)
    assert "no está acotado" in resultado.verificacion_texto


def test_empate_de_entrada():
    resultado = resolver(
        {
            "sentido": "max",
            "objetivo": [3, 3],
            "restricciones": [
                {"coef": [1, 1], "relacion": "<=", "rhs": 4},
                {"coef": [1, 0], "relacion": "<=", "rhs": 3},
                {"coef": [0, 1], "relacion": "<=", "rhs": 3},
            ],
        }
    )
    assert resultado.estado == "optimo"
    assert resultado.tablas[0].empate_entrada == ["X1", "X2"]
    assert resultado.tablas[0].entra == "X1"
    assert "Empate de entrada" in resultado.markdown
    assert "menor subíndice" in resultado.markdown


def test_empate_de_salida():
    resultado = resolver(
        {
            "sentido": "max",
            "objetivo": [1],
            "restricciones": [
                {"coef": [1], "relacion": "<=", "rhs": 2},
                {"coef": [2], "relacion": "<=", "rhs": 4},
            ],
        }
    )
    assert resultado.tablas[0].empate_salida == ["S1", "S2"]
    assert resultado.tablas[0].sale == "S1"
    assert resultado.tablas[0].theta == Expr(2)
    assert "Empate de salida" in resultado.markdown


def test_fracciones_exactas():
    resultado = resolver(
        {
            "sentido": "max",
            "objetivo": ["1/2"],
            "restricciones": [
                {"coef": ["1/3"], "relacion": "<=", "rhs": "1"},
            ],
        }
    )
    assert resultado.estado == "optimo"
    assert resultado.valores["X1"] == Expr("3")
    assert resultado.z == Expr("3/2")
    assert "3/2" in resultado.markdown
    assert "1.5" not in resultado.markdown


def test_lado_derecho_negativo():
    resultado = resolver(
        {
            "sentido": "max",
            "objetivo": [1],
            "restricciones": [
                {"coef": [-1], "relacion": "<=", "rhs": -4},
                {"coef": [1], "relacion": "<=", "rhs": 10},
            ],
        }
    )
    assert resultado.estado == "optimo"
    assert resultado.valores["X1"] == Expr(10)
    assert resultado.z == Expr(10)
    assert "se multiplicó por −1" in resultado.forma_estandar


def test_expresion_m():
    assert str(Expr(4, -4)) == "4-4M"
    assert str(Expr(0, 1)) == "M"
    assert str(Expr(3, -1)) == "3-M"
    assert str(Expr("5/2")) == "5/2"


def test_datos_incompletos():
    with pytest.raises(ProblemaInvalido):
        resolver({"sentido": "max", "objetivo": [1, 1]})
