"""Método Simplex y Gran M con fracciones exactas."""

from __future__ import annotations

from dataclasses import dataclass, field

from agente.expresion import Expr, a_fraccion

MAX_ITERACIONES = 100
_SENTIDO_MAX = {"max", "maximizar", "maximizacion", "maximización"}
_SENTIDO_MIN = {"min", "minimizar", "minimizacion", "minimización"}
_RELACIONES = {
    "<=": "<=",
    "≤": "<=",
    "le": "<=",
    ">=": ">=",
    "≥": ">=",
    "ge": ">=",
    "=": "=",
    "==": "=",
}


class ProblemaInvalido(ValueError):
    """El programa lineal no trae los datos necesarios."""


@dataclass
class Restriccion:
    coef: list[Expr]
    relacion: str
    rhs: Expr
    invertida: bool = False


@dataclass
class Problema:
    sentido: str
    objetivo: list[Expr]
    restricciones: list[Restriccion]
    nombres: list[str]


@dataclass
class Columna:
    nombre: str
    costo: Expr
    tipo: str
    restriccion: int | None


@dataclass
class FilaTabla:
    vb: str
    coef: Expr
    valores: list[Expr]
    ld: Expr
    theta: str


@dataclass
class Tabla:
    numero: int
    nombres: list[str]
    costos: list[Expr]
    filas: list[FilaTabla]
    zj: list[Expr]
    zj_ld: Expr
    cj_zj: list[Expr]
    entra: str | None = None
    sale: str | None = None
    theta: Expr | None = None
    pivote: Expr | None = None
    empate_entrada: list[str] = field(default_factory=list)
    empate_salida: list[str] = field(default_factory=list)
    operaciones: list[str] = field(default_factory=list)
    optima: bool = False
    no_acotada: bool = False
    degenerada: bool = False


@dataclass
class PrecioSombra:
    restriccion: int
    relacion: str
    variable: str
    valor: Expr
    precio: Expr


@dataclass
class Resultado:
    problema: Problema
    estado: str
    mensaje: str
    z: Expr | None
    valores: dict[str, Expr]
    columnas: list[Columna]
    tablas: list[Tabla]
    precios: list[PrecioSombra]
    forma_estandar: str
    iteraciones: int
    verificacion_texto: str = ""
    markdown: str = ""

    @property
    def variables(self) -> dict[str, Expr]:
        nombres = set(self.problema.nombres)
        return {nombre: valor for nombre, valor in self.valores.items() if nombre in nombres}


def resolver(datos: dict) -> Resultado:
    """Resuelve un programa lineal y deja listo el procedimiento en Markdown."""
    problema = leer_problema(datos)
    resultado = _simplex(problema)
    from agente.verificar import verificar

    resultado.verificacion_texto = verificar(resultado)
    from agente.formato import presentar

    resultado.markdown = presentar(resultado)
    return resultado


