"""Prueba el recorrido navegador → JSON → SQLite → Excel sin publicar datos."""
import json
import os
import tempfile
from contextlib import closing
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread

from playwright.sync_api import sync_playwright
from openpyxl import load_workbook

from bahia import abrir, registrar, reporte


def recorrido(pagina, url, ancho):
    pagina.set_viewport_size({"width": ancho, "height": 970})
    pagina.goto(url)
    pagina.wait_for_selector(".fila")
    assert pagina.evaluate("document.documentElement.scrollWidth <= innerWidth")
    assert pagina.locator("#totales b").all_text_contents() == ["6", "46", "2"]
    if ancho == 1200:
        pagina.screenshot(path="vista.jpg", quality=83)
    pagina.fill("#cantidad", "1.5")
    assert pagina.locator("#mov button").is_disabled()
    pagina.fill("#cantidad", "3")
    assert not pagina.locator("#mov button").is_disabled()
    pagina.click("#mov button")
    assert pagina.locator("#totales b").all_text_contents() == ["6", "43", "3"]
    pagina.fill("#cantidad", "6")
    pagina.click("#mov button")
    assert "insuficiente" in pagina.inner_text("#aviso")
    pagina.check("#bajo")
    pagina.fill("#buscar", "cafe")
    assert pagina.locator(".fila").count() == 1
    pagina.click("#nuevo")
    pagina.fill("#codigo", "caf-01")
    pagina.fill("#nombre", "Chocolate")
    pagina.click("#crear .accion")
    assert "en uso" in pagina.inner_text("#error")
    pagina.fill("#codigo", "ch-02")
    pagina.click("#crear .accion")
    pagina.fill("#cantidad", "2")
    pagina.click("#mov button")
    assert pagina.locator("#totales b").all_text_contents() == ["7", "45", "4"]
    with pagina.expect_download() as salida:
        pagina.click("#exportar")
    ops = json.loads(salida.value.path().read_text(encoding="utf8"))
    with closing(abrir(":memory:")) as db, tempfile.TemporaryDirectory() as tmp:
        registrar(db, ops)
        path = Path(tmp) / "corte.xlsx"
        reporte(db, path)
        libro = load_workbook(path)
        assert sum(c.value for c in libro["Inventario"]["C"][1:]) == 45
        assert libro["Reposición"].max_row == 5
        assert libro["Movimientos"].max_row == 15
        libro.close()


with ThreadingHTTPServer(("127.0.0.1", 0), partial(SimpleHTTPRequestHandler, directory="web")) as server:
    Thread(target=server.serve_forever, daemon=True).start()
    with sync_playwright() as pw:
        navegador = pw.chromium.launch(executable_path=os.getenv("CHROME"))
        for ancho in (320, 390, 768, 1200):
            pagina = navegador.new_page()
            pagina.set_default_timeout(4000)
            recorrido(pagina, f"http://127.0.0.1:{server.server_port}", ancho)
            pagina.close()
            print("OK", ancho)
        navegador.close()
    server.shutdown()
