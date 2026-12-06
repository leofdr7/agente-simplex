"""La interfaz local sirve la página y las tablas sin llamar a OpenAI."""

from __future__ import annotations

import json
import threading
from http.server import ThreadingHTTPServer
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from agente.web import Manejador, resolver_ejemplo


def _servidor() -> ThreadingHTTPServer:
    servidor = ThreadingHTTPServer(("127.0.0.1", 0), Manejador)
    hilo = threading.Thread(target=servidor.serve_forever, daemon=True)
    hilo.start()
    return servidor


def _post(base: str, ruta: str, carga: dict) -> dict:
    solicitud = Request(
        base + ruta,
        data=json.dumps(carga).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urlopen(solicitud) as respuesta:
        return json.load(respuesta)


def test_ejemplo_video():
    assert "Z = 2600" in resolver_ejemplo("video")


def test_pagina_tablas_y_clave(monkeypatch):
    monkeypatch.delenv("CLAVE_ACCESO", raising=False)
    monkeypatch.setenv("OPENAI_API_KEY", "")
    servidor = _servidor()
    base = f"http://127.0.0.1:{servidor.server_address[1]}"
    try:
        with urlopen(base + "/") as respuesta:
            html = respuesta.read().decode()
        assert "Agente Simplex" in html
        assert 'id="entrada"' in html
        assert 'id="enviar"' in html
        assert 'id="acceso"' in html

        with urlopen(base + "/api/ejemplos") as respuesta:
            identificadores = {item["id"] for item in json.load(respuesta)["ejemplos"]}
        assert identificadores == {"video", "e1", "e2", "e3"}

        with urlopen(base + "/api/salud") as respuesta:
            assert json.load(respuesta)["clave"] is False

        cuerpo = _post(base, "/api/resolver", {"ejemplo": "e1"})
        assert "Z = 13" in cuerpo["markdown"]
        assert "X1 = 2" in cuerpo["markdown"]

        try:
            _post(base, "/api/chat", {"mensaje": "Maximiza X1"})
        except HTTPError as exc:
            assert exc.code == 503
            detalle = json.load(exc)
            assert "OPENAI_API_KEY" in detalle["error"]
        else:
            raise AssertionError("el chat debía pedir la clave")
    finally:
        servidor.shutdown()
        servidor.server_close()


def test_clave_de_acceso(monkeypatch):
    monkeypatch.setenv("CLAVE_ACCESO", "secreta")
    servidor = _servidor()
    base = f"http://127.0.0.1:{servidor.server_address[1]}"
    try:
        try:
            _post(base, "/api/resolver", {"ejemplo": "e1"})
        except HTTPError as exc:
            assert exc.code == 401
        else:
            raise AssertionError("debía exigir la clave")
        solicitud = Request(
            base + "/api/resolver",
            data=json.dumps({"ejemplo": "e1"}).encode(),
            headers={"Content-Type": "application/json", "X-Clave-Acceso": "secreta"},
        )
        with urlopen(solicitud) as respuesta:
            assert "Z = 13" in json.load(respuesta)["markdown"]
    finally:
        servidor.shutdown()
        servidor.server_close()
