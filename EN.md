# Bahía Inventory

[Browser demo](https://caillou77.github.io/CAILLOU77/bahia/) · [Sample workbook](corte.xlsx) · [Español](README.md)

This fictional coffee shop starts with 46 units across six products. Click **Registrar** once. Three bags leave the store and the first product reaches its reorder threshold of five. Attempt a second withdrawal of six. The balance should stay at five.

The static demo keeps changes in memory. Export its JSON before refreshing. The local Python tool reads the full file into a single SQLite transaction and produces an Excel workbook with stock levels, reorder quantities and a movement log.

With Python 3.12 in a virtual environment, run

```sh
pip install -r requirements.txt
python bahia.py importar web/ejemplo.json
python bahia.py salida CAF-01 3
python bahia.py excel stock.xlsx
python -m unittest -v
```

A write reservation precedes the balance check. Two connections attempting to sell the last unit cannot both succeed. A failing batch rolls back in full. The balance comes from signed movement totals, so a second editable stock field cannot drift out of sync.

Use a fresh database for a complete browser export. Movement-only imports are not idempotent. The system is a local prototype without shared accounts or real customer records.