def leer_problema(datos: dict) -> Problema:
    if not isinstance(datos, dict):
        raise ProblemaInvalido("El problema debe ser un objeto con sentido, objetivo y restricciones")
    if "sentido" not in datos or "objetivo" not in datos or "restricciones" not in datos:
        raise ProblemaInvalido("Faltan sentido, objetivo o restricciones")

    sentido_bruto = str(datos["sentido"]).strip().lower()
    if sentido_bruto in _SENTIDO_MAX:
        sentido = "max"
    elif sentido_bruto in _SENTIDO_MIN:
        sentido = "min"
    else:
        raise ProblemaInvalido("El sentido debe ser max o min")

    objetivo_bruto = datos["objetivo"]
    if not isinstance(objetivo_bruto, list) or not objetivo_bruto:
        raise ProblemaInvalido("El objetivo necesita al menos un coeficiente")
    objetivo = [Expr(a_fraccion(valor)) for valor in objetivo_bruto]

    nombres_brutos = datos.get("nombres")
    if nombres_brutos is None:
        nombres = [f"X{j + 1}" for j in range(len(objetivo))]
    else:
        if not isinstance(nombres_brutos, list) or len(nombres_brutos) != len(objetivo):
            raise ProblemaInvalido("Los nombres deben coincidir con el número de variables")
        nombres = [str(nombre).strip() for nombre in nombres_brutos]
        if any(not nombre for nombre in nombres) or len(set(nombres)) != len(nombres):
            raise ProblemaInvalido("Los nombres de las variables deben ser únicos y no vacíos")

    restricciones_brutas = datos["restricciones"]
    if not isinstance(restricciones_brutas, list):
        raise ProblemaInvalido("Las restricciones deben ir en una lista")

    restricciones: list[Restriccion] = []
    for indice, cruda in enumerate(restricciones_brutas, start=1):
        if not isinstance(cruda, dict):
            raise ProblemaInvalido(f"La restricción {indice} está incompleta")
        if "coef" not in cruda or "relacion" not in cruda or "rhs" not in cruda:
            raise ProblemaInvalido(f"La restricción {indice} necesita coef, relacion y rhs")
        relacion = _RELACIONES.get(str(cruda["relacion"]).strip())
        if relacion is None:
            raise ProblemaInvalido(f"La restricción {indice} usa una relación desconocida")
        coef_bruto = cruda["coef"]
        if not isinstance(coef_bruto, list) or len(coef_bruto) != len(objetivo):
            raise ProblemaInvalido(
                f"La restricción {indice} debe tener {len(objetivo)} coeficientes"
            )
        coef = [Expr(a_fraccion(valor)) for valor in coef_bruto]
        rhs = Expr(a_fraccion(cruda["rhs"]))
        invertida = False
        if rhs.es_negativo():
            coef = [-valor for valor in coef]
            rhs = -rhs
            invertida = True
            if relacion == "<=":
                relacion = ">="
            elif relacion == ">=":
                relacion = "<="
        restricciones.append(Restriccion(coef, relacion, rhs, invertida))

    return Problema(sentido, objetivo, restricciones, nombres)


def _simplex(problema: Problema) -> Resultado:
    columnas, matriz, ld, base = _forma_estandar(problema)
    # El texto queda fijo antes de pivotear: la matriz sí cambia en cada iteración.
    forma_estandar = _texto_forma_estandar(problema, columnas, matriz, ld)
    if not problema.restricciones:
        return _sin_restricciones(problema, columnas, forma_estandar)

    tablas: list[Tabla] = []
    estado = "optimo"
    mensaje = ""

    for numero in range(1, MAX_ITERACIONES + 1):
        zj, zj_ld, cj_zj = _filas_z(matriz, ld, base, columnas)
        entra, empate_entrada = _variable_entrante(problema.sentido, cj_zj, columnas)
        filas, theta, sale, empate_salida, pivote, no_acotada = _evaluar_salida(
            matriz, ld, base, columnas, entra
        )
        tabla = Tabla(
            numero=numero,
            nombres=[columna.nombre for columna in columnas],
            costos=[columna.costo for columna in columnas],
            filas=filas,
            zj=zj,
            zj_ld=zj_ld,
            cj_zj=cj_zj,
            entra=None if entra is None else columnas[entra].nombre,
            sale=None if sale is None else columnas[base[sale]].nombre,
            theta=theta,
            pivote=pivote,
            empate_entrada=empate_entrada,
            empate_salida=empate_salida,
            optima=entra is None,
            no_acotada=no_acotada,
            degenerada=theta == 0,
        )
        if entra is None or no_acotada:
            tablas.append(tabla)
            if no_acotada:
                estado = "no_acotado"
                mensaje = (
                    f"Entra {tabla.entra} y su columna no tiene aij > 0. "
                    "El problema no está acotado."
                )
            break

        _pivotear(matriz, ld, sale, entra, tabla)
        tablas.append(tabla)
        base[sale] = entra
    else:
        estado = "error"
        mensaje = "Se alcanzó el límite de iteraciones antes de cumplir el criterio de parada."

    zj, zj_ld, cj_zj = _filas_z(matriz, ld, base, columnas)
    valores = {columna.nombre: Expr(0) for columna in columnas}
    for fila, columna in enumerate(base):
        valores[columnas[columna].nombre] = ld[fila]

    if estado == "optimo":
        artificiales = [
            columnas[columna].nombre
            for fila, columna in enumerate(base)
            if columnas[columna].tipo == "artificial" and not ld[fila].es_cero()
        ]
        if artificiales:
            estado = "infactible"
            mensaje = (
                "Se cumple el criterio de parada, pero "
                + ", ".join(f"{nombre} = {valores[nombre]}" for nombre in artificiales)
                + " sigue en la base con valor distinto de cero. El problema es infactible."
            )
        else:
            regla = "≤ 0" if problema.sentido == "max" else "≥ 0"
            mensaje = f"Todos los Cj−Zj son {regla}. La solución es óptima."

    precios = _precios_sombra(problema, columnas, base, zj, valores) if estado == "optimo" else []
    return Resultado(
        problema=problema,
        estado=estado,
        mensaje=mensaje,
        z=zj_ld if estado == "optimo" else None,
        valores=valores,
        columnas=columnas,
        tablas=tablas,
        precios=precios,
        forma_estandar=forma_estandar,
        iteraciones=sum(1 for tabla in tablas if tabla.operaciones),
    )


