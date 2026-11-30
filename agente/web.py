"""Interfaz local en el navegador. No se publica en la red."""

from __future__ import annotations

import errno
import json
import os
import threading
import uuid
import urllib.request
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

from dotenv import load_dotenv

from agente.llm import MODELO_PREDETERMINADO, RAIZ, cargar_instrucciones, responder
from agente.simplex import resolver

PAGINA = Path(__file__).resolve().parent / "estatico" / "index.html"
PUERTO = 8765
_LIMITE = 200_000
_sesiones: dict[str, list[dict]] = {}
_orden: list[str] = []
_candado = threading.Lock()

EJEMPLOS = (
    {
        "id": "video",
        "titulo": "Video · maximización",
        "enunciado": (
            "La planta fabrica preformas de 500 ml (X1) y de 1 L (X2), en millares por turno. "
            "La utilidad es USD 40 y USD 30 por millar. El inyector dispone de 100 h, el empaque "
            "de 80 h y el mercado absorbe como máximo 40 millares de 500 ml.\n\n"
            "Max Z = 40 X1 + 30 X2\n"
            "sujeto a\n"
            "2 X1 + X2 <= 100\n"
            "X1 + X2 <= 80\n"
            "X1 <= 40\n"
            "X1, X2 >= 0"
        ),
    },
    {
        "id": "e1",
        "titulo": "E1 · maximizar, todas ≤",
        "enunciado": (
            "Tres líneas de botellas (X1, X2, X3, en toneladas) dejan USD 5, 4 y 3 cientos "
            "por tonelada. Comparten resina, energía y horas de soplado.\n\n"
            "Max Z = 5 X1 + 4 X2 + 3 X3\n"
            "sujeto a\n"
            "2 X1 + 3 X2 + X3 <= 5\n"
            "4 X1 + X2 + 2 X3 <= 11\n"
            "3 X1 + 4 X2 + 2 X3 <= 8\n"
            "X1, X2, X3 >= 0"
        ),
    },
    {
        "id": "e2",
        "titulo": "E2 · minimizar, todas ≥",
        "enunciado": (
            "Se mezclan dos lotes de escama reciclada (X1, X2, en toneladas) que cuestan "
            "USD 4 y 3 cientos. La mezcla debe cubrir mínimos de viscosidad, transparencia y volumen.\n\n"
            "Min Z = 4 X1 + 3 X2\n"
            "sujeto a\n"
            "2 X1 + X2 >= 10\n"
            "X1 + 2 X2 >= 8\n"
            "X1 + X2 >= 7\n"
            "X1, X2 >= 0"
        ),
    },
    {
        "id": "e3",
        "titulo": "E3 · minimizar, mixtas",
        "enunciado": (
            "Se programan horas de dos turnos (X1, X2) que cuestan USD 3 y 5 cientos por hora. "
            "Hay que cubrir producción y calidad mínimas sin exceder la disponibilidad de cada turno.\n\n"
            "Min Z = 3 X1 + 5 X2\n"
            "sujeto a\n"
            "X1 + X2 >= 6\n"
            "X1 + 3 X2 >= 10\n"
            "X1 <= 5\n"
            "X2 <= 4\n"
            "X1, X2 >= 0"
        ),
    },
)


def resolver_ejemplo(nombre: str) -> str:
    if not any(ejemplo["id"] == nombre for ejemplo in EJEMPLOS):
        raise KeyError(nombre)
    ruta = RAIZ / "ejemplos" / f"{nombre}.json"
    datos = json.loads(ruta.read_text(encoding="utf-8"))
    return resolver(datos).markdown


def turno(sesion: str | None, mensaje: str) -> dict:
    cliente, modelo = _cliente()
    with _candado:
        if not sesion or sesion not in _sesiones:
            sesion = uuid.uuid4().hex
            _sesiones[sesion] = [{"role": "system", "content": cargar_instrucciones()}]
            _orden.append(sesion)
            while len(_orden) > 20:
                vieja = _orden.pop(0)
                _sesiones.pop(vieja, None)
        mensajes = _sesiones[sesion]
        mensajes.append({"role": "user", "content": mensaje})
    tablas: list[str] = []
    try:
        explicacion = responder(cliente, modelo, mensajes, tablas=tablas)
    except Exception:
        if mensajes and mensajes[-1].get("role") == "user" and mensajes[-1].get("content") == mensaje:
            mensajes.pop()
        raise
    return {"sesion": sesion, "modelo": modelo, "tablas": tablas, "explicacion": explicacion}


def clave_acceso() -> str:
    return os.environ.get("CLAVE_ACCESO", "").strip()


