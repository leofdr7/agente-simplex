"""Óptimos de la rúbrica: video, E1, E2 y E3."""

from __future__ import annotations

import json
from pathlib import Path

from agente.expresion import Expr
from agente.simplex import resolver

RAIZ = Path(__file__).resolve().parents[1]


def cargar(nombre: str) -> dict:
    return json.loads((RAIZ / "ejemplos" / nombre).read_text(encoding="utf-8"))


def test_video():
    resultado = resolver(cargar("video.json"))
    assert resultado.estado == "optimo"
    assert resultado.z == Expr(2600)
    assert resultado.valores["X1"] == Expr(20)
    assert resultado.valores["X2"] == Expr(60)
    assert resultado.valores["S1"] == Expr(0)
    assert resultado.valores["S2"] == Expr(0)
    assert resultado.valores["S3"] == Expr(20)
    assert [precio.precio for precio in resultado.precios] == [Expr(10), Expr(20), Expr(0)]
    assert resultado.tablas[0].entra == "X1"
    assert resultado.tablas[0].sale == "S3"
    assert resultado.tablas[0].theta == Expr(40)
    assert "coinciden con el Simplex" in resultado.verificacion_texto
    assert "2600.0" not in resultado.markdown
    assert "0 S1" in resultado.forma_estandar


def test_e1():
    resultado = resolver(cargar("e1.json"))
    assert resultado.estado == "optimo"
    assert resultado.z == Expr(13)
    assert resultado.valores["X1"] == Expr(2)
    assert resultado.valores["X2"] == Expr(0)
    assert resultado.valores["X3"] == Expr(1)
    assert resultado.valores["S1"] == Expr(0)
    assert resultado.valores["S2"] == Expr(1)
    assert resultado.valores["S3"] == Expr(0)
    assert [precio.precio for precio in resultado.precios] == [Expr(1), Expr(0), Expr(1)]
    assert resultado.tablas[0].entra == "X1"
    assert resultado.tablas[0].sale == "S1"
    assert "coinciden con el Simplex" in resultado.verificacion_texto


def test_e2_gran_m():
    resultado = resolver(cargar("e2.json"))
    assert resultado.estado == "optimo"
    assert resultado.z == Expr(24)
    assert resultado.valores["X1"] == Expr(3)
    assert resultado.valores["X2"] == Expr(4)
    assert resultado.valores["S1"] == Expr(0)
    assert resultado.valores["S2"] == Expr(3)
    assert resultado.valores["S3"] == Expr(0)
    assert resultado.valores["A1"] == Expr(0)
    assert resultado.valores["A2"] == Expr(0)
    assert resultado.valores["A3"] == Expr(0)
    assert [precio.precio for precio in resultado.precios] == [Expr(1), Expr(0), Expr(2)]
    assert resultado.tablas[0].entra == "X2"
    assert resultado.tablas[0].sale == "A2"
    assert "3-4M" in resultado.markdown
    assert "M" in resultado.forma_estandar
    assert "1000000" not in resultado.markdown
    assert "Cj−Zj" in resultado.markdown
    assert "coinciden con el Simplex" in resultado.verificacion_texto


def test_e3_mixto():
    resultado = resolver(cargar("e3.json"))
    assert resultado.estado == "optimo"
    assert resultado.z == Expr(22)
    assert resultado.valores["X1"] == Expr(4)
    assert resultado.valores["X2"] == Expr(2)
    assert resultado.valores["S3"] == Expr(1)
    assert resultado.valores["S4"] == Expr(2)
    assert [precio.precio for precio in resultado.precios] == [Expr(2), Expr(1), Expr(0), Expr(0)]
    assert "coinciden con el Simplex" in resultado.verificacion_texto
    assert all(tabla.operaciones for tabla in resultado.tablas if not tabla.optima)
