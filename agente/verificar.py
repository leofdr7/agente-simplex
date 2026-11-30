"""Verificación independiente del pivoteo: sustitución y vértices."""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from itertools import combinations
from math import comb

from agente.expresion import Expr
from agente.simplex import Problema, Resultado

_TOPE_COMBINACIONES = 20_000


@dataclass
class Vertice:
    valores: list[Fraction]
    z: Fraction
    activas: tuple[str, ...]


@dataclass
class Censo:
    vertices: list[Vertice]
    mejor: Vertice | None
    omitido: bool
    revisadas: int


def verificar(resultado: Resultado) -> str:
    censo = enumerar_vertices(resultado.problema)
    if resultado.estado == "optimo":
        return _verificar_optimo(resultado, censo)
    if resultado.estado == "infactible":
        return _verificar_infactible(censo)
    if resultado.estado == "no_acotado":
        return _verificar_no_acotado(resultado, censo)
    return "El motor no produjo una solución que se pueda verificar."


def enumerar_vertices(problema: Problema) -> Censo:
    nombres = problema.nombres
    n = len(nombres)
    if n == 0:
        return Censo([], None, False, 0)

    ecuaciones: list[tuple[list[Fraction], Fraction, str]] = []
    for i, restriccion in enumerate(problema.restricciones, start=1):
        ecuaciones.append(
            (
                [_racional(coef) for coef in restriccion.coef],
                _racional(restriccion.rhs),
                f"R{i}",
            )
        )
    for j, nombre in enumerate(nombres):
        coeficientes = [Fraction(0) for _ in range(n)]
        coeficientes[j] = Fraction(1)
        ecuaciones.append((coeficientes, Fraction(0), f"{nombre}=0"))

    if comb(len(ecuaciones), n) > _TOPE_COMBINACIONES:
        return Censo([], None, True, 0)

    vistos: set[tuple[Fraction, ...]] = set()
    vertices: list[Vertice] = []
    for combo in combinations(range(len(ecuaciones)), n):
        filas = [ecuaciones[k][0] for k in combo]
        lados = [ecuaciones[k][1] for k in combo]
        solucion = _sistema(filas, lados)
        if solucion is None or not _factible(solucion, problema):
            continue
        clave = tuple(solucion)
        if clave in vistos:
            continue
        vistos.add(clave)
        z = sum((_racional(problema.objetivo[j]) * solucion[j] for j in range(n)), Fraction(0))
        activas = tuple(ecuaciones[k][2] for k in combo)
        vertices.append(Vertice(solucion, z, activas))

    punto = _punto(problema, None)
    mejor = _mejor(vertices, problema.sentido, punto)
    return Censo(vertices, mejor, False, len(vertices))


def _verificar_optimo(resultado: Resultado, censo: Censo) -> str:
    problema = resultado.problema
    punto = _punto(problema, resultado)
    lineas = ["Sustitución de la solución del Simplex:"]
    if punto is None:
        lineas.append("Alguna variable de decisión conserva M y no se puede sustituir.")
        return "\n".join(lineas)

    z_sustitucion = sum(
        (_racional(problema.objetivo[j]) * punto[j] for j in range(len(punto))),
        Fraction(0),
    )
    lineas.append(f"Z = {_cuenta(problema.objetivo, punto)} = {_fraccion(z_sustitucion)}.")

    factible = True
    for i, restriccion in enumerate(problema.restricciones, start=1):
        lhs = sum(
            (_racional(restriccion.coef[j]) * punto[j] for j in range(len(punto))),
            Fraction(0),
        )
        rhs = _racional(restriccion.rhs)
        izquierda = _cuenta(restriccion.coef, punto)
        if restriccion.relacion == "<=":
            cumple = lhs <= rhs
            holgura = rhs - lhs
            detalle = f"holgura = {_fraccion(holgura)}"
        elif restriccion.relacion == ">=":
            cumple = lhs >= rhs
            exceso = lhs - rhs
            detalle = f"exceso = {_fraccion(exceso)}"
        else:
            cumple = lhs == rhs
            detalle = "igualdad"
        factible = factible and cumple
        estado = "Se cumple" if cumple else "No se cumple"
        lineas.append(f"R{i}: {izquierda} = {_fraccion(lhs)} { _simbolo(restriccion.relacion)} {restriccion.rhs}. {estado}; {detalle}.")

    if censo.omitido:
        lineas.append("La enumeración de vértices se omitió: hay demasiadas combinaciones para este tamaño.")
        coinciden = factible and resultado.z == Expr(z_sustitucion)
    elif censo.mejor is None:
        lineas.append("Enumeración de vértices: no apareció ningún punto factible.")
        coinciden = False
    else:
        asignacion = ", ".join(
            f"{nombre} = {_fraccion(valor)}"
            for nombre, valor in zip(problema.nombres, censo.mejor.valores, strict=True)
        )
        lineas.append(
            f"Enumeración de vértices: {len(censo.vertices)} punto(s) factible(s). "
            f"El mejor es {asignacion}, con Z = {_fraccion(censo.mejor.z)}."
        )
        esta = any(vertice.valores == punto for vertice in censo.vertices)
        if not esta:
            lineas.append("El punto del Simplex no apareció entre esos vértices.")
        coinciden = (
            factible
            and esta
            and resultado.z == Expr(z_sustitucion)
            and resultado.z == Expr(censo.mejor.z)
        )

    if coinciden:
        lineas.append("La sustitución y la enumeración de vértices coinciden con el Simplex.")
    else:
        lineas.append("La verificación independiente no coincide con el Simplex.")
    return "\n".join(lineas)