def _sin_restricciones(problema: Problema, columnas: list[Columna], forma_estandar: str) -> Resultado:
    mejora = [
        columna.nombre
        for columna in columnas
        if (problema.sentido == "max" and columna.costo.es_positivo())
        or (problema.sentido == "min" and columna.costo.es_negativo())
    ]
    if mejora:
        estado = "no_acotado"
        mensaje = "No hay restricciones y la función objetivo mejora sin límite."
        valores = {columna.nombre: Expr(0) for columna in columnas}
        z = None
    else:
        estado = "optimo"
        mensaje = "Sin restricciones que limiten, el óptimo está en el origen."
        valores = {columna.nombre: Expr(0) for columna in columnas}
        z = Expr(0)
    return Resultado(
        problema=problema,
        estado=estado,
        mensaje=mensaje,
        z=z,
        valores=valores,
        columnas=columnas,
        tablas=[],
        precios=[],
        forma_estandar=forma_estandar,
        iteraciones=0,
    )


def _forma_estandar(
    problema: Problema,
) -> tuple[list[Columna], list[list[Expr]], list[Expr], list[int]]:
    columnas = [
        Columna(nombre, costo, "decision", None)
        for nombre, costo in zip(problema.nombres, problema.objetivo, strict=True)
    ]
    filas = len(problema.restricciones)
    matriz = [[Expr(0) for _ in range(len(columnas))] for _ in range(filas)]
    ld: list[Expr] = []
    for i, restriccion in enumerate(problema.restricciones):
        for j, coef in enumerate(restriccion.coef):
            matriz[i][j] = coef
        ld.append(restriccion.rhs)

    costo_m = Expr(0, 1) if problema.sentido == "min" else Expr(0, -1)
    for i, restriccion in enumerate(problema.restricciones):
        if restriccion.relacion == "<=":
            _agregar_columna(columnas, matriz, f"S{i + 1}", Expr(0), "holgura", i, Expr(1))
        elif restriccion.relacion == ">=":
            _agregar_columna(columnas, matriz, f"S{i + 1}", Expr(0), "exceso", i, Expr(-1))
            _agregar_columna(columnas, matriz, f"A{i + 1}", costo_m, "artificial", i, Expr(1))
        else:
            _agregar_columna(columnas, matriz, f"A{i + 1}", costo_m, "artificial", i, Expr(1))

    base: list[int] = []
    for i, restriccion in enumerate(problema.restricciones):
        nombre = f"S{i + 1}" if restriccion.relacion == "<=" else f"A{i + 1}"
        base.append(next(k for k, columna in enumerate(columnas) if columna.nombre == nombre))
    return columnas, matriz, ld, base


