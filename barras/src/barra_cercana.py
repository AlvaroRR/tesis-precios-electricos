"""
Encuentra la barra (subestación) del SEN más cercana a la ubicación de un cliente.

Flujo:
  1. Lee las barras con sus coordenadas desde un KMZ/KML (p. ej. el "KMZ SEN" del
     Coordinador Eléctrico Nacional) o desde un CSV con columnas nombre, lat, lon.
  2. Geocodifica la ciudad/comuna del cliente con Nominatim (OpenStreetMap, gratuito).
  3. Calcula la distancia de gran círculo (haversine) a todas las barras y devuelve las k
     más cercanas.

Uso (PowerShell, desde la carpeta barras):
  python src/barra_cercana.py --barras datos/SEN.kmz --lugar "Rancagua, Chile"
  python src/barra_cercana.py --barras datos/barras.csv --lat -34.17 --lon -70.74 --k 5

Fuentes:
  - Coordenadas de barras: Coordinador Eléctrico Nacional (KMZ del SEN) o CNE, Energía Maps
    (https://energiamaps.cne.cl/). Citar en el informe el archivo y la fecha de descarga.
  - Geocodificación: Nominatim / OpenStreetMap (https://nominatim.org/), datos © colaboradores
    de OpenStreetMap, licencia ODbL. Política de uso: máximo 1 consulta por segundo.
"""

import argparse
import re
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

RADIO_TIERRA_KM = 6371.0  # radio medio de la Tierra [km]


# ---------------------------------------------------------------------------
# 1. Lectura de barras
# ---------------------------------------------------------------------------
def leer_kml_texto(ruta: Path) -> bytes:
    """Devuelve el contenido KML; si es KMZ (un zip), extrae el primer .kml de adentro."""
    if ruta.suffix.lower() == ".kmz":
        with zipfile.ZipFile(ruta) as z:
            nombre_kml = next(n for n in z.namelist() if n.lower().endswith(".kml"))
            return z.read(nombre_kml)
    return ruta.read_bytes()


def leer_barras_kml(ruta: Path) -> pd.DataFrame:
    """Extrae cada Placemark con geometría de punto: nombre, carpeta, lat, lon.

    Las líneas de transmisión (LineString) se ignoran: solo interesan los puntos.
    """
    raiz = ET.fromstring(leer_kml_texto(ruta))
    # Quitar el espacio de nombres ({http://www.opengis.net/kml/2.2}) para buscar más simple
    for elem in raiz.iter():
        elem.tag = re.sub(r"^\{.*\}", "", elem.tag)

    filas = []

    def recorrer(nodo, carpeta=""):
        for hijo in nodo:
            if hijo.tag in ("Folder", "Document"):
                nombre_carpeta = hijo.findtext("name", default=carpeta)
                recorrer(hijo, nombre_carpeta)
            elif hijo.tag == "Placemark":
                coords = hijo.findtext(".//Point/coordinates")
                if not coords:
                    continue  # no es un punto (p. ej. una línea)
                lon, lat = map(float, coords.strip().split(",")[:2])  # KML usa lon,lat[,alt]
                # Datos extra del KMZ del CEN: ID = id de la instalación en Infotécnica (ID BDIT)
                extra = {sd.get("name"): (sd.text or "").strip() for sd in hijo.iter("SimpleData")}
                filas.append({
                    "id_infotecnica": extra.get("ID"),
                    "nombre": extra.get("NOMBRE") or (hijo.findtext("name") or "").strip(),
                    "carpeta": carpeta,
                    "lat": lat,
                    "lon": lon,
                })

    recorrer(raiz)
    return pd.DataFrame(filas)


def leer_barras(ruta: str) -> pd.DataFrame:
    """Lee barras desde KMZ/KML o CSV (columnas: nombre, lat, lon)."""
    ruta = Path(ruta)
    if ruta.suffix.lower() in (".kmz", ".kml"):
        return leer_barras_kml(ruta)
    return pd.read_csv(ruta)


# ---------------------------------------------------------------------------
# 2. Geocodificación
# ---------------------------------------------------------------------------
def geocodificar(lugar: str) -> tuple[float, float]:
    """Convierte 'Ciudad, Chile' en (lat, lon) usando Nominatim (OpenStreetMap)."""
    from geopy.geocoders import Nominatim  # import aquí: solo se necesita si se usa --lugar

    geolocalizador = Nominatim(user_agent="titulacion-usach-barra-cercana")
    resultado = geolocalizador.geocode(lugar, country_codes="cl")
    if resultado is None:
        raise ValueError(f"Nominatim no encontró '{lugar}'. Prueba con 'Comuna, Región, Chile'.")
    print(f"Geocodificado: {resultado.address} -> ({resultado.latitude:.4f}, {resultado.longitude:.4f})")
    return resultado.latitude, resultado.longitude


# ---------------------------------------------------------------------------
# 3. Distancia haversine y barra más cercana
# ---------------------------------------------------------------------------
def haversine_km(lat1, lon1, lat2, lon2):
    """Distancia de gran círculo [km] entre (lat1, lon1) y arreglos (lat2, lon2), en grados."""
    lat1, lon1, lat2, lon2 = map(np.radians, (lat1, lon1, lat2, lon2))
    a = (np.sin((lat2 - lat1) / 2) ** 2
         + np.cos(lat1) * np.cos(lat2) * np.sin((lon2 - lon1) / 2) ** 2)
    return 2 * RADIO_TIERRA_KM * np.arcsin(np.sqrt(a))


def barras_mas_cercanas(barras: pd.DataFrame, lat: float, lon: float, k: int = 3) -> pd.DataFrame:
    """Devuelve las k barras más cercanas al punto (lat, lon), ordenadas por distancia."""
    resultado = barras.copy()
    resultado["distancia_km"] = haversine_km(lat, lon, resultado["lat"].values, resultado["lon"].values)
    return resultado.nsmallest(k, "distancia_km").reset_index(drop=True)


def main():
    parser = argparse.ArgumentParser(description="Barra del SEN más cercana a un cliente")
    parser.add_argument("--barras", required=True, help="KMZ/KML o CSV (nombre, lat, lon)")
    parser.add_argument("--lugar", help='Ciudad o comuna, p. ej. "Rancagua, Chile"')
    parser.add_argument("--lat", type=float, help="Latitud del cliente (si no se usa --lugar)")
    parser.add_argument("--lon", type=float, help="Longitud del cliente (si no se usa --lugar)")
    parser.add_argument("--k", type=int, default=3, help="Cuántas barras mostrar")
    parser.add_argument("--carpeta", default="Subestaciones",
                        help='Carpeta del KMZ a usar (por defecto "Subestaciones"; "" = todas)')
    parser.add_argument("--exportar", help="Guardar las barras leídas del KMZ como CSV")
    args = parser.parse_args()

    barras = leer_barras(args.barras)
    # El KMZ del CEN trae también centrales, almacenamiento, etc.: nos quedamos con subestaciones
    if args.carpeta and "carpeta" in barras.columns:
        barras = barras[barras["carpeta"] == args.carpeta]
    print(f"Puntos leídos: {len(barras)}")
    if args.exportar:
        barras.to_csv(args.exportar, index=False, encoding="utf-8-sig")
        print(f"Guardado: {args.exportar}")

    if args.lugar:
        lat, lon = geocodificar(args.lugar)
    elif args.lat is not None and args.lon is not None:
        lat, lon = args.lat, args.lon
    else:
        return  # solo se pidió leer/exportar

    print(barras_mas_cercanas(barras, lat, lon, args.k).to_string(index=False))


if __name__ == "__main__":
    main()
