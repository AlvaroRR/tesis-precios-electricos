# modelo_cmg: costo marginal (CMg) del CEN para entrenar modelos

Paso 1: `src/convertir_cmg.py` convierte los CMg reales del Coordinador Eléctrico
Nacional (zip con .xlsm hasta jun-2024, TSV de 15 min desde jul-2024) a parquet:
horario por barra (`datos/horario/AAAA_MM.parquet`) y promedio diario por barra
(`datos/cmg_diario.parquet`). Unidad: mills/kWh = US$/MWh. No modifica los originales.

Fuente: Coordinador Eléctrico Nacional, Costos Marginales Reales (coordinador.cl).

```powershell
py -m pip install -r requirements.txt
py src/extraer_cmg.py --origen "F:\Descargas\Cmg Chile" --destino "F:\Descargas\Cmg extraido v2"   # 1 vez: saca el CMg de cada zip
py src/convertir_cmg.py --origen "F:\Descargas\Cmg extraido v2" --solo cmg_2022-05-01_2022-05-31.xlsm   # prueba
py src/convertir_cmg.py --origen "F:\Descargas\Cmg extraido v2" "F:\Descargas\Cmg Chile"              # todo (reanudable)
```

Paso 2 (pendiente): entrenar con 3 años y validar con 3 años.

## Paso 2, versión 2 (dic-2026, pedido del profesor guía)

- `src/entrenar_cmg.py` (v2): persistencia, estacional, Ridge, MLP de 2 capas, **LSTM, GRU y CNN 1D**
  (`src/redes.py`, PyTorch). Entrena **2023-2024** (después del cambio de régimen por la entrada
  de solar) y valida desde **2025**. Métricas: MAE, RMSE, sMAPE, R² y U de Theil
  (RMSE del modelo / RMSE de la persistencia; < 1 le gana). La v1 queda en `src/entrenar_cmg_v1.py`.
- `src/matriz_correlacion.py`: matriz de correlación (Pearson y Spearman) entre CMg, demanda
  regulada y combustibles, y autocorrelación del CMg (muestra que los datos no son IID).

```powershell
py -m pip install -r requirements.txt          # ahora incluye torch (CPU)
py src/entrenar_cmg.py                          # h = 1 día  -> resultados/cmg_h1/
py src/entrenar_cmg.py --horizonte 7            # h = 7 días -> resultados/cmg_h7/
py src/matriz_correlacion.py --demanda "F:\Descargas\Demanda Chile"   # -> resultados/correlacion/
```

Salidas en `resultados/cmg_h{h}/`: `matriz_modelos_metricas.csv`, `tabla_R2.csv`, `metricas.csv`,
`predicciones.csv`, `mapa_U_Theil.png` y un `pronostico_<barra>.png` por barra (un panel por modelo).
