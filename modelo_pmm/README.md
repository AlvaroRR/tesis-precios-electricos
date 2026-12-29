# modelo_pmm: pronóstico del precio de contrato de clientes libres

Pronostica el **PMM VL** (Precio Medio de Mercado de clientes libres, CNE) a 1-27 meses con los
mismos modelos y métricas que `modelo_cmg`: persistencia, Ridge, MLP, LSTM, GRU y CNN 1D;
MAE, RMSE, sMAPE, R² y U de Theil frente a persistencia.

## Datos
- `..\simulador\datos\pmm_cne_historico.csv`: PMM SEN, PMM VL y PMM LP desde 2017 (CNE, "Precio Medio
  de Mercado", publicación 07-12-2026). Cada valor es el promedio de una ventana de 4 meses de
  facturación de contratos informada por las generadoras, en $/kWh reales a la fecha de publicación.
- `..\modelo_indices\datos\series_mensuales.csv`: dólar, IPC, CPI, Brent, carbón, Henry Hub (anexos ITP CNE).

## Correr (PowerShell, desde TESIS\modelo_pmm)
```
py -m pip install -r requirements.txt
py src\entrenar_pmm.py --con-redes
```
Sin `--con-redes` corre solo persistencia, Ridge y MLP (no necesita torch).

## Salidas (resultados\)
- `metricas_pmm.csv`: métricas por modelo y horizonte (1, 3, 6, 12, 24 meses), prueba = objetivos desde jul-2024.
- `predicciones_prueba.csv`: real vs pronóstico en la prueba.
- `pronostico_pmm.csv`: pronóstico oct-2026 → dic-2028 de cada modelo (lo usa `simulador\src\precio_libre.py --modelo-pmm`).
- `pmm_pronostico.png`: historia + pronósticos y U de Theil por horizonte.

## Diseño
Estrategia directa (un modelo por horizonte). Entrada en t: últimos 12 valores del PMM VL relativos a y_t
y variación anual de cada índice (mes anterior). Objetivo: y_{t+h} − y_t. Con ~100 meses los modelos se
dejan chicos y regularizados; a 24 meses quedan pocos datos de entrenamiento y la evaluación es frágil.
