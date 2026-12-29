# Barra del SEN más cercana a un cliente

Dada la ciudad o comuna de un cliente, entrega las barras (subestaciones) del Sistema Eléctrico
Nacional más cercanas, con su distancia en línea recta [km].

## 1. Preparar (una sola vez)
```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## 2. Conseguir las coordenadas de las barras
Se usa el **KMZ del SEN del Coordinador Eléctrico Nacional**, entregado por solicitud de
información el 09-11-2026: `SISTEMA ELÉCTRICO NACIONAL_V49_Febrero.kmz` (versión 49, febrero 2026),
dentro de `datos/Entrega Febrero 26 KMZ - Proyectos EO.zip`. Descomprime el zip en `datos/`.
Trae 1.170 subestaciones con coordenadas; su campo `ID` es el id de Infotécnica
(<https://api-infotecnica.coordinador.cl/v1/barras/> lo usa como `id_subestacion`).

## 3. Revisar qué trae el KMZ y pasarlo a CSV
```powershell
python src/barra_cercana.py --barras "datos/Entrega Febrero 26 KMZ - Proyectos EO/SISTEMA ELÉCTRICO NACIONAL_V49_Febrero.kmz" --exportar datos/subestaciones.csv
```
Abre `datos/subestaciones.csv` en Excel: revisa las columnas `nombre` y `carpeta` para ver cómo vienen
nombradas las subestaciones (eso es lo que después hay que cruzar con la columna `barra` de la API SIP).

## 4. Buscar la barra más cercana
```powershell
python src/barra_cercana.py --barras datos/subestaciones.csv --lugar "Rancagua, Chile" --k 3
python src/barra_cercana.py --barras datos/subestaciones.csv --lat -34.17 --lon -70.74
```

## Fuentes
- Coordenadas: Coordinador Eléctrico Nacional (KMZ del SEN) / CNE, Energía Maps.
- Geocodificación: Nominatim, © colaboradores de OpenStreetMap (ODbL). Máx. 1 consulta/segundo.
