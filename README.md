# Agente Simplex

Agente local para el método Simplex y la Gran M (formato Murthy). No se despliega: corre en esta máquina. OpenAI explica el procedimiento; el motor de `agente/simplex.py` calcula las tablas con fracciones exactas y M simbólica.

Las instrucciones que usa el modelo están en [instrucciones_sistema.md](instrucciones_sistema.md). El manual de entrada, salida y limitaciones está en [MANUAL.md](MANUAL.md).

## Preparar

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

En `.env`, pon la clave en `OPENAI_API_KEY`. `OPENAI_MODEL` vale `gpt-4.1` si lo dejas vacío.

## Usar

Interfaz en el navegador, solo en este equipo:

```bash
python -m agente
```

Se abre http://127.0.0.1:8765. Ahí se pega el enunciado, se ven las tablas del motor y, si hay clave, la explicación del modelo. Los cuatro ejercicios de la rúbrica están como botones. `Ver tablas` no llama a OpenAI.

## Enlace para el profesor

El profesor abre un enlace en su navegador, cualquier día, sin instalar nada. El enlace lleva la clave de acceso `ufg-simplex-4`:

```text
https://leofdr7-agente-simplex.onrender.com/?clave=ufg-simplex-4
```

Esa dirección existe después de publicar el repo en Render con el botón:

https://render.com/deploy?repo=https://github.com/leofdr7/agente-simplex

Render pide `OPENAI_API_KEY` una vez. La primera visita, si el servicio estaba dormido, puede tardar cerca de un minuto.

El chat de la terminal sigue disponible:

```bash
python -m agente chat
```

Pega el enunciado y termina con una línea en blanco. Escribe `salir` para cerrar.

Solo el motor, sin gastar tokens y sin clave:

```bash
python -m agente resolver ejemplos/video.json
python -m agente resolver ejemplos/e1.json
python -m agente resolver ejemplos/e2.json
python -m agente resolver ejemplos/e3.json
```

Esos cuatro archivos son los ejercicios de la rúbrica. Se pueden editar los coeficientes.

## Pruebas

No usan la red ni la clave:

```bash
pytest
```

Cubren el video, E1, E2, E3, un problema infactible, uno no acotado, empates de entrada y de salida, y fracciones exactas.
