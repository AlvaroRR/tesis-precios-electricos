# Propuesta: formulario del cliente y barra más cercana

*Borrador para conversar con el profesor guía · 09-11-2026*

## 1. Qué le pedimos al cliente (formulario de la plataforma)

| Campo | Tipo | Para qué sirve | Validación |
|---|---|---|---|
| Demanda anual | número, kWh/año | Escala el perfil horario y define cuánta energía se valoriza | > 0; ayuda: "suma de 12 boletas" |
| Ubicación | lista Región → Comuna (346 comunas) | Encontrar la barra del SEN más cercana | Solo comunas de la lista, sin texto libre |
| Tipo de cliente | Libre / Regulado / No sé | Elegir precio (contrato libre vs. precio nudo/tarifa) | Si "No sé": regla por potencia (ver abajo) |
| (Opcional) Potencia conectada | kW | Decidir si puede optar a cliente libre | — |

**Por qué lista de comunas y no texto libre:** se puede precalcular la barra más cercana de las
346 comunas una sola vez (tabla `comuna → barra`), y así la página no depende de un servicio de
geocodificación en cada consulta. Es más simple, rápido y reproducible.

**Regla libre/regulado (para el marco legal):** clientes con potencia conectada > 5.000 kW son libres;
entre 500 y 5.000 kW pueden optar; ≤ 500 kW son regulados (Ley General de Servicios Eléctricos,
DFL 4/2006, art. 147; verificar el artículo y el umbral vigente antes de citarlo).

**Qué devuelve la página:** barra asignada y distancia, precio estimado [$/kWh] y costo anual
estimado = demanda anual × precio (con banda de error del modelo).

## 2. Cómo se obtiene la barra más cercana

1. **Coordenadas de barras.** Fuente principal: el *KMZ del SEN* del Coordinador Eléctrico Nacional
   (un estudio de GIZ / U. Católica de Temuco, 2021, lo usó y contó 1.232 subestaciones).
   Alternativa pública: capa "Subestaciones" de Energía Maps, CNE (<https://energiamaps.cne.cl/>),
   descargable en KML/SHP, pero con actualización 2014–2016.
2. **Geocodificación de la comuna.** Nominatim (OpenStreetMap) con `geopy`: gratis, sin clave,
   máx. 1 consulta/s. Google Maps Geocoding exige tarjeta y clave: no vale la pena para 346 comunas.
3. **Distancia mínima** con la fórmula de haversine (distancia sobre la esfera terrestre):

$$
d = 2R\,\arcsin\!\sqrt{\sin^2\!\left(\frac{\varphi_2-\varphi_1}{2}\right)+\cos\varphi_1\cos\varphi_2\,\sin^2\!\left(\frac{\lambda_2-\lambda_1}{2}\right)}
$$

   donde $\varphi$ es la latitud, $\lambda$ la longitud (en radianes) y $R \approx 6371$ km.
   La barra asignada es $b^* = \arg\min_b d(\text{cliente}, b)$.
4. **Cruce con los datos de precios/demanda.** El nombre de la subestación del KMZ hay que
   empatarlo con la columna `barra` de la API SIP (p. ej. "Alto Jahuel 220"). Este es el paso
   más delicado: los nombres no vienen escritos igual.

Script listo y probado con datos de juguete: `src/barra_cercana.py` (ver README).

## 3. Borrador para el marco teórico: ¿qué es una barra y por qué importa?

Una **barra** es el nodo eléctrico de una subestación donde se conectan generadores, líneas
de transmisión y consumos a un mismo nivel de tensión (p. ej. "Alto Jahuel 220 kV"). En el
mercado chileno la energía se transa **por barra**: el Coordinador calcula un **costo marginal**
(CMg) horario en cada barra, que es el costo de abastecer 1 MWh adicional en ese punto. Los CMg
difieren entre barras por las **pérdidas** de transmisión y por la **congestión** de las líneas
(p. ej. en horas solares el norte tiene CMg cercanos a cero mientras el centro no). Por eso,
para estimar el precio de un cliente no basta con saber cuánto consume: hay que saber **en qué
barra retira** su energía. Los precios regulados también se definen por barra (precios de nudo
fijados por la CNE), y los contratos de clientes libres suelen indexarse a una barra de
referencia. Asignar al cliente la barra más cercana es una aproximación razonable cuando no
se conoce su punto de conexión real.

*Referencias a completar con formato: Ley 20.936 (2016) sobre el Coordinador; informes de CMg del
CEN; informe técnico de precio de nudo de la CNE; Nominatim/OSM.*

## 4. Preguntas para el profesor
1. ¿Lista de comunas o texto libre para la ubicación?
2. ¿Distancia en línea recta basta, o hay que restringir a barras de cierta tensión (p. ej. ≥ 110 kV)?
3. ¿Preguntamos tipo de cliente (libre/regulado) o lo inferimos con la potencia?
