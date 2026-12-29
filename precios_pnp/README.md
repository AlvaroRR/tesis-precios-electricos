# precios_pnp

Traspaso a Python del cálculo del **Precio de Nudo Promedio (PNP)** de la Comisión Nacional de Energía (CNE).
La explicación del cálculo y la propuesta completa están en [PNP_como_funciona.md](PNP_como_funciona.md).

## Fuente de los datos

Anexos del *Informe Técnico Preliminar PNP enero 2027* (Res. Exenta CNE N° 571, 13-10-2026),
publicados en <https://www.cne.cl/tarificacion/electrica/precio-nudo-promedio/fijaciones-2027/>
(sección "Anexos", carpeta SharePoint de la CNE).

## Estructura

```
precios_pnp/
├── PNP_como_funciona.md     # explicación del cálculo y plan de traspaso
├── requirements.txt
├── excel_cne/               # aquí van los Excel descargados de la CNE (sin modificar)
├── resultados/              # salidas de los scripts (CSV)
└── src/
    ├── inspeccionar_excel.py   # paso 0: inventario de hojas, fórmulas y macros
    └── indexacion.py           # paso 1: indexación de contratos (validada contra el Excel)
```

## Cómo correrlo (Windows, PowerShell)

```powershell
cd precios_pnp
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python src\inspeccionar_excel.py excel_cne\NOMBRE_DEL_ARCHIVO.xlsx
```

Genera `inventario_excel.md` con las hojas, fórmulas agrupadas, dependencias entre hojas y el código VBA si lo hay.

Paso 1, indexación de contratos (lee el Excel light de la CNE y compara contra sus resultados):

```powershell
python src\indexacion.py "excel_cne\cne_pnp\01 PNP\03 Excel nuevo\Modelo PNP light 2027-01.xlsx"
```

Resultado esperado: `Contratos que coinciden con el Excel de la CNE: 88 de 88`, y el detalle en `resultados\indexacion.csv`.