def estado() -> dict:
    load_dotenv(RAIZ / ".env")
    modelo = os.environ.get("OPENAI_MODEL", "").strip() or MODELO_PREDETERMINADO
    return {
        "ok": True,
        "modelo": modelo,
        "clave": bool(os.environ.get("OPENAI_API_KEY", "").strip()),
        "acceso": bool(clave_acceso()),
    }


def _cliente():
    load_dotenv(RAIZ / ".env")
    clave = os.environ.get("OPENAI_API_KEY", "").strip()
    if not clave:
        raise RuntimeError("Falta OPENAI_API_KEY. Cópiala en .env a partir de .env.example.")
    from openai import OpenAI

    modelo = os.environ.get("OPENAI_MODEL", "").strip() or MODELO_PREDETERMINADO
    return OpenAI(api_key=clave), modelo


class Manejador(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        ruta = urlparse(self.path).path
        if ruta in {"/", "/index.html"}:
            self._bytes(200, PAGINA.read_bytes(), "text/html; charset=utf-8")
            return
        if ruta == "/api/ejemplos":
            self._json(200, {"ejemplos": list(EJEMPLOS)})
            return
        if ruta == "/api/salud":
            self._json(200, estado())
            return
        self._json(404, {"error": "No existe esa ruta"})

    def do_POST(self) -> None:
        if not self._autorizado():
            self._json(401, {"error": "La clave de acceso no coincide."})
            return
        ruta = urlparse(self.path).path
        try:
            datos = self._leer()
        except (json.JSONDecodeError, ValueError) as exc:
            self._json(400, {"error": str(exc)})
            return
        try:
            if ruta == "/api/resolver":
                self._json(200, {"markdown": resolver_ejemplo(str(datos.get("ejemplo", "")))})
                return
            if ruta == "/api/chat":
                mensaje = str(datos.get("mensaje", "")).strip()
                if not mensaje:
                    self._json(400, {"error": "Escribe un problema antes de resolver."})
                    return
                sesion = datos.get("sesion")
                self._json(200, turno(sesion if isinstance(sesion, str) else None, mensaje))
                return
        except KeyError:
            self._json(404, {"error": "Ese ejemplo no está en la rúbrica."})
            return
        except RuntimeError as exc:
            self._json(503, {"error": str(exc)})
            return
        except Exception as exc:
            self._json(502, {"error": f"No se pudo consultar OpenAI: {exc}"})
            return
        self._json(404, {"error": "No existe esa ruta"})

    def log_message(self, formato: str, *args) -> None:
        print(f"[web] {self.address_string()} {formato % args}")

    def _autorizado(self) -> bool:
        esperada = clave_acceso()
        if not esperada:
            return True
        return self.headers.get("X-Clave-Acceso", "") == esperada

    def _leer(self) -> dict:
        longitud = int(self.headers.get("Content-Length", "0"))
        if longitud > _LIMITE:
            raise ValueError("El mensaje es demasiado largo.")
        bruto = self.rfile.read(longitud)
        datos = json.loads(bruto.decode("utf-8"))
        if not isinstance(datos, dict):
            raise ValueError("El cuerpo debe ser un objeto JSON.")
        return datos

    def _json(self, codigo: int, carga: dict) -> None:
        cuerpo = json.dumps(carga, ensure_ascii=False).encode("utf-8")
        self._bytes(codigo, cuerpo, "application/json; charset=utf-8")

    def _bytes(self, codigo: int, cuerpo: bytes, tipo: str) -> None:
        self.send_response(codigo)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(cuerpo)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(cuerpo)


def _agente_en_marcha(puerto: int) -> bool:
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{puerto}/api/salud", timeout=1) as respuesta:
            datos = json.loads(respuesta.read().decode())
    except (OSError, json.JSONDecodeError, ValueError):
        return False
    return isinstance(datos, dict) and datos.get("ok") is True


def servir(puerto: int = PUERTO, abrir: bool = True, host: str | None = None) -> int:
    if not PAGINA.is_file():
        print(f"No está la página {PAGINA}")
        return 1
    if os.environ.get("PORT"):
        puerto = int(os.environ["PORT"])
        host = host or "0.0.0.0"
        abrir = False
    host = host or "127.0.0.1"
    url = f"http://127.0.0.1:{puerto}/"
    try:
        servidor = ThreadingHTTPServer((host, puerto), Manejador)
    except OSError as exc:
        if exc.errno == errno.EADDRINUSE and _agente_en_marcha(puerto):
            print(f"El agente ya está abierto en {url}")
            if abrir:
                webbrowser.open(url)
            return 0
        print(f"No pude abrir el puerto {puerto}: {exc}")
        return 1
    print(f"Agente Simplex en {url}")
    print("Ctrl+C para detenerlo.")
    if abrir:
        webbrowser.open(url)
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        print()
    finally:
        servidor.server_close()
    return 0
