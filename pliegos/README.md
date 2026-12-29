# Pliegos tarifarios históricos (clientes regulados)

Objetivo: armar una serie mensual de cada línea del pliego BT1 por distribuidora,
para pronosticarla a 2 años igual que el CMg (persistencia, Ridge, MLP, LSTM, GRU, CNN).

## Paso 1: descargar los PDF a `datos/crudo/<distribuidora>/AAAA_MM.pdf`

| Distribuidora | Dónde están los PDF | Cómo |
|---|---|---|
| CGE | cge.cl/wp-content/uploads/... (nombre fijo por mes) | `py src\descargar_cge.py --desde 2023-01 --hasta 2026-12` |
| Enel Distribución | enel.cl > Personas > Información de utilidad > Tarifas y reglamentos > Tarifas > Tarifas históricas > Tarifas de suministros clientes regulados | manual, un PDF por mes |
| Chilquinta | chilquinta.cl > Tarifas (PDF "suministro_chilquinta_AAAAMM") | manual |
| SAESA / Frontel / Luz Osorno | gruposaesa.cl/<empresa>/tarifas-vigentes | manual |
| Meses antiguos de cualquiera | avisos legales en legales.elmostrador.cl y legales.cooperativa.cl | manual, solo si faltan |

Fuentes: sitios públicos de cada distribuidora (pliegos que exige publicar la normativa de la CNE).

## Paso 2 (pendiente): `src/leer_pliegos.py` convierte los PDF a `datos/pliegos.parquet`
(columnas: distribuidora, sector/comuna, tarifa, cargo, mes, valor, unidad).