def _verificar_infactible(censo: Censo) -> str:
    lineas = [
        "Sustitución: la base final no es una solución factible, porque una artificial quedó con valor positivo."
    ]
    if censo.omitido:
        lineas.append("La enumeración de vértices se omitió por el tamaño del problema.")
        return "\n".join(lineas)
    if censo.vertices:
        lineas.append("La enumeración de vértices encontró puntos factibles. Los dos métodos no coinciden.")
    else:
        lineas.append("Enumeración de vértices: ningún sistema de restricciones activas produjo un punto factible.")
        lineas.append("Los dos métodos coinciden: el problema es infactible.")
    return "\n".join(lineas)


def _verificar_no_acotado(resultado: Resultado, censo: Censo) -> str:
    entra = ""
    for tabla in resultado.tablas:
        if tabla.no_acotada and tabla.entra:
            entra = tabla.entra
    linea_entra = f" La columna de {entra} no tiene aij > 0." if entra else ""
    lineas = [
        "No hay óptimo finito que sustituir."
        + linea_entra
        + " Esa dirección mejora Z sin límite, así que el problema no está acotado."
    ]
    if censo.omitido:
        lineas.append("La enumeración de vértices se omitió por el tamaño del problema.")
    elif censo.mejor is None:
        lineas.append("Tampoco apareció un vértice factible.")
    else:
        lineas.append(
            f"Hay vértices factibles; el mejor Z alcanzado en un vértice es {_fraccion(censo.mejor.z)}. "
            "Ese valor no es el óptimo: el Simplex encontró una arista infinita de mejora."
        )
    return "\n".join(lineas)


def _punto(problema: Problema, resultado: Resultado | None) -> list[Fraction] | None:
    if resultado is None:
        return None
    punto: list[Fraction] = []
    for nombre in problema.nombres:
        valor = resultado.valores[nombre]
        if valor.b != 0:
            return None
        punto.append(valor.a)
    return punto


def _mejor(vertices: list[Vertice], sentido: str, punto: list[Fraction] | None) -> Vertice | None:
    if not vertices:
        return None

    def coincide(vertice: Vertice) -> bool:
        return punto is not None and vertice.valores == punto

    if sentido == "max":
        return max(vertices, key=lambda vertice: (vertice.z, coincide(vertice)))
    return min(vertices, key=lambda vertice: (vertice.z, not coincide(vertice)))


def _factible(punto: list[Fraction], problema: Problema) -> bool:
    if any(valor < 0 for valor in punto):
        return False
    for restriccion in problema.restricciones:
        lhs = sum(
            (_racional(restriccion.coef[j]) * punto[j] for j in range(len(punto))),
            Fraction(0),
        )
        rhs = _racional(restriccion.rhs)
        if restriccion.relacion == "<=" and lhs > rhs:
            return False
        if restriccion.relacion == ">=" and lhs < rhs:
            return False
        if restriccion.relacion == "=" and lhs != rhs:
            return False
    return True


def _sistema(filas: list[list[Fraction]], lados: list[Fraction]) -> list[Fraction] | None:
    n = len(filas)
    matriz = [list(fila) for fila in filas]
    lado = list(lados)
    for columna in range(n):
        pivote = next((fila for fila in range(columna, n) if matriz[fila][columna] != 0), None)
        if pivote is None:
            return None
        matriz[columna], matriz[pivote] = matriz[pivote], matriz[columna]
        lado[columna], lado[pivote] = lado[pivote], lado[columna]
        divisor = matriz[columna][columna]
        for j in range(columna, n):
            matriz[columna][j] /= divisor
        lado[columna] /= divisor
        for i in range(n):
            if i == columna or matriz[i][columna] == 0:
                continue
            factor = matriz[i][columna]
            for j in range(columna, n):
                matriz[i][j] -= factor * matriz[columna][j]
            lado[i] -= factor * lado[columna]
    return lado


def _cuenta(coeficientes: list[Expr], punto: list[Fraction]) -> str:
    partes: list[str] = []
    for coef, valor in zip(coeficientes, punto, strict=True):
        if coef.es_cero():
            continue
        if not partes:
            partes.append(f"{coef}({_fraccion(valor)})")
        elif coef.es_negativo():
            partes.append(f"− {-coef}({_fraccion(valor)})")
        else:
            partes.append(f"+ {coef}({_fraccion(valor)})")
    return " ".join(partes) if partes else "0"


def _racional(expr: Expr) -> Fraction:
    if expr.b != 0:
        raise ValueError(f"Se esperaba un coeficiente sin M y llegó {expr}")
    return expr.a


def _fraccion(valor: Fraction) -> str:
    if valor.denominator == 1:
        return str(valor.numerator)
    return f"{valor.numerator}/{valor.denominator}"


def _simbolo(relacion: str) -> str:
    return {"<=": "≤", ">=": "≥", "=": "="}[relacion]
