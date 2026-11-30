"""Tablas de Murthy y procedimiento en Markdown."""

from __future__ import annotations

from agente.simplex import PrecioSombra, Resultado, Tabla, juntar_terminos

_SIMBOLO = {"<=": "≤", ">=": "≥", "=": "="}


def presentar(resultado: Resultado) -> str:
    problema = resultado.problema
    partes = [
        "Usa estas cifras tal cual. No las recalcules.",
        "",
        "## Problema",
        _problema(resultado),
        "",
        "## Forma estándar",
        resultado.forma_estandar,
        "",
        "## Iteraciones",
    ]
    if not resultado.tablas:
        partes.append("No hubo tablas: el problema no tiene restricciones.")
    for tabla in resultado.tablas:
        partes.append("")
        partes.append(f"### Tabla {tabla.numero}")
        partes.append("")
        partes.append(tabla_markdown(tabla))
        partes.append("")
        partes.append(f"Z = {tabla.zj_ld}")
        partes.extend(decision(tabla, problema.sentido))
    partes.extend(["", "## Resultado", resultado.mensaje])
    if resultado.estado == "optimo":
        partes.append(f"Z = {resultado.z}")
        partes.extend(_valores(resultado))
    elif resultado.estado == "infactible":
        partes.append("Base final, con al menos una artificial distinta de cero:")
        partes.extend(_valores(resultado))
    elif resultado.tablas:
        partes.append("Base al detenerse, que no es un óptimo:")
        partes.extend(_valores(resultado))
    if resultado.precios:
        partes.extend(["", "## Precios sombra"])
        partes.extend(_sombra(precio) for precio in resultado.precios)
    if resultado.verificacion_texto:
        partes.extend(["", "## Verificación", resultado.verificacion_texto])
    return "\n".join(partes).rstrip() + "\n"


def tabla_markdown(tabla: Tabla) -> str:
    cj = ["Cj", "", *[str(costo) for costo in tabla.costos], "", ""]
    cabecera = ["VB", "Coef", *tabla.nombres, "LD", "θ"]
    cuerpo = [
        [fila.vb, str(fila.coef), *[str(valor) for valor in fila.valores], str(fila.ld), fila.theta]
        for fila in tabla.filas
    ]
    zj = ["Zj", "", *[str(valor) for valor in tabla.zj], str(tabla.zj_ld), ""]
    cj_zj = ["Cj−Zj", "", *[str(valor) for valor in tabla.cj_zj], "", ""]
    filas = [cj, cabecera, *cuerpo, zj, cj_zj]
    anchos = [max(len(fila[i]) for fila in filas) for i in range(len(cabecera))]
    separador = "| " + " | ".join("-" * ancho for ancho in anchos) + " |"
    lineas = [_linea(cj, anchos), _linea(cabecera, anchos), separador]
    lineas.extend(_linea(fila, anchos) for fila in cuerpo)
    lineas.append(_linea(zj, anchos))
    lineas.append(_linea(cj_zj, anchos))
    return "\n".join(lineas)


def decision(tabla: Tabla, sentido: str) -> list[str]:
    lineas: list[str] = []
    if len(tabla.empate_entrada) > 1:
        nombres = ", ".join(tabla.empate_entrada)
        lineas.append(
            f"Empate de entrada entre {nombres}. "
            f"Se elige {tabla.entra} por tener el menor subíndice."
        )
    if tabla.optima:
        regla = "≤ 0" if sentido == "max" else "≥ 0"
        lineas.append(f"Parada: todos los Cj−Zj son {regla}.")
        return lineas
    if tabla.entra is not None:
        valor = tabla.cj_zj[tabla.nombres.index(tabla.entra)]
        comparacion = "el más positivo" if sentido == "max" else "el más negativo"
        lineas.append(f"Entra {tabla.entra} porque Cj−Zj = {valor} es {comparacion}.")
    if tabla.no_acotada:
        lineas.append(f"La columna de {tabla.entra} no tiene aij > 0. No hay fila que pueda salir.")
        lineas.append("El problema no está acotado.")
        return lineas
    if len(tabla.empate_salida) > 1:
        nombres = ", ".join(tabla.empate_salida)
        lineas.append(
            f"Empate de salida entre {nombres}, con la misma θ. "
            f"Se elige {tabla.sale} por tener el menor subíndice."
        )
    if tabla.sale is not None:
        lineas.append(f"Sale {tabla.sale} porque θ = {tabla.theta} es la menor razón con aij > 0.")
        lineas.append(f"Pivote: {tabla.pivote} (fila de {tabla.sale}, columna {tabla.entra}).")
    if tabla.degenerada:
        lineas.append("θ = 0: la solución de la siguiente tabla es degenerada.")
    if tabla.operaciones:
        lineas.append("Operaciones de fila, con la fila pivote ya normalizada:")
        lineas.extend(f"- {operacion}" for operacion in tabla.operaciones)
    return lineas


def _problema(resultado: Resultado) -> str:
    problema = resultado.problema
    sentido = "Max" if problema.sentido == "max" else "Min"
    objetivo = juntar_terminos(list(zip(problema.objetivo, problema.nombres, strict=True)))
    lineas = [f"{sentido} Z = {objetivo}", "sujeto a"]
    for i, restriccion in enumerate(problema.restricciones, start=1):
        izquierda = juntar_terminos(list(zip(restriccion.coef, problema.nombres, strict=True)))
        simbolo = _SIMBOLO[restriccion.relacion]
        lineas.append(f"R{i}: {izquierda} {simbolo} {restriccion.rhs}")
    if problema.nombres:
        lineas.append(", ".join(problema.nombres) + " ≥ 0")
    return "\n".join(lineas)


def _valores(resultado: Resultado) -> list[str]:
    return [f"{columna.nombre} = {resultado.valores[columna.nombre]}" for columna in resultado.columnas]


def _sombra(precio: PrecioSombra) -> str:
    simbolo = _SIMBOLO[precio.relacion]
    if precio.relacion == "<=":
        pieza = f"holgura {precio.variable} = {precio.valor}"
    elif precio.relacion == ">=":
        pieza = f"exceso {precio.variable} = {precio.valor}"
    else:
        pieza = f"artificial {precio.variable} = {precio.valor}"
    return (
        f"R{precio.restriccion} ({simbolo}): {pieza}. Precio sombra = {precio.precio}. "
        "Aumentar el lado derecho en una unidad cambia Z en esa cantidad."
    )


def _linea(celdas: list[str], anchos: list[int]) -> str:
    return "| " + " | ".join(celda.ljust(anchos[i]) for i, celda in enumerate(celdas)) + " |"
