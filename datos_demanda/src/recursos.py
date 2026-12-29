"""
Catálogo de recursos de la API pública del SIP del Coordinador Eléctrico Nacional (CEN).

Fuente: Portal del Desarrollador CEN, Documentación, servicio "SIP Sistema de Información
Pública" (servidor https://sipub.api.coordinador.cl:443), consultado el 05-11-2026.
https://portal.api.coordinador.cl/documentacion

Formato de URL vigente:
    https://sipub.api.coordinador.cl/<recurso>/v4/findByDate?startDate=AAAA-MM-DD&endDate=AAAA-MM-DD&page=0&user_key=...
Parámetros confirmados para demanda-real-estimada: startDate*, endDate* (AAAA-MM-DD), page, limit.
Respuesta: {"data": [ ... ]}. Errores: 401 sin clave, 403 clave incorrecta, 500 otros.

Las rutas antiguas /api/v2/recursos/... (incluidos los contratos de suministro) quedaron
disponibles SOLO hasta el 31-12-2024, así que ya no se usan aquí.
"""

HOST = "https://sipub.api.coordinador.cl"
# Servicio de Planificación (Infotécnica): sirve para ubicar barras/subestaciones en su región.
# Puede que su plan no sea público; confirmarlo en el portal (menú "Aplicaciones").
HOST_PLANIFICACION = "https://planificacion.api.coordinador.cl"

# ruta   -> camino completo después del host
# rango  -> True si se consulta con startDate/endDate
# host   -> (opcional) servidor distinto del SIP
RECURSOS = {
    # ---------- Demanda ----------
    "demanda_real_estimada": {
        "ruta": "demanda-real-estimada/v4/findByDate", "rango": True,
        # Campos: clave_anio_mes, fecha_hora, medida_kwh, barra, suministrador, retiro, tipo, date_control.
        # Demanda real = retiros del sistema (estimación) = generación bruta - consumos propios - pérdidas
        # de transmisión. Se actualiza cada mes. Área: Programación de la Operación.
        "descripcion": "Demanda real estimada: retiros horarios por barra, suministrador y retiro [kWh]",
    },
    "demanda_neta": {
        "ruta": "demanda-neta/v4/findByDate", "rango": True,
        "descripcion": "Demanda neta (demanda menos generación ERV distribuida, por confirmar)",
    },
    "demanda_programada_pcp": {
        "ruta": "demanda-programada-pcp/v4/findByDate", "rango": True,
        "descripcion": "Demanda programada del Programa de Corto Plazo (PCP); posiblemente por barra",
    },
    "demanda_programada_pid": {
        "ruta": "demanda-programada-pid/v4/findByDate", "rango": True,
        "descripcion": "Demanda programada del Programa Intradiario (PID)",
    },
    "pronostico_demanda_corto_plazo": {
        "ruta": "pronosticos-demanda-corto-plazo/v4/findByDate", "rango": True,
        "descripcion": "Pronóstico de demanda de corto plazo del CEN",
    },
    "pronostico_demanda_mediano_plazo": {
        "ruta": "pronosticos-demanda-mediano-plazo/v4/findByDate", "rango": True,
        "descripcion": "Pronóstico de demanda de mediano plazo del CEN",
    },
    # ---------- Transferencias (podrían traer retiros por cliente/barra) ----------
    "transferencia_economica_nacional": {
        "ruta": "transferencia-economica-nacional/v4/findByDate", "rango": True,
        "descripcion": "Transferencias económicas, transmisión nacional",
    },
    "transferencia_economica_zonal": {
        "ruta": "transferencia-economica-zonal/v4/findByDate", "rango": True,
        "descripcion": "Transferencias económicas, transmisión zonal",
    },
    # ---------- Para cruzar con precios (después) ----------
    "costo_marginal_real": {
        "ruta": "costo-marginal-real/v4/findByDate", "rango": True,
        "descripcion": "Costo marginal real por barra",
    },
    # ---------- Ubicación de barras y subestaciones (Infotécnica, servicio Planificación) ----------
    "barras": {
        "host": HOST_PLANIFICACION, "ruta": "activos/barras/v2", "rango": False,
        "descripcion": "Barras del SEN (Infotécnica)",
    },
    "subestaciones": {
        "host": HOST_PLANIFICACION, "ruta": "activos-web/sub-estaciones/v2/extendida", "rango": False,
        "descripcion": "Subestaciones con región/comuna (Infotécnica Web)",
    },
    # ---------- Control: sirve para comprobar que la clave funciona ----------
    "generacion_real_suma_diaria": {
        "ruta": "generacion-real/v3/getDailySum", "rango": False,
        "descripcion": "Generación real del día por tecnología (control de la clave)",
    },
}
