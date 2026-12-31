import json
import sqlite3
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
from threading import Barrier

from openpyxl import load_workbook

from bahia import abrir, registrar, reporte

ALTA = dict(tipo="alta", sku="A", nombre="=1+1", minimo=1)
ENTRA = dict(tipo="entrada", sku="A", cantidad=1)
SALE = dict(ENTRA, tipo="salida")


class TestBahia(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.ruta = Path(tmp.name) / "test.sqlite"
        self.db = abrir(self.ruta)
        self.addCleanup(self.db.close)
        registrar(self.db, [ALTA, ENTRA])

    def saldo(self):
        return self.db.execute("SELECT unidades FROM saldo WHERE sku='A'").fetchone()[0]

    def test_agotar(self):
        registrar(self.db, [SALE])
        self.assertEqual(self.saldo(), 0)

    def test_rechazo_atomico(self):
        with self.assertRaises(ValueError):
            registrar(self.db, [SALE, SALE])
        self.assertEqual(self.saldo(), 1)
        self.assertEqual(self.db.execute("SELECT count(*) FROM movimiento").fetchone()[0], 1)

    def test_tipo_y_limites(self):
        for n in (0, -1, 1.1, True, "2", None, 1000000):
            with self.subTest(n=n), self.assertRaises(ValueError):
                registrar(self.db, [dict(ENTRA, cantidad=n)])

    def test_desconocido(self):
        with self.assertRaises(ValueError):
            registrar(self.db, [dict(SALE, sku="B")])

    def test_doble_alta(self):
        with self.assertRaises(sqlite3.IntegrityError):
            registrar(self.db, [ALTA])

    def test_dos_cajas(self):
        self.comprobar_ventas(cajas=2, unidades=1)

    def test_tres_cajas_dos_unidades(self):
        registrar(self.db, [ENTRA])
        self.comprobar_ventas(cajas=3, unidades=2)

    def comprobar_ventas(self, cajas, unidades):
        inicio = Barrier(cajas, timeout=10)

        def vender(_):
            with closing(abrir(self.ruta)) as otra:
                # Esperar con todas las conexiones abiertas y antes de bloquear la escritura.
                inicio.wait()
                try:
                    registrar(otra, [SALE])
                    return True
                except ValueError as error:
                    self.assertIn("insuficiente", str(error))
                    return False

        with ThreadPoolExecutor(cajas) as pool:
            ventas = list(pool.map(vender, range(cajas)))
        self.assertEqual(ventas.count(True), unidades)
        self.assertEqual(ventas.count(False), cajas - unidades)
        self.assertEqual(self.saldo(), 0)
        salidas = self.db.execute(
            "SELECT cantidad FROM movimiento WHERE sku = ? AND cantidad < 0", ("A",)
        ).fetchall()
        self.assertEqual(salidas, [(-1,)] * unidades)

    def test_movimiento_sin_producto(self):
        with self.assertRaises(sqlite3.IntegrityError), self.db:
            self.db.execute("INSERT INTO movimiento(sku, cantidad) VALUES (?, ?)", ("B", 1))
        self.assertEqual(self.db.execute("SELECT count(*) FROM movimiento").fetchone(), (1,))

    def test_reporte(self):
        path = self.ruta.with_suffix(".xlsx")
        reporte(self.db, path)
        libro = load_workbook(path)
        self.assertEqual(libro["Reposición"]["E2"].value, 1)
        self.assertEqual(libro["Inventario"]["B2"].data_type, "s")
        self.assertEqual(libro["Movimientos"]["C2"].value, 1)
        libro.close()
        with self.assertRaises(FileExistsError):
            reporte(self.db, path)

    def test_corte(self):
        ejemplo = Path(__file__).resolve().parent / "web" / "ejemplo.json"
        registrar(self.db, json.loads(ejemplo.read_text(encoding="utf8")))
        self.assertEqual(self.db.execute("SELECT sum(unidades) FROM saldo WHERE sku!='A'").fetchone()[0], 46)
