"""
Cliente mínimo para la API pública del SIP del Coordinador Eléctrico Nacional (CEN).

Qué resuelve:
  * Autenticación con `user_key` como parámetro de consulta (manual "Uso de APIs" del portal).
  * Formato vigente: .../<recurso>/v4/findByDate con startDate, endDate y page (desde 0).
  * Límite de uso (60 consultas/hora por defecto según la doc. SIP): ante HTTP 429 espera
    lo que diga la cabecera X-Rate-Limit-Reset (o 60 s) y reintenta.

Fuentes: https://portal.api.coordinador.cl/uso-apis ;
CEN, "Documentación API Pública SIP" v1.1 (2021), secciones 3 y 4.
"""
import os
import time

import requests
from dotenv import load_dotenv

from recursos import HOST


load_dotenv()  # lee SIP_USER_KEY desde el archivo .env

MAX_PAGINAS = 10000       # tope de seguridad para no quedar en un ciclo infinito
LIMITE_PAGINA = 10000     # parámetro `limit` (tamaño de página) de los recursos v4


def _extraer_registros(datos):
    """La forma de la respuesta v3 no está documentada en el manual; aceptamos las comunes."""
    if isinstance(datos, list):
        return datos
    for clave in ("data", "content", "results", "items", "registros"):
        if isinstance(datos.get(clave), list):
            return datos[clave]
    return []


class ClienteSIP:
    _pausa_hasta = 0.0  # instante hasta el que todos los hilos deben esperar (compartido)

    def __init__(self, user_key=None, pausa=1.0):
        self.user_key = user_key or os.getenv("SIP_USER_KEY")
        if not self.user_key or self.user_key.startswith("pega_aqui"):
            raise RuntimeError(
                "Falta la clave. En https://portal.api.coordinador.cl entra a 'Aplicaciones', "
                "copia el user_key de tu plan activo y pégalo en el archivo .env (ver README)."
            )
        self.pausa = pausa                  # segundos entre consultas, por cortesía
        self.sesion = requests.Session()
        self.consultas = 0                  # contador para vigilar el límite horario
        self.ultima_respuesta = None        # para inspeccionar la forma del JSON
        self.ultimas_cabeceras = {}

    def _get(self, url, params=None):
        """GET que NO se rinde fácil: ante límite (429), error del servidor (5xx) o caída de red
        espera y reintenta, cada vez un poco más (30 s, 60 s, ... hasta 10 min), hasta 20 veces.
        Si un hilo choca con el límite, TODOS los hilos esperan juntos (pausa compartida)."""
        for intento in range(20):
            # Respetar una pausa global pedida por otro hilo
            espera_global = ClienteSIP._pausa_hasta - time.time()
            if espera_global > 0:
                time.sleep(espera_global)
            try:
                r = self.sesion.get(url, params=params, timeout=180)
            except requests.RequestException as e:  # sin internet, timeout, conexión cortada
                espera = min(30 * (intento + 1), 600)
                print(f"  Problema de red ({type(e).__name__}); reintento en {espera} s...")
                time.sleep(espera)
                continue
            self.consultas += 1
            if r.status_code == 200:
                time.sleep(self.pausa)
                self.ultimas_cabeceras = r.headers  # para ver el límite de consultas
                self.ultima_respuesta = r.json()
                return self.ultima_respuesta
            if r.status_code == 429 or r.status_code >= 500:
                reset = r.headers.get("X-Rate-Limit-Reset")
                espera = int(reset) + 5 if reset and reset.isdigit() else min(30 * (intento + 1), 600)
                if r.status_code == 429:
                    ClienteSIP._pausa_hasta = max(ClienteSIP._pausa_hasta, time.time() + espera)
                print(f"  HTTP {r.status_code} (límite o servidor ocupado); espero {espera} s y sigo...")
                time.sleep(espera)
            else:
                # 401/403: clave mala o sin suscripción; 404: ruta inexistente -> no tiene sentido reintentar
                raise RuntimeError(f"HTTP {r.status_code} en {r.url.split('user_key')[0]}\n{r.text[:500]}")
        raise RuntimeError(f"Sin respuesta válida tras 20 intentos: {url}")

    def obtener_todo(self, ruta, inicio=None, fin=None, host=HOST, **filtros):
        """Devuelve TODOS los registros de un recurso (ruta completa, p. ej.
        'demanda-real-estimada/v4/findByDate'), recorriendo las páginas."""
        url = f"{host}/{ruta}"
        registros, anteriores = [], None
        for pagina in range(MAX_PAGINAS):
            params = {"page": pagina, "limit": LIMITE_PAGINA, "user_key": self.user_key, **filtros}
            if inicio:
                params.update(startDate=inicio, endDate=fin or inicio)
            datos = self._get(url, params)
            nuevos = _extraer_registros(datos)
            # Si la API ignora "page" y repite lo mismo, paramos para no duplicar
            if not nuevos or nuevos == anteriores:
                break
            registros.extend(nuevos)
            anteriores = nuevos
            # Si llegó una página incompleta, era la última
            if len(nuevos) < LIMITE_PAGINA:
                break
            if isinstance(datos, dict):
                if datos.get("last") is True:
                    break
                total_paginas = datos.get("totalPages")
                if total_paginas is not None and pagina + 1 >= total_paginas:
                    break
        return registros