def _agregar_columna(
    columnas: list[Columna],
    matriz: list[list[Expr]],
    nombre: str,
    costo: Expr,
    tipo: str,
    restriccion: int,
    uno: Expr,
) -> None:
    columnas.append(Columna(nombre, costo, tipo, restriccion))
    for i, fila in enumerate(matriz):
        fila.append(uno if i == restriccion else Expr(0))


def _filas_z(
    matriz: list[list[Expr]],
    ld: list[Expr],
    base: list[int],
    columnas: list[Columna],
) -> tuple[list[Expr], Expr, list[Expr]]:
    ancho = len(columnas)
    zj = [Expr(0) for _ in range(ancho)]
    zj_ld = Expr(0)
    for i, fila in enumerate(matriz):
        cb = columnas[base[i]].costo
        for j in range(ancho):
            zj[j] = zj[j] + cb * fila[j]
        zj_ld = zj_ld + cb * ld[i]
    cj_zj = [columnas[j].costo - zj[j] for j in range(ancho)]
    return zj, zj_ld, cj_zj


def _variable_entrante(
    sentido: str, cj_zj: list[Expr], columnas: list[Columna]
) -> tuple[int | None, list[str]]:
    if sentido == "max":
        candidatos = [j for j, valor in enumerate(cj_zj) if valor.es_positivo()]
    else:
        candidatos = [j for j, valor in enumerate(cj_zj) if valor.es_negativo()]
    if not candidatos:
        return None, []
    mejor = max(cj_zj[j] for j in candidatos) if sentido == "max" else min(cj_zj[j] for j in candidatos)
    empates = [j for j in candidatos if cj_zj[j] == mejor]
    return min(empates), [columnas[j].nombre for j in empates]


def _evaluar_salida(
    matriz: list[list[Expr]],
    ld: list[Expr],
    base: list[int],
    columnas: list[Columna],
    entra: int | None,
) -> tuple[list[FilaTabla], Expr | None, int | None, list[str], Expr | None, bool]:
    thetas: list[tuple[Expr, int]] = []
    if entra is not None:
        for i, fila in enumerate(matriz):
            coef = fila[entra]
            if coef.b == 0 and coef.a > 0:
                thetas.append((ld[i] / coef, i))

    sale: int | None = None
    theta: Expr | None = None
    empate_salida: list[str] = []
    pivote: Expr | None = None
    no_acotada = entra is not None and not thetas
    if thetas:
        menor = min(valor for valor, _fila in thetas)
        filas = [fila for valor, fila in thetas if valor == menor]
        sale = min(filas)
        theta = menor
        empate_salida = [columnas[base[fila]].nombre for fila in filas]
        pivote = matriz[sale][entra]

    filas_tabla: list[FilaTabla] = []
    for i, fila in enumerate(matriz):
        texto_theta = "—"
        if entra is not None and thetas:
            coef = fila[entra]
            if coef.b == 0 and coef.a > 0:
                texto_theta = str(ld[i] / coef)
        filas_tabla.append(
            FilaTabla(
                vb=columnas[base[i]].nombre,
                coef=columnas[base[i]].costo,
                valores=list(fila),
                ld=ld[i],
                theta=texto_theta,
            )
        )
    return filas_tabla, theta, sale, empate_salida, pivote, no_acotada


