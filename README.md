[![Inventario Bahía · Bolsas de café · mínimo 5](portada.svg)](https://caillou77.github.io/CAILLOU77/bahia/)

# Inventario Bahía

[![Pruebas de inventario](https://github.com/CAILLOU77/inventario-bahia/actions/workflows/pruebas.yml/badge.svg)](https://github.com/CAILLOU77/inventario-bahia/actions/workflows/pruebas.yml)
[Demo en el navegador](https://caillou77.github.io/CAILLOU77/bahia/) · [Excel de ejemplo](https://github.com/CAILLOU77/inventario-bahia/raw/refs/heads/main/corte.xlsx) · [English](EN.md)

Queda una bolsa de café y dos personas intentan venderla. Si ambas leen el saldo antes de registrar la venta, las dos podrían creer que hay mercancía. Este proyecto reproduce el problema con dos conexiones SQLite y comprueba que solo una consiga retirar la bolsa.

![Captura de la tienda de café con 46 unidades y dos productos por reponer](vista.jpg)

## Qué pasa si se intenta retirar 1.5 bolsas

Recorre el caso de entrada inválida en [prueba_web.py](prueba_web.py): `python prueba_web.py`. El formulario desactiva **Registrar** para cantidades decimales o no positivas y `bahia.js` vuelve a validar el entero antes de guardar; así un clic no puede convertir el saldo en `NaN`.

## Pruébalo en un minuto

1. En la demo, pulsa **Registrar**. El café de olla pasa de ocho a cinco bolsas. Es justo el mínimo y aparece la alerta.
2. Intenta retirar seis. Deben quedar cinco, sin una salida adicional en el historial.
3. Filtra por **Por reponer**. El café, los filtros y las tazas necesitan reposición.
4. Descarga el JSON. Lleva el registro completo, incluso si dejaste un filtro activo.

La tienda es ficticia. La demo funciona en memoria y se reinicia al recargar. El programa local conserva el historial en SQLite. Cada alta empieza en cero y la primera entrega se registra como entrada.

## Excel

Para reproducir el entorno de GitHub Actions usa Python 3.12. En macOS o Linux, desde el repositorio, ejecuta

```sh
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python bahia.py importar web/ejemplo.json
python bahia.py salida CAF-01 3
python bahia.py listar
python bahia.py excel cierre.xlsx
```

El ejemplo parte de 84 entradas y 38 salidas. Después de retirar tres bolsas quedan 43 unidades. El [corte de muestra](corte.xlsx) corresponde al estado inicial de 46 unidades.

Para convertir tu descarga de la demo, usa una base nueva. El JSON ya incluye las altas y los movimientos iniciales.

```sh
python bahia.py --db turno.sqlite importar ~/Downloads/movimientos.json
python bahia.py --db turno.sqlite excel turno.xlsx
```

El libro separa inventario, reposición e historial. La cantidad sugerida es la necesaria para superar el mínimo por una unidad. La fecha UTC corresponde al registro en SQLite. Un archivo de Excel existente queda protegido contra sobrescritura.

## Cómo se mantiene el saldo

```mermaid
flowchart LR
    A[JSON o terminal] --> B[Validar lote]
    B --> C{Saldo suficiente}
    C -->|Sí| D[Registrar movimientos]
    C -->|No| E[Revertir lote]
    D --> F[Vista SQL de saldos]
    F --> G[Excel]
```

En [registrar](bahia.py) la transacción comienza con `BEGIN IMMEDIATE` antes de consultar las unidades. La siguiente escritura espera su turno. Si ocurre un error, SQLite revierte todo el lote. La vista agrega movimientos con signo e incluye los productos sin entradas mediante un enlace externo izquierdo.

## Qué comprueban las pruebas

| Riesgo | Verificación |
| --- | --- |
| Dos ventas de la última unidad | Las dos cajas esperan a tener conexión. Una vende, la otra recibe un rechazo y queda una sola salida en el historial. |
| Tres cajas y dos unidades | Se guardan dos salidas, la tercera venta se rechaza y quedan cero unidades. |
| Movimiento sin producto | SQLite rechaza una inserción directa con un código inexistente. |
| Error al final de un lote | Ni la primera salida ni la segunda quedan guardadas |
| Excel interpreta un nombre como fórmula | Se vuelve a abrir el libro y se comprueba el tipo texto |
| La descarga difiere de la pantalla | Chromium descarga el JSON, Python lo importa y comprueba las tres hojas |

```sh
# Solo las pruebas de concurrencia
python -m unittest -v test_bahia.TestBahia.test_dos_cajas test_bahia.TestBahia.test_tres_cajas_dos_unidades

# Todas las pruebas de Python y el recorrido web
python -m unittest -v
pip install playwright
playwright install chromium
python prueba_web.py
```

**Alcance.** Diseñado para uso local. No incluye usuarios, sincronización entre tiendas ni integración con una caja física. Una importación de lote con códigos repetidos falla. Un lote compuesto solo por movimientos requiere cuidado porque repetirlo vuelve a aplicarlos.

[Historial de cambios](CAMBIOS.md) · [Pruebas de negocio](test_bahia.py) · [Prueba de navegador](prueba_web.py)
