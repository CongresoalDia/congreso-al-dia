"""Descarga con una ventana real de Edge, para fuentes que piden verificar que hay una persona.

senado.cl muestra la verificación de Cloudflare ("Just a moment..." con una casilla). Este módulo no la
resuelve ni la evita: abre Edge a la vista, espera a que una persona marque la casilla y después pide cada
dirección en esa misma ventana, con calma. El perfil queda en data/raw/navegador/, así que mientras
Cloudflare recuerde la verificación no hace falta marcarla de nuevo.
"""
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
PERFIL = RAIZ / "data" / "raw" / "navegador"
ESPERA_MAX = 30 * 60  # segundos que se espera a que alguien marque la casilla


class Navegador:
    def __init__(self):
        from playwright.sync_api import sync_playwright
        self._pw = sync_playwright().start()
        self._ctx = self._pw.chromium.launch_persistent_context(
            str(PERFIL), channel="msedge", headless=False, viewport={"width": 900, "height": 700})
        self._pagina = self._ctx.pages[0] if self._ctx.pages else self._ctx.new_page()

    def _verificacion(self, respuesta):
        if respuesta is None or respuesta.status not in (403, 503):
            return False
        try:
            return "just a moment" in self._pagina.title().lower() or "challenge" in self._pagina.content()[:5000]
        except Exception:
            return True

    def pedir(self, url):
        respuesta = self._pagina.goto(url, wait_until="load", timeout=120_000)
        if self._verificacion(respuesta):
            print("Esperando que alguien marque la casilla de verificación en la ventana de Edge...", flush=True)
            self._pagina.bring_to_front()
            limite = time.time() + ESPERA_MAX
            while "just a moment" in self._pagina.title().lower():
                if time.time() > limite:
                    raise TimeoutError("nadie marcó la verificación de senado.cl a tiempo")
                time.sleep(2)
            respuesta = self._pagina.goto(url, wait_until="load", timeout=120_000)
        if respuesta is None or not respuesta.ok:
            raise ConnectionError(f"{url} respondió {respuesta.status if respuesta else 'nada'}")
        cuerpo = respuesta.body()
        time.sleep(.5)
        return cuerpo

    def cerrar(self):
        self._ctx.close()
        self._pw.stop()
