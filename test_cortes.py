"""Cortes de inventario y lotes de altas con SQLite en memoria."""
import sqlite3
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from openpyxl import load_workbook

from bahia import abrir, registrar, reporte


class Cortes(unittest.TestCase):
    def setUp(self):
        self.db = abrir(':memory:')
        self.addCleanup(self.db.close)
        self.alta = dict(tipo='alta', sku='CAF', nombre='Café', minimo=5)
        self.entrada = dict(tipo='entrada', sku='CAF', cantidad=8)

    def test_alta_repetida_revierte_todo_el_lote(self):
        with self.assertRaises(sqlite3.IntegrityError):
            registrar(self.db, [self.alta, self.entrada, self.alta])
        for tabla in ('producto', 'movimiento'):
            self.assertEqual(self.db.execute(f'SELECT COUNT(*) FROM {tabla}').fetchone(), (0,))
        registrar(self.db, [self.alta, self.entrada])
        self.assertEqual(self.db.execute('SELECT unidades FROM saldo').fetchone(), (8,))

    def test_reposicion_en_el_minimo_y_una_unidad_por_encima(self):
        registrar(self.db, [self.alta, self.entrada, dict(tipo='salida', sku='CAF', cantidad=3)])
        with TemporaryDirectory() as tmp:
            for saldo, esperado in [(5, [('CAF', 'Café', 5, 5, 1)]), (6, [])]:
                with self.subTest(saldo=saldo):
                    ruta = Path(tmp) / f'corte-{saldo}.xlsx'
                    reporte(self.db, ruta)
                    libro = load_workbook(ruta, read_only=True)
                    try:
                        self.assertEqual(libro['Inventario']['C2'].value, saldo)
                        self.assertEqual(list(libro['Reposición'].values)[1:], esperado)
                    finally:
                        libro.close()
                if saldo == 5:
                    registrar(self.db, [dict(self.entrada, cantidad=1)])
