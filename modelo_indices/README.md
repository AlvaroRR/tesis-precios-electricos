# modelo_indices: primer entrenamiento de modelos de pronóstico

Pronostica, 1 y 6 meses adelante, las series que indexan los contratos de
suministro regulado (diésel, fuel oil N°6, carbón, Henry Hub, Brent, CPI, IPC y
dólar) y compara tres modelos: **persistencia** (línea base), **Ridge** y una
**red neuronal MLP**. Es el primer paso hacia las LSTM/GRU del alcance de la memoria:
con estos pronósticos y `precios_pnp/src/indexacion.py` se puede proyectar el precio
de los contratos.

## Fuente de los datos

Anexos del Informe Técnico Preliminar del Precio de Nudo Promedio enero 2027,
Comisión Nacional de Energía (Res. Exenta CNE N° 571, 13-10-2026), carpeta
`01 Referencias`:

| Serie | Archivo | Origen primario |
|---|---|---|
| Diésel, fuel oil N°6, carbón, Henry Hub, Brent (2005-01 a 2026-08) | `05 Combustibles/01 SEN/2026_08-indices_web_cne.xlsx` | CNE, índices de precios de combustibles |
| CPI EE.UU. (2010-01 a 2026-08) | `06 Indices económicos/cpi.xlsx` | U.S. Bureau of Labor Statistics |
| IPC Chile empalmado (2018-01 a 2026-09) | `06 Indices económicos/ipc.xlsx` | INE |
| Dólar observado mensual (2007-01 a 2026-09) | `06 Indices económicos/dolar mensual.xlsx` | Banco Central de Chile |

## Cómo correrlo (PowerShell, desde `TESIS\modelo_indices`)

```powershell
py -m pip install -r requirements.txt
py src/preparar_series.py --carpeta "..\precios_pnp\excel_cne\01.ITP\01.ITP\01 Referencias"
py src/entrenar.py                 # horizonte 1 mes
py src/entrenar.py --horizonte 6   # horizonte 6 meses
```

Si `pip` no encuentra scikit-learn para tu versión de Python (3.15 es muy nueva),
instala Python 3.13 y usa `py -3.13` en vez de `py`.

## Qué genera

- `datos/series_mensuales.csv`: tabla mensual unificada.
- `resultados/metricas_h{1,6}.csv`: MAE, RMSE, MAPE, R² y U de Theil por serie y modelo.
- `resultados/tabla_{MAPE,R2,U_Theil}_h{1,6}.csv`: tablas serie × modelo para el informe.
- `resultados/predicciones_h{1,6}.csv`: real vs. pronóstico de cada modelo.
- `resultados/graficos_h{1,6}/<serie>.png`: un panel por modelo; `resultados/mapa_theil_h{1,6}.png`.

v1 (dic-2026): se agregaron LSTM y GRU (PyTorch) y las métricas R² y U de Theil.
La v0 queda en `src/entrenar_v0.py`. Sin PyTorch: `py src/entrenar.py --sin-recurrentes`.

## Diseño del experimento

- Variable objetivo: $r_{t,h} = \ln(y_{t+h}/y_t)$; entradas: 12 rezagos de $\ln(y_t/y_{t-1})$.
- Pronóstico: $\hat y_{t+h} = y_t \, e^{\hat r_{t,h}}$.
- Entrenamiento: pronósticos con fecha objetivo antes de 01-2023; prueba: 01-2023 en adelante.
- Métricas: $\mathrm{MAPE} = \frac{100}{n}\sum |y-\hat y|/y$, $\mathrm{RMSE}=\sqrt{\frac1n\sum (y-\hat y)^2}$.

## Limitaciones conocidas (para la siguiente versión)

1. Los hiperparámetros de la MLP se eligieron probando 3 configuraciones contra el
   período de prueba: hay que pasar a validación cruzada temporal dentro del entrenamiento.
2. Cada serie usa solo su propia historia; falta probar variables exógenas (p. ej. Brent → diésel).
3. LSTM/GRU agregadas en la v1 (falta CNN 1D en esta parte).
