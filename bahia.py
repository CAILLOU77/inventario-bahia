"""Inventario local de una tienda. Cada variación se guarda una sola vez."""
import argparse
import json
import re
import sqlite3
from contextlib import closing
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.chart import BarChart, Reference

SCHEMA = """
CREATE TABLE IF NOT EXISTS producto(
    sku TEXT PRIMARY KEY NOT NULL,
    nombre TEXT NOT NULL,
    minimo INTEGER NOT NULL CHECK(minimo >= 0)
);
CREATE TABLE IF NOT EXISTS movimiento(
    folio INTEGER PRIMARY KEY,
    sku TEXT NOT NULL REFERENCES producto(sku),
    cantidad INTEGER NOT NULL CHECK(cantidad <> 0),
    fecha TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS por_sku ON movimiento(sku);
CREATE VIEW IF NOT EXISTS saldo AS
    SELECT p.sku, p.nombre, p.minimo, COALESCE(SUM(m.cantidad),0) AS unidades
    FROM producto p LEFT JOIN movimiento m USING(sku)
    GROUP BY p.sku;
"""


def abrir(ruta):
    db = sqlite3.connect(ruta, timeout=5)
    db.execute("PRAGMA foreign_keys = ON")
    db.executescript(SCHEMA)
    return db


def entero(n, minimo):
    if type(n) is not int or not minimo <= n <= 999999:
        raise ValueError(f"Se requiere un entero entre {minimo} y 999999")
    return n


def aplicar(db, op):
    """Invocar dentro de una transacción de escritura ya iniciada."""
    if not isinstance(op, dict):
        raise ValueError("Operación inválida")
    sku = op.get("sku")
    if not isinstance(sku, str) or not re.fullmatch("[A-Z0-9][A-Z0-9-]{0,15}", sku):
        raise ValueError("Código inválido")
    tipo = op.get("tipo")
    if tipo == "alta":
        nombre = op.get("nombre")
        if not isinstance(nombre, str) or not 1 <= len(nombre.strip()) <= 60 or not nombre.isprintable():
            raise ValueError("Nombre inválido")
        db.execute("INSERT INTO producto VALUES(?,?,?)",
                   (sku, nombre.strip(), entero(op.get("minimo"), 0)))
        return
    if tipo not in ("entrada", "salida"):
        raise ValueError("Operación desconocida")
    n = entero(op.get("cantidad"), 1)
    fila = db.execute("SELECT unidades FROM saldo WHERE sku=?", (sku,)).fetchone()
    if fila is None:
        raise ValueError("Producto desconocido")
    if tipo == "salida" and n > fila[0]:
        raise ValueError(f"Stock insuficiente. Quedan {fila[0]} unidades de {sku}")
    db.execute("INSERT INTO movimiento(sku,cantidad) VALUES(?,?)",
               (sku, n if tipo == "entrada" else -n))


def registrar(db, operaciones):
    if not isinstance(operaciones, list) or not operaciones:
        raise ValueError("Se esperaba una lista de operaciones")
    with db:
        # Reservar la escritura antes de leer el saldo evita dos ventas del último artículo.
        db.execute("BEGIN IMMEDIATE")
        for op in operaciones:
            aplicar(db, op)


def reporte(db, archivo):
    libro = Workbook()
    libro.remove(libro.active)
    with db:
        db.execute("BEGIN")
        filas = db.execute("SELECT sku,nombre,unidades,minimo FROM saldo ORDER BY sku").fetchall()
        bitacora = db.execute("SELECT folio,sku,cantidad,fecha FROM movimiento ORDER BY folio").fetchall()

    def hoja(titulo, columnas, datos):
        ws = libro.create_sheet(titulo)
        ws.append(columnas)
        # Numerar desde la segunda fila evita recorrer el historial para calcular max_row.
        for i, fila in enumerate(datos, start=2):
            for j, valor in enumerate(fila, start=1):
                celda = ws.cell(row=i, column=j, value=valor)
                if isinstance(valor, str):
                    celda.data_type = "s"
        for celda in ws[1]:
            celda.font = Font(color="FFF4D8", bold=True)
            celda.fill = PatternFill("solid", fgColor="12364C")
            ws.column_dimensions[celda.column_letter].width = 33 if celda.column == 2 else 23
        ws.freeze_panes = "A2"
        ws.auto_filter.ref = ws.dimensions
        return ws

    resumen = hoja("Inventario", ["SKU", "Producto", "Unidades", "Mínimo"], filas)
    hoja("Reposición", ["SKU", "Producto", "Unidades", "Mínimo", "Para superar mínimo"],
         [(s, p, n, m, m + 1 - n) for s, p, n, m in filas if n <= m])
    hoja("Movimientos", ["Folio", "SKU", "Variación", "Registro UTC"], bitacora)
    if filas:
        grafica = BarChart()
        grafica.title = "Unidades disponibles frente al mínimo"
        grafica.add_data(Reference(resumen, min_row=1, min_col=3, max_col=4, max_row=len(filas)+1),
                         titles_from_data=True)
        grafica.set_categories(Reference(resumen, min_col=1, min_row=2, max_row=len(filas)+1))
        resumen.add_chart(grafica, "F2")
    with open(archivo, "xb") as destino:
        libro.save(destino)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--db", default="bahia.sqlite")
    sub = cli.add_subparsers(dest="accion", required=True)
    sub.add_parser("importar").add_argument("json", type=Path)
    sub.add_parser("excel").add_argument("archivo")
    alta = sub.add_parser("alta")
    alta.add_argument("sku")
    alta.add_argument("nombre")
    alta.add_argument("minimo", type=int)
    for nombre in ["entrada", "salida"]:
        mov = sub.add_parser(nombre)
        mov.add_argument("sku")
        mov.add_argument("cantidad", type=int)
    sub.add_parser("listar")
    args = cli.parse_args()
    try:
        with closing(abrir(args.db)) as db:
            if args.accion == "importar":
                registrar(db, json.loads(args.json.read_text(encoding="utf8")))
            elif args.accion == "excel":
                reporte(db, args.archivo)
            elif args.accion != "listar":
                registrar(db, [dict(vars(args), tipo=args.accion)])
            for sku, nombre, minimo, n in db.execute("SELECT * FROM saldo ORDER BY sku"):
                print(f"{sku:16} {nombre:24} {n:6}", "Reponer" if n <= minimo else "")
    except (OSError, ValueError, sqlite3.Error) as error:
        cli.error(str(error))


if __name__ == "__main__":
    main()
