"""Chat local y resolución directa, sin despliegue."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

from dotenv import load_dotenv

from agente.llm import MODELO_PREDETERMINADO, RAIZ, cargar_instrucciones, responder
from agente.simplex import ProblemaInvalido, resolver
from agente.web import PUERTO, servir

AYUDA = """Uso:
  python -m agente
      Abre la interfaz en el navegador, en http://127.0.0.1:8765.
  python -m agente chat
      Chat en la terminal. Hace falta OPENAI_API_KEY.
  python -m agente resolver ejemplos/video.json
      Imprime solo las tablas del motor, sin llamar a OpenAI.
  python -m agente ayuda
      Muestra esta ayuda.
"""


def _puerto(argv: list[str]) -> int:
    if len(argv) == 1 or argv[1:] == ["web"]:
        return PUERTO
    if len(argv) == 4 and argv[1] == "web" and argv[2] == "--puerto":
        try:
            return int(argv[3])
        except ValueError:
            print("El puerto tiene que ser un número.", file=sys.stderr)
            return -1
    print("Uso: python -m agente web --puerto 8765", file=sys.stderr)
    return -1


def main(argv: list[str]) -> int:
    if len(argv) == 1 or argv[1] == "web":
        puerto = _puerto(argv)
        if puerto < 0:
            return 1
        return servir(puerto)
    if argv[1] in {"ayuda", "-h", "--help"}:
        print(AYUDA, end="")
        return 0
    if argv[1] == "chat":
        return chat()
    if argv[1] == "resolver":
        if len(argv) != 3:
            print("Uso: python -m agente resolver ejemplos/video.json", file=sys.stderr)
            return 1
        return resolver_archivo(Path(argv[2]))
    print(AYUDA, end="", file=sys.stderr)
    return 1


def resolver_archivo(ruta: Path) -> int:
    if not ruta.is_file():
        print(f"No existe el archivo {ruta}", file=sys.stderr)
        return 1
    try:
        datos = json.loads(ruta.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        print(f"El archivo no es JSON válido: {exc}", file=sys.stderr)
        return 1
    try:
        print(resolver(datos).markdown, end="")
    except ProblemaInvalido as exc:
        print(exc, file=sys.stderr)
        return 1
    return 0


def chat() -> int:
    load_dotenv(RAIZ / ".env")
    clave = os.environ.get("OPENAI_API_KEY", "").strip()
    if not clave:
        print("Falta OPENAI_API_KEY. Cópiala en .env a partir de .env.example.", file=sys.stderr)
        return 1

    from openai import OpenAI

    modelo = os.environ.get("OPENAI_MODEL", "").strip() or MODELO_PREDETERMINADO
    cliente = OpenAI(api_key=clave)
    mensajes: list[dict] = [{"role": "system", "content": cargar_instrucciones()}]
    print("Agente Simplex. El motor calcula las tablas y el modelo las explica.")
    print(f"Modelo: {modelo}. Escribe 'salir' para terminar.")
    print("Pega el problema y cierra con una línea en blanco.\n")

    while True:
        texto = _leer_bloque()
        if texto is None:
            print()
            return 0
        mensajes.append({"role": "user", "content": texto})
        try:
            respuesta = responder(cliente, modelo, mensajes)
        except Exception as exc:
            mensajes.pop()
            print(f"\nNo se pudo consultar OpenAI: {exc}\n")
            continue
        print(f"Agente:\n{respuesta}\n")


def _leer_bloque() -> str | None:
    print("Tú:", flush=True)
    lineas: list[str] = []
    while True:
        try:
            linea = input()
        except (EOFError, KeyboardInterrupt):
            return None
        if not lineas and linea.strip().lower() in {"salir", "exit", "quit"}:
            return None
        if linea.strip() == "":
            if lineas:
                return "\n".join(lineas)
            continue
        lineas.append(linea)
