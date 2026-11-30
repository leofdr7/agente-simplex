"""Bucle del agente: OpenAI explica y la herramienta `resolver` calcula."""

from __future__ import annotations

import json
from pathlib import Path

from agente.simplex import ProblemaInvalido, resolver

RAIZ = Path(__file__).resolve().parents[1]
INSTRUCCIONES = RAIZ / "instrucciones_sistema.md"
MODELO_PREDETERMINADO = "gpt-4.1"

HERRAMIENTA = {
    "type": "function",
    "function": {
        "name": "resolver",
        "description": (
            "Resuelve un programa lineal con Simplex o Gran M y devuelve las tablas "
            "exactas, la verificación y los precios sombra. Úsala cuando el modelo "
            "esté completo. No calcules las tablas por tu cuenta."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "sentido": {
                    "type": "string",
                    "enum": ["max", "min"],
                    "description": "max para maximizar, min para minimizar.",
                },
                "objetivo": {
                    "type": "array",
                    "items": {"anyOf": [{"type": "string"}, {"type": "number"}]},
                    "description": "Coeficientes de Z. Las fracciones van como texto, por ejemplo '5/2'.",
                },
                "nombres": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Nombres de las variables, en el mismo orden que el objetivo.",
                },
                "restricciones": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "coef": {
                                "type": "array",
                                "items": {"anyOf": [{"type": "string"}, {"type": "number"}]},
                            },
                            "relacion": {"type": "string", "enum": ["<=", ">=", "="]},
                            "rhs": {"anyOf": [{"type": "string"}, {"type": "number"}]},
                        },
                        "required": ["coef", "relacion", "rhs"],
                    },
                },
            },
            "required": ["sentido", "objetivo", "restricciones"],
        },
    },
}


def cargar_instrucciones() -> str:
    return INSTRUCCIONES.read_text(encoding="utf-8")


def ejecutar_resolver(argumentos: str) -> str:
    try:
        datos = json.loads(argumentos)
    except json.JSONDecodeError as exc:
        return json.dumps({"error": f"No pude leer los argumentos: {exc}"}, ensure_ascii=False)
    try:
        return resolver(datos).markdown
    except (ProblemaInvalido, ValueError, ZeroDivisionError) as exc:
        return json.dumps({"error": str(exc)}, ensure_ascii=False)


def _es_error(texto: str) -> bool:
    return texto.startswith("{")


def responder(client, modelo: str, mensajes: list[dict], tablas: list[str] | None = None) -> str:
    """Completa un turno. Sin `tablas`, las imprime. Con `tablas`, las acumula ahí."""
    for _ in range(4):
        completion = client.chat.completions.create(
            model=modelo,
            messages=mensajes,
            tools=[HERRAMIENTA],
            temperature=0,
        )
        mensaje = completion.choices[0].message
        if not mensaje.tool_calls:
            texto = mensaje.content or ""
            mensajes.append({"role": "assistant", "content": texto})
            return texto

        mensajes.append(
            {
                "role": "assistant",
                "content": mensaje.content,
                "tool_calls": [
                    {
                        "id": llamada.id,
                        "type": "function",
                        "function": {
                            "name": llamada.function.name,
                            "arguments": llamada.function.arguments,
                        },
                    }
                    for llamada in mensaje.tool_calls
                ],
            }
        )
        for llamada in mensaje.tool_calls:
            if llamada.function.name != "resolver":
                contenido = json.dumps(
                    {"error": f"No existe la herramienta {llamada.function.name}"},
                    ensure_ascii=False,
                )
            else:
                contenido = ejecutar_resolver(llamada.function.arguments)
                if not _es_error(contenido):
                    if tablas is None:
                        print("\n--- Tablas del motor ---\n", flush=True)
                        print(contenido, flush=True)
                        print("--- Fin de las tablas ---\n", flush=True)
                    else:
                        tablas.append(contenido)
            mensajes.append(
                {
                    "role": "tool",
                    "tool_call_id": llamada.id,
                    "content": contenido,
                }
            )
    return "El modelo pidió demasiadas herramientas y no cerró la explicación."
