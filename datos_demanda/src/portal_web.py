"""
Archivos publicados en el sitio web del CEN, a través de la API oficial "Programa Portal Web".
Es el camino autorizado para bajar en lote los archivos (CSV/Excel) que la web publica,
sin hacer scraping del sitio (prohibido por los términos de uso del CEN).

Fuente: Portal del Desarrollador CEN, Documentación, servicio "Programa Portal Web"
(servidor https://portalweb.api.coordinador.cl:443), consultado el 05-11-2026.
  GET /informacion-pweb/api/v1/categorias/      -> lista de categorías
  GET /programa/api/v1/archivosPresign          -> archivos con enlace de descarga (paginado)
Autenticación: Bearer (token en PORTALWEB_TOKEN dentro de .env).

OJO: el portal no muestra (en lo que tenemos) los nombres exactos de los parámetros ni de los
campos. El script imprime la respuesta cruda la primera vez para ajustarlos.

Usos:
  python src/portal_web.py categorias
  python src/portal_web.py archivos --categoria "<nombre o id>"            # solo lista
  python src/portal_web.py archivos --categoria "<nombre o id>" --descargar
"""
import argparse
import json
import os
import time
from pathlib import Path

import pandas as pd
import requests
from dotenv import load_dotenv

load_dotenv()
HOST = "https://portalweb.api.coordinador.cl"
RAIZ = Path(__file__).resolve().parent.parent / "datos" / "portal_web"


def sesion():
    token = os.getenv("PORTALWEB_TOKEN")
    if not token:
        raise SystemExit("Falta PORTALWEB_TOKEN en .env (token Bearer del plan 'Programa Portal Web').")
    s = requests.Session()
    s.headers["Authorization"] = f"Bearer {token}"
    return s


def lista_de(datos):
    """Saca la lista de elementos de la respuesta, sea cual sea la clave que use."""
    if isinstance(datos, list):
        return datos
    for clave in ("data", "content", "items", "results", "archivos", "categorias"):
        if isinstance(datos.get(clave), list):
            return datos[clave]
    return []


def primero(d, claves):
    """Devuelve el primer campo que exista entre varios nombres posibles."""
    return next((d[c] for c in claves if d.get(c)), None)


def get(s, ruta, params=None):
    r = s.get(f"{HOST}{ruta}", params=params, timeout=120)
    if r.status_code != 200:
        raise SystemExit(f"HTTP {r.status_code} en {ruta}\n{r.text[:500]}")
    return r.json()


def categorias(s):
    datos = get(s, "/informacion-pweb/api/v1/categorias/")
    print("Respuesta cruda:", json.dumps(datos, ensure_ascii=False)[:600])
    df = pd.DataFrame(lista_de(datos))
    RAIZ.mkdir(parents=True, exist_ok=True)
    df.to_csv(RAIZ / "categorias.csv", index=False, encoding="utf-8-sig")
    print(df.to_string())


def archivos(s, categoria, descargar):
    filas, pagina, anteriores = [], 0, None
    while True:
        datos = get(s, "/programa/api/v1/archivosPresign", {"categoria": categoria, "page": pagina})
        if pagina == 0:
            print("Respuesta cruda:", json.dumps(datos, ensure_ascii=False)[:600])
        nuevos = lista_de(datos)
        if not nuevos or nuevos == anteriores:
            break
        filas += nuevos
        anteriores = nuevos
        if isinstance(datos, dict) and (datos.get("last") is True or
                                        pagina + 1 >= datos.get("totalPages", 10**9)):
            break
        pagina += 1
        time.sleep(1)

    df = pd.DataFrame(filas)
    carpeta = RAIZ / str(categoria).replace("/", "_")
    carpeta.mkdir(parents=True, exist_ok=True)
    df.to_csv(carpeta / "_listado.csv", index=False, encoding="utf-8-sig")
    print(f"{len(df)} archivos listados -> {carpeta / '_listado.csv'}")

    if descargar:
        for f in filas:
            url = primero(f, ["url", "presignedUrl", "urlPresign", "enlace", "link", "downloadUrl"])
            nombre = primero(f, ["nombre", "name", "fileName", "nombreArchivo", "titulo"]) or url.split("?")[0].split("/")[-1]
            destino = carpeta / Path(str(nombre)).name
            if destino.exists() or not url:
                continue
            # El enlace presignado ya trae su propia firma: se baja sin el token
            with requests.get(url, stream=True, timeout=300) as r:
                r.raise_for_status()
                with open(destino, "wb") as out:
                    for trozo in r.iter_content(1 << 20):
                        out.write(trozo)
            print("  descargado:", destino.name)
            time.sleep(1)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("accion", choices=["categorias", "archivos"])
    p.add_argument("--categoria")
    p.add_argument("--descargar", action="store_true")
    a = p.parse_args()
    s = sesion()
    if a.accion == "categorias":
        categorias(s)
    else:
        archivos(s, a.categoria, a.descargar)


if __name__ == "__main__":
    main()