def _pivotear(
    matriz: list[list[Expr]],
    ld: list[Expr],
    fila_sale: int,
    columna_entra: int,
    tabla: Tabla,
) -> None:
    pivote = matriz[fila_sale][columna_entra]
    tabla.operaciones.append(f"F{fila_sale + 1} ← F{fila_sale + 1} / ({pivote})")
    nueva_pivote = [valor / pivote for valor in matriz[fila_sale]]
    nuevo_ld = ld[fila_sale] / pivote

    for i, fila in enumerate(matriz):
        if i == fila_sale:
            matriz[i] = nueva_pivote
            ld[i] = nuevo_ld
            continue
        factor = fila[columna_entra]
        if factor.es_cero():
            continue
        if factor.es_negativo() and factor.b == 0:
            tabla.operaciones.append(f"F{i + 1} ← F{i + 1} + ({-factor}) F{fila_sale + 1}")
        else:
            tabla.operaciones.append(f"F{i + 1} ← F{i + 1} − ({factor}) F{fila_sale + 1}")
        matriz[i] = [valor - factor * nuevo for valor, nuevo in zip(fila, nueva_pivote, strict=True)]
        ld[i] = ld[i] - factor * nuevo_ld


def _precios_sombra(
    problema: Problema,
    columnas: list[Columna],
    base: list[int],
    zj: list[Expr],
    valores: dict[str, Expr],
) -> list[PrecioSombra]:
    en_base = set(base)
    precios: list[PrecioSombra] = []
    for i, restriccion in enumerate(problema.restricciones):
        if restriccion.relacion == "<=":
            tipo = "holgura"
        elif restriccion.relacion == ">=":
            tipo = "exceso"
        else:
            tipo = "artificial"
        columna = next(
            indice
            for indice, item in enumerate(columnas)
            if item.restriccion == i and item.tipo == tipo
        )
        if columna in en_base:
            precio = Expr(0)
        elif tipo == "exceso":
            # La columna del exceso entra con −1, así que dZ/db = −Zj.
            precio = -zj[columna]
        else:
            precio = zj[columna]
        precios.append(
            PrecioSombra(
                restriccion=i + 1,
                relacion=restriccion.relacion,
                variable=columnas[columna].nombre,
                valor=valores[columnas[columna].nombre],
                precio=precio,
            )
        )
    return precios


def _texto_forma_estandar(
    problema: Problema,
    columnas: list[Columna],
    matriz: list[list[Expr]],
    _ld: list[Expr],
) -> str:
    sentido = "Max" if problema.sentido == "max" else "Min"
    objetivo = juntar_terminos(
        [(columna.costo, columna.nombre) for columna in columnas],
        incluir_ceros=True,
    )
    lineas = [f"{sentido} Z = {objetivo}"]
    if any(columna.tipo == "artificial" for columna in columnas):
        lineas.append("La función ya incluye el costo M de cada variable artificial.")
    for i, restriccion in enumerate(problema.restricciones):
        terminos = juntar_terminos(
            [(matriz[i][j], columnas[j].nombre) for j in range(len(columnas))]
        )
        nota = " (se multiplicó por −1 porque el lado derecho era negativo)" if restriccion.invertida else ""
        lineas.append(f"R{i + 1}: {terminos} = {restriccion.rhs}{nota}")
    if columnas:
        lineas.append("Todas las variables son ≥ 0.")
    return "\n".join(lineas)


def juntar_terminos(pares: list[tuple[Expr, str]], incluir_ceros: bool = False) -> str:
    partes: list[str] = []
    for coef, nombre in pares:
        if coef.es_cero():
            if not incluir_ceros:
                continue
            partes.append(f"+ 0 {nombre}" if partes else f"0 {nombre}")
            continue
        if not partes:
            if coef == 1:
                partes.append(nombre)
            elif coef == -1:
                partes.append(f"−{nombre}")
            else:
                partes.append(f"{coef} {nombre}")
            continue
        if coef.es_positivo():
            if coef == 1:
                partes.append(f"+ {nombre}")
            else:
                partes.append(f"+ {coef} {nombre}")
        elif coef == -1:
            partes.append(f"− {nombre}")
        else:
            partes.append(f"− {-coef} {nombre}")
    return " ".join(partes) if partes else "0"
