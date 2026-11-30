# Manual del agente Simplex

Agente local de programación lineal. OpenAI interpreta el enunciado y explica el procedimiento. Un motor propio arma las tablas con fracciones exactas y con M simbólica. No se despliega en la nube: `python -m agente` abre http://127.0.0.1:8765 en este equipo. Si la explicación y el bloque del motor no coinciden, el bloque del motor es el que se entrega.

## Entrada

En el navegador se pega el enunciado, en lenguaje natural o como modelo, y se pulsa Resolver. El chat de la terminal (`python -m agente chat`) hace lo mismo y se cierra el texto con una línea en blanco. Antes de calcular, el agente pide lo que falte: sentido (maximizar o minimizar), coeficientes de Z y, en cada restricción, coeficientes, relación y lado derecho. No supone el sentido. Una variable ausente en una restricción se toma con coeficiente 0.

También acepta un archivo JSON, sin llamar a OpenAI:

```bash
python -m agente resolver ejemplos/video.json
```

```json
{
  "sentido": "max",
  "nombres": ["X1", "X2"],
  "objetivo": [40, 30],
  "restricciones": [
    {"coef": [2, 1], "relacion": "<=", "rhs": 100},
    {"coef": [1, 1], "relacion": "<=", "rhs": 80},
    {"coef": [1, 0], "relacion": "<=", "rhs": 40}
  ]
}
```

`sentido` es `max` o `min`. `relacion` es `<=`, `>=` o `=`. Los coeficientes pueden ser enteros o fracciones en texto (`"1/2"`). Los ejemplos `video.json`, `e1.json`, `e2.json` y `e3.json` son los de la rúbrica; se pueden cambiar los números.

El método lo elige el motor. Si todas las restricciones son `<=`, usa Simplex con holguras. Si hay alguna `>=` o `=`, usa la Gran M: exceso y artificial en cada `>=`, solo artificial en cada `=`. El costo de la artificial es `+M` al minimizar y `−M` al maximizar.

## Salida

La terminal imprime primero el bloque del motor y después la explicación. El bloque trae, en este orden:

1. Problema y forma estándar, con holguras, excesos, artificiales y la función penalizada.
2. Cada tabla al formato de Murthy: fila `Cj`; columnas `VB`, `Coef`, variables, `LD` y `θ`; filas `Zj` y `Cj − Zj`. Debajo van quién entra, quién sale, `θ`, el pivote y las operaciones `Fᵢ ← Fᵢ − (k) Fₚ`.
3. Resultado. En maximización se para cuando todo `Cj − Zj` es ≤ 0. En minimización, cuando todo es ≥ 0.
4. Precios sombra. En una `<=` es el `Zj` de su holgura; en una `>=` es el `Cj − Zj` de su exceso. Si esa variable está en la base, el precio sombra es 0.
5. Verificación independiente del pivoteo: sustitución en Z y en cada restricción, y enumeración de los vértices factibles.

En el ejercicio del video el bloque termina así:

```text
Z = 2600
X1 = 20
X2 = 60
S1 = 0
S2 = 0
S3 = 20
```

La sustitución da `Z = 40(20) + 30(60) = 2600`, las tres restricciones se cumplen y el mejor vértice coincide con ese punto. Los precios sombra son 10, 20 y 0.

Reglas que el bloque ya aplica y que la explicación debe citar: entra el `Cj − Zj` más positivo al maximizar y el más negativo al minimizar; sale la menor `θ` con `aᵢⱼ > 0`; un empate se anuncia y se rompe por el menor subíndice; `θ = 0` indica degeneración; si no hay `aᵢⱼ > 0`, el problema no está acotado; si una artificial queda positiva en la base, es infactible.

## Limitaciones

- La explicación necesita internet y `OPENAI_API_KEY`. El comando `resolver` no los necesita.
- Todas las variables son continuas y ≥ 0. No resuelve variables libres ni variables enteras.
- M no se reemplaza por un número. Las tablas no usan decimales.
- Un lado derecho negativo se multiplica por −1 y se invierte la desigualdad. El bloque lo indica, y los precios sombra se refieren a esa forma ya normalizada.
- El precio sombra 0 de una variable que está en la base no distingue un dual degenerado: si hay degeneración, el precio puede no ser único.
- La enumeración de vértices se omite si hay más de 20 000 combinaciones. Los ejercicios de la rúbrica quedan muy por debajo.
- El agente no abre Excel ni GeoGebra. Esa comprobación externa la hace el equipo, como pide el video.
