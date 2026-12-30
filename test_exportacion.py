"""El corte conserva orden, celdas de texto y cantidades con signo."""
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from openpyxl import load_workbook

from bahia import abrir, registrar, reporte


class Exportacion(unittest.TestCase):
    def test_historial_largo_y_nombres_literales(self):
        db = abrir(':memory:')
        self.addCleanup(db.close)
        alta = dict(tipo='alta', sku='001', nombre='=1+1', minimo=0)
        entrada = dict(tipo='entrada', sku='001', cantidad=2)
        salida = dict(entrada, tipo='salida')
        registrar(db, [alta] + [entrada, salida] * 250)
        with TemporaryDirectory() as temp:
            archivo = Path(temp) / 'turno.xlsx'
            reporte(db, archivo)
            libro = load_workbook(archivo)
            try:
                for nombre in ('Inventario', 'Reposición'):
                    hoja = libro[nombre]
                    self.assertEqual(hoja['A2'].value, '001')
                    self.assertEqual(hoja['B2'].value, '=1+1')
                    self.assertEqual(hoja['B2'].data_type, 's')
                    self.assertEqual(hoja['C2'].value, 0)
                log = libro['Movimientos']
                self.assertEqual(log.auto_filter.ref, 'A1:D501')
                self.assertEqual(log.freeze_panes, 'A2')
                esperado = db.execute('SELECT folio,sku,cantidad,fecha FROM movimiento ORDER BY folio')
                self.assertEqual(list(log.values)[1:], esperado.fetchall())
            finally:
                libro.close()
