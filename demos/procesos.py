"""Reglas por proceso (torneado, fresado, impresión FDM), rastreo de errores
hasta el parámetro y corrección sugerida. Se carga después de comun.py.

Cada umbral lleva su fuente; los de fresado y torneado siguen a
docs/validacion_reglas.md. Donde las fuentes difieren hay dos niveles: aviso
(recomendado) y violación (límite). Los marcados SIN FUENTE son marcadores de
posición o convenciones propias.

Los comentarios usan las marcas [FUSION], [CALCULO] y [REGLA] explicadas al
principio de comun.py. Casi todo este archivo es [CALCULO] o [REGLA]: los
datos que lee directamente de Fusion se marcan línea por línea.
"""

from typing import TYPE_CHECKING

if TYPE_CHECKING:  # Solo para el editor; dentro de Fusion estos nombres los inyecta puente.py.
    from comun import *

# [REGLA] Umbrales por proceso, con su fuente.
REGLAS = {
    'torneado': {
        'eje': [1, 0, 0],              # eje del husillo
        'esbeltez_max': 8.0,           # con contrapunto: DFMPro 8, CADEM hasta 10, mecánica cerca de 10
        'pared_min_mm': 0.5,           # límite: Protolabs, sin segunda fuente
        'pared_recomendada_mm': 0.8,   # aviso: Xometry, metales en general
        'ranura_ancho_min_mm': 1.2,    # ancho del inserto (Protolabs); con perfil sale del perfil
        'diametro_min_mm': 0.76,       # límite de un servicio (Protolabs); configurable
        'radio_punta_mm': 0.4,         # inserto de punta 04 (ISO 1832); con perfil sale del perfil
        'relacion_agujero_max': 4.0,   # Hubs: profundidad recomendada 4 x diámetro
        'diametro_max_mm': 203.0,      # torno de referencia Haas TL-1, con torreta y sin herramienta
        'largo_max_mm': 762.0,         # recorrido Z del TL-1; la pieza admisible es algo menor
    },
    'fresado': {
        'eje': [0, 0, 1],
        'radio_herr_mm': 3.0,          # fresa de 6 mm disponible; propio del taller
        'radio_por_profundidad': 1.0 / 3.0,  # aviso: Hubs, radio >= 1/3 de la profundidad
        'radio_por_profundidad_limite': 1.0 / 6.0,  # violación: CNCCookbook 1/6, SendCutSend 1/5
        'fresa_por_radio_max': 1.5,    # aviso: fresa <= 1.5 x radio (Sandvik, Xometry, Weinberg)
        'relacion_max': 4.0,           # profundidad / ancho: Hubs 4, Xometry 3 a 5, SolidWorks 3
        'relacion_nivel': 'aviso',     # el límite duro es el alcance de la fresa (regla del perfil)
        'relacion_agujero_max': 4.0,   # aviso: Hubs, Xometry, CNCCookbook (NPTEL y SolidWorks: 3)
        'relacion_agujero_limite': 10.0,  # violación: Hubs, Xometry, CNCCookbook
        'pared_min_mm': 0.8,           # Hubs, Xometry, RapidDirect
        'grabado_prof_max_mm': 1.5,    # esquina viva más corta que esto = grabado; convención propia
        'grabado_prof_relativa': 0.005,  # o que el 0.5 % de la diagonal de la pieza; convención propia
    },
    'fdm': {
        'eje': [0, 0, 1],              # dirección de construcción
        'voladizo_max_grados': 45.0,   # Makerverse
        'puente_max_mm': 5.0,          # Makerverse
        'pared_min_mm': 0.8,           # dos anchos de extrusión con boquilla de 0.4 mm
        'rendija_min_mm': 0.5,         # holgura mínima para que no se fusione; SIN FUENTE
        'agujero_min_mm': 2.0,         # guía universitaria (resumen de búsqueda)
        'agujero_horizontal_max_mm': 8.0,  # Makerverse
        'volumen_mm': [220.0, 220.0, 250.0],  # impresora de escritorio típica; SIN FUENTE
    },
}

# 'min': lo medido debe ser >= umbral; 'max': debe ser <= umbral.
SENTIDO = {
    'radio_interno_minimo': 'min', 'espesor_pared': 'min', 'rendija': 'min',
    'radio_interno_recomendado': 'min', 'espesor_pared_recomendado': 'min',
    'relacion_agujero_recomendada': 'max',
    'radio_interno_torneado': 'min', 'ranura_angosta': 'min', 'agujero_minimo': 'min',
    'diametro_minimo': 'min',
    'relacion_agujero': 'max', 'relacion_aspecto_cavidad': 'max', 'esbeltez': 'max',
    'relacion_agujero_axial': 'max', 'diametro_maximo': 'max', 'largo_maximo': 'max',
    'voladizo': 'max', 'puente': 'max', 'agujero_horizontal': 'max',
    'volumen_de_impresion': 'max',
}


def reglas_de(proceso):
    """Umbrales del proceso sobre los valores por defecto de comun."""
    return dict(CFG_DEFECTO, **REGLAS[proceso])


# ----------------------------------------------------------------- torneado

def revisar_torneado(cuerpo, r):
    eje = vector_unitario(r['eje'])
    violaciones = []
    concavas = {a.tempId for a in cuerpo.concaveEdges}  # [FUSION] BRepBody.concaveEdges

    # [CALCULO] Pruebas geométricas propias: ¿el punto está sobre el eje?,
    # ¿la superficie es coaxial?, ¿qué tramo del eje ocupa la cara?
    def sobre_el_eje(punto):
        v = punto.asVector()
        t = v.dotProduct(eje)
        return ((v.x - eje.x * t) ** 2 + (v.y - eje.y * t) ** 2 + (v.z - eje.z * t) ** 2) ** 0.5 < 1e-6

    def coaxial(superficie):
        return superficie.axis.isParallelTo(eje) and sobre_el_eje(superficie.origin)

    def tramo(cara):
        caja = cara.boundingBox
        a = caja.minPoint.asVector().dotProduct(eje)
        b = caja.maxPoint.asVector().dotProduct(eje)
        return min(a, b), max(a, b)

    def circulos_coaxiales(cara):
        salida = []
        for arista in cara.edges:
            circulo = adsk.core.Circle3D.cast(arista.geometry)
            if circulo and sobre_el_eje(circulo.center):
                salida.append((arista, circulo.radius))
        return salida

    # [FUSION] El tipo de superficie de cada cara (plano, cilindro, cono,
    # toro, esfera) y sus parámetros (radio, eje, normal).
    # [CALCULO] La clasificación en exterior, interior o no de revolución.
    externos, internos, no_revolucion, toros = [], [], [], []
    for cara in cuerpo.faces:
        g = cara.geometry                                  # [FUSION] BRepFace.geometry
        plano = adsk.core.Plane.cast(g)
        if plano:
            if not plano.normal.isParallelTo(eje):
                no_revolucion.append(cara)
            continue
        cilindro = adsk.core.Cylinder.cast(g)
        if cilindro:
            if coaxial(cilindro):
                x0, x1 = tramo(cara)
                fila = {'cara': cara, 'radio': cilindro.radius, 'x0': x0, 'x1': x1}  # radio [FUSION], tramo [CALCULO]
                (internos if info_cilindro(cara, eje)['concava'] else externos).append(fila)
            else:
                no_revolucion.append(cara)
            continue
        cono, toro, esfera = adsk.core.Cone.cast(g), adsk.core.Torus.cast(g), adsk.core.Sphere.cast(g)
        if (cono and coaxial(cono)) or (esfera and sobre_el_eje(esfera.origin)):
            continue
        if toro and coaxial(toro):
            toros.append((cara, toro))
            continue
        no_revolucion.append(cara)

    if no_revolucion:
        violaciones.append({                               # [REGLA] nivel informativo
            'regla': 'operacion_secundaria', 'nivel': 'info',
            'detalle': '{} caras no son de revolución: requieren fresado o herramienta motorizada'.format(
                len(no_revolucion)),
            'medido': len(no_revolucion), 'umbral': 0, 'unidad': 'caras',
            'ubicacion_mm': punto_mm(no_revolucion[0].pointOnFace),
            'caras': [c.tempId for c in no_revolucion],
        })

    # [CALCULO] Ranuras: cilindro exterior cuyos dos bordes circulares son cóncavos.
    # Fusion no reconoce ranuras; se deducen de la topología.
    ranuras = set()
    for fila in externos:
        lados = circulos_coaxiales(fila['cara'])
        if len(lados) != 2 or not all(a.tempId in concavas for a, _ in lados):
            continue
        ranuras.add(fila['cara'].tempId)
        ancho = fila['x1'] - fila['x0']                    # [CALCULO]
        if mm(ancho) < r['ranura_ancho_min_mm'] - 1e-6:    # [REGLA]
            violaciones.append({
                'regla': 'ranura_angosta', 'detalle': 'ranura exterior más angosta que el inserto',
                'medido': mm(ancho), 'umbral': r['ranura_ancho_min_mm'], 'unidad': 'mm',
                'ubicacion_mm': punto_mm(fila['cara'].pointOnFace), 'caras': [fila['cara'].tempId],
            })

    for fila in externos:  # incluye el fondo de las ranuras
        if mm(2 * fila['radio']) < r['diametro_min_mm'] - 1e-6:  # [REGLA] sobre el radio [FUSION]
            violaciones.append({
                'regla': 'diametro_minimo', 'detalle': 'cuello más delgado que el mínimo torneable',
                'medido': mm(2 * fila['radio']), 'umbral': r['diametro_min_mm'], 'unidad': 'mm',
                'ubicacion_mm': punto_mm(fila['cara'].pointOnFace), 'caras': [fila['cara'].tempId],
            })

    # Esbeltez y envolvente de la máquina.
    caja = cuerpo.boundingBox                              # [FUSION] BRepBody.boundingBox
    largo = abs(caja.maxPoint.asVector().dotProduct(eje) - caja.minPoint.asVector().dotProduct(eje))  # [CALCULO]
    tramos = [f for f in externos if f['cara'].tempId not in ranuras]
    if tramos:
        fino = min(tramos, key=lambda f: f['radio'])
        esbeltez = largo / (2.0 * fino['radio'])           # [CALCULO] largo / diámetro mínimo
        if esbeltez > r['esbeltez_max']:                   # [REGLA]
            violaciones.append({
                'regla': 'esbeltez',
                'detalle': 'largo {} mm sobre diámetro mínimo {} mm'.format(mm(largo), mm(2 * fino['radio'])),
                'medido': round(esbeltez, 2), 'umbral': r['esbeltez_max'], 'unidad': 'largo/diám',
                'ubicacion_mm': punto_mm(fino['cara'].pointOnFace), 'caras': [fino['cara'].tempId],
            })
        grueso = max(tramos, key=lambda f: f['radio'])
        if mm(2 * grueso['radio']) > r['diametro_max_mm']:  # [REGLA]
            violaciones.append({
                'regla': 'diametro_maximo', 'detalle': 'diámetro mayor que la capacidad del torno',
                'medido': mm(2 * grueso['radio']), 'umbral': r['diametro_max_mm'], 'unidad': 'mm',
                'ubicacion_mm': punto_mm(grueso['cara'].pointOnFace), 'caras': [grueso['cara'].tempId],
            })
    if mm(largo) > r['largo_max_mm']:                      # [REGLA]
        violaciones.append({
            'regla': 'largo_maximo', 'detalle': 'pieza más larga que la capacidad del torno',
            'medido': mm(largo), 'umbral': r['largo_max_mm'], 'unidad': 'mm',
            'ubicacion_mm': punto_mm(cuerpo.physicalProperties.centerOfMass), 'caras': [],
        })

    # [CALCULO] Rincón de hombro vivo: arista cóncava circular entre un cilindro
    # exterior y una cara perpendicular al eje (fuera de las ranuras).
    # [REGLA] Cada rincón encontrado es una violación.
    externos_ids = {f['cara'].tempId for f in externos}
    for arista in cuerpo.concaveEdges:
        circulo = adsk.core.Circle3D.cast(arista.geometry)
        if not circulo or not sobre_el_eje(circulo.center):
            continue
        caras = [arista.faces.item(i) for i in range(arista.faces.count)]
        ids = [c.tempId for c in caras]
        if any(i in ranuras for i in ids) or not any(i in externos_ids for i in ids):
            continue
        if not any(adsk.core.Plane.cast(c.geometry) for c in caras):
            continue
        violaciones.append({
            'regla': 'radio_interno_torneado', 'detalle': 'rincón de hombro vivo (sin radio ni ranura de salida)',
            'medido': 0.0, 'umbral': r['radio_punta_mm'], 'unidad': 'mm',
            'ubicacion_mm': punto_mm(arista.pointOnEdge), 'caras': ids,
        })
    # [CALCULO] Redondeos de hombro (toros): cóncavo o convexo según la normal
    # [FUSION] respecto del centro del tubo; el radio es Torus.minorRadius [FUSION].
    for cara, toro in toros:
        punto = cara.pointOnFace
        normal = normal_de_cara(cara, punto)
        a = toro.axis.copy()
        a.normalize()
        v = toro.origin.vectorTo(punto)
        t = v.dotProduct(a)
        radial = V(v.x - a.x * t, v.y - a.y * t, v.z - a.z * t)
        if radial.length < 1e-9 or not normal:
            continue
        radial.normalize()
        centro_tubo = P(toro.origin.x + radial.x * toro.majorRadius,
                        toro.origin.y + radial.y * toro.majorRadius,
                        toro.origin.z + radial.z * toro.majorRadius)
        if normal.dotProduct(centro_tubo.vectorTo(punto)) >= 0:
            continue  # redondeo exterior (convexo): no limita a la herramienta
        if mm(toro.minorRadius) < r['radio_punta_mm'] - 1e-6:  # [REGLA]
            violaciones.append({
                'regla': 'radio_interno_torneado', 'detalle': 'redondeo de hombro menor que la punta del inserto',
                'medido': mm(toro.minorRadius), 'umbral': r['radio_punta_mm'], 'unidad': 'mm',
                'ubicacion_mm': punto_mm(punto), 'caras': [cara.tempId],
            })

    for fila in internos:
        profundidad = fila['x1'] - fila['x0']              # [CALCULO]
        relacion = profundidad / (2.0 * fila['radio'])     # [CALCULO]
        if relacion > r['relacion_agujero_max']:           # [REGLA]
            violaciones.append({
                'regla': 'relacion_agujero_axial',
                'detalle': 'agujero axial D{} x {} mm'.format(mm(2 * fila['radio']), mm(profundidad)),
                'medido': round(relacion, 2), 'umbral': r['relacion_agujero_max'], 'unidad': 'prof/diám',
                'ubicacion_mm': punto_mm(fila['cara'].pointOnFace), 'caras': [fila['cara'].tempId],
            })
    return violaciones


# --------------------------------------------------------------- impresión

def luz_sin_apoyo(cara, concavas):
    """Luz que debe salvar un techo horizontal, en cm, y de qué tipo es.
    Las aristas cóncavas del techo son las que tienen material debajo
    (apoyos); las convexas quedan al aire. Supone construcción en +Z."""
    # [CALCULO] Fusion no conoce "puentes": la luz se deduce de qué aristas
    # del techo son cóncavas [FUSION] y de la distancia entre ellas [FUSION].
    apoyos = [a for a in cara.edges if a.tempId in concavas]
    ext = extension_caja(cara.boundingBox)

    def vertices(arista):
        return {v.tempId for v in (arista.startVertex, arista.endVertex) if v}

    luces = []
    for i in range(len(apoyos)):
        for j in range(i + 1, len(apoyos)):
            if vertices(apoyos[i]) & vertices(apoyos[j]):
                continue  # apoyos contiguos: no hay luz entre ellos
            medida = seguro(lambda: APP.measureManager.measureMinimumDistance(apoyos[i], apoyos[j]))  # [FUSION]
            if medida:
                luces.append(medida.value)
    if luces:
        return min(luces), 'puente entre apoyos'
    if not apoyos:
        return max(ext[0], ext[1]), 'techo sin ningún apoyo'
    linea = adsk.core.Line3D.cast(apoyos[0].geometry)
    if not linea:
        return max(ext[0], ext[1]), 'voladizo plano'
    d = linea.startPoint.vectorTo(linea.endPoint)
    d.normalize()
    cotas = [-v.geometry.x * d.y + v.geometry.y * d.x for v in cara.vertices]
    return (max(cotas) - min(cotas)) if cotas else max(ext[0], ext[1]), 'voladizo plano'


def revisar_fdm(cuerpo, r):
    violaciones = []
    arriba = vector_unitario(r['eje'])
    caja = cuerpo.boundingBox
    cama = caja.minPoint.z
    concavas = {a.tempId for a in cuerpo.concaveEdges}    # [FUSION]

    # [CALCULO] Ángulo de voladizo de cada cara plana a partir de su normal [FUSION].
    for cara in cuerpo.faces:
        if not adsk.core.Plane.cast(cara.geometry):
            continue
        normal = normal_de_cara(cara)
        if not normal:
            continue
        abajo = -normal.dotProduct(arriba)
        if abajo <= 1e-6:
            continue
        limite = cara.boundingBox
        if abajo > 0.999 and abs(limite.minPoint.z - cama) < 1e-6:
            continue  # apoyada en la cama
        angulo = math.degrees(math.asin(min(1.0, abajo)))  # 0 = pared vertical, 90 = techo
        if angulo <= r['voladizo_max_grados'] + 1e-6:       # [REGLA]
            continue
        if abajo > 0.999:  # techo horizontal: vale si la luz sin apoyo es corta
            luz, tipo = luz_sin_apoyo(cara, concavas)       # [CALCULO]
            if mm(luz) <= r['puente_max_mm'] + 1e-6:        # [REGLA]
                continue
            violaciones.append({
                'regla': 'puente', 'detalle': tipo,
                'medido': mm(luz), 'umbral': r['puente_max_mm'], 'unidad': 'mm de luz',
                'ubicacion_mm': punto_mm(cara.pointOnFace), 'caras': [cara.tempId],
            })
        else:
            violaciones.append({
                'regla': 'voladizo', 'detalle': 'cara inclinada que necesita soporte',
                'medido': round(angulo, 2), 'umbral': r['voladizo_max_grados'], 'unidad': 'grados',
                'ubicacion_mm': punto_mm(cara.pointOnFace), 'caras': [cara.tempId],
            })

    # [CALCULO] Agujeros: cilindros cóncavos de vuelta completa, verticales u
    # horizontales (con info_cilindro de comun.py).
    grupos = {}
    for cara in cuerpo.faces:
        cilindro = adsk.core.Cylinder.cast(cara.geometry)
        if not cilindro:
            continue
        info = info_cilindro(cara, arriba)
        if not info['concava']:
            continue
        horizontal = cilindro.axis.isPerpendicularTo(arriba)  # eje [FUSION], orientación [CALCULO]
        if not (info['paralelo_a_herramienta'] or horizontal):
            continue
        clave = (info['centro'], round(info['radio'], 5), horizontal)
        grupos.setdefault(clave, []).append((cara, info))
    for (_, radio, horizontal), miembros in grupos.items():
        if sum(i['fraccion'] or 0 for _, i in miembros) < 0.95:
            continue
        caras = [c.tempId for c, _ in miembros]
        ubicacion = punto_mm(miembros[0][0].pointOnFace)
        diametro = mm(2 * radio)
        # [REGLA] Las dos comparaciones siguientes.
        if horizontal and diametro > r['agujero_horizontal_max_mm'] + 1e-6:
            violaciones.append({
                'regla': 'agujero_horizontal', 'detalle': 'agujero horizontal cuyo techo necesita soporte',
                'medido': diametro, 'umbral': r['agujero_horizontal_max_mm'], 'unidad': 'mm',
                'ubicacion_mm': ubicacion, 'caras': caras,
            })
        if not horizontal and diametro < r['agujero_min_mm'] - 1e-6:
            violaciones.append({
                'regla': 'agujero_minimo', 'detalle': 'agujero vertical demasiado pequeño',
                'medido': diametro, 'umbral': r['agujero_min_mm'], 'unidad': 'mm',
                'ubicacion_mm': ubicacion, 'caras': caras,
            })

    ext = [mm(e) for e in extension_caja(caja)]            # [CALCULO] sobre boundingBox [FUSION]
    for i, nombre in enumerate('XYZ'):
        if ext[i] > r['volumen_mm'][i] + 1e-6:              # [REGLA]
            violaciones.append({
                'regla': 'volumen_de_impresion', 'detalle': 'no cabe en la impresora en ' + nombre,
                'medido': ext[i], 'umbral': r['volumen_mm'][i], 'unidad': 'mm',
                'ubicacion_mm': punto_mm(cuerpo.physicalProperties.centerOfMass), 'caras': [],
            })
    return violaciones


# ------------------------------------------- fresado con varios montajes

MONTAJES = [(0, 0, 1), (0, 0, -1), (1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0)]


def revisar_fresado_multieje(cuerpo, r, montajes=MONTAJES):
    """Reglas de fresado de 3 ejes sin fijar un eje de herramienta: cada
    rasgo se evalúa desde la dirección por la que de verdad se puede
    mecanizar, entre los montajes permitidos. Sirve para piezas importadas
    (no usa el historial). Devuelve (violaciones, datos)."""
    # [CALCULO] Toda esta función es nuestra. De Fusion usa: normales, tipo y
    # parámetros de cada superficie, concaveEdges, y findBRepUsingRay para
    # saber si la herramienta llega (todo [FUSION]). Qué montajes probar, qué
    # cuenta como unión suelo-pared, grabado o redondeo de fondo es [CALCULO];
    # cada violación emitida es [REGLA].
    componente = cuerpo.parentComponent
    direcciones = [vector_unitario(d) for d in montajes]
    separacion = 1e-3  # 0.01 mm: aparta el origen del rayo de la propia geometría
    violaciones = []
    datos = {'union_suelo_pared': 0, 'esquinas_sin_acceso': 0, 'esquinas_de_grabado': 0,
             'concavas_curvas': 0, 'redondeos_de_fondo': 0, 'redondeos_sin_acceso': 0, 'rayos': 0}
    grabado = {'caras': set(), 'punto': None}
    # Un grabado es poco profundo en relación con la pieza, no en milímetros
    # absolutos: el mismo logotipo mide 1.2 mm de fondo en una pieza y 2 en otra.
    caja = cuerpo.boundingBox
    fondo_grabado = max(r.get('grabado_prof_max_mm', 0.0),
                        r.get('grabado_prof_relativa', 0.0) * mm(caja.minPoint.distanceTo(caja.maxPoint)))

    def libre(punto, hacia_el_aire, d, propias):
        """¿Llega la herramienta a 'punto' viniendo desde la dirección d?"""
        datos['rayos'] += 1
        origen = P(punto.x + (hacia_el_aire.x + d.x) * separacion,
                   punto.y + (hacia_el_aire.y + d.y) * separacion,
                   punto.z + (hacia_el_aire.z + d.z) * separacion)
        return not any(dist > 1e-5 and cara.tempId not in propias
                       for cara, dist in lanzar_rayo(componente, origen, d))

    # 1. Acceso de cada cara y montajes necesarios.
    visibles = {}
    for cara in cuerpo.faces:
        punto = cara.pointOnFace
        normal = normal_de_cara(cara, punto)
        if not normal:
            continue
        desde = set()
        for k, d in enumerate(direcciones):
            if normal.dotProduct(d) < -1e-3:
                continue  # la cara mira en contra de la herramienta
            if libre(punto, normal, d, {cara.tempId}):
                desde.add(k)
        visibles[cara.tempId] = desde
        if not desde:
            violaciones.append({
                'regla': 'accesibilidad', 'nivel': 'aviso',
                'detalle': 'ningún montaje de 3 ejes la alcanza: pide montaje inclinado, 5 ejes u otro proceso',
                'medido': 0, 'umbral': 1, 'unidad': 'montajes', 'ubicacion_mm': punto_mm(punto),
                'caras': [cara.tempId],
            })
    pendientes = {cid for cid, desde in visibles.items() if desde}
    usados = []
    while pendientes:  # cobertura voraz: el montaje que más caras nuevas resuelve
        mejor = max(range(len(direcciones)),
                    key=lambda k: sum(1 for cid in pendientes if k in visibles[cid]))
        cubre = {cid for cid in pendientes if mejor in visibles[cid]}
        if not cubre:
            break
        usados.append(list(montajes[mejor]))
        pendientes -= cubre
    datos['montajes_necesarios'] = usados

    # 2. Esquinas internas vivas: solo cuentan si la única forma de llegar es
    #    a lo largo de la arista (unión pared-pared). Si la herramienta puede
    #    venir de frente a una de las dos caras, es una unión suelo-pared.
    for arista in cuerpo.concaveEdges:
        linea = adsk.core.Line3D.cast(arista.geometry)
        if not linea:
            datos['concavas_curvas'] += 1
            continue
        t = linea.startPoint.vectorTo(linea.endPoint)
        if t.length < 1e-9 or arista.faces.count != 2:
            continue
        t.normalize()
        punto = arista.pointOnEdge
        c1, c2 = arista.faces.item(0), arista.faces.item(1)
        n1, n2 = normal_de_cara(c1, punto), normal_de_cara(c2, punto)
        if not n1 or not n2:
            continue
        aire = V(n1.x + n2.x, n1.y + n2.y, n1.z + n2.z)
        if aire.length < 1e-9:
            continue
        aire.normalize()
        propias = {c1.tempId, c2.tempId}
        suelo_pared = a_lo_largo = False
        for d in direcciones:
            alineacion = abs(t.dotProduct(d))
            if alineacion > 0.999:
                if libre(punto, aire, d, propias):
                    a_lo_largo = True
            elif alineacion < 1e-3 and (n1.dotProduct(d) > 0.999 or n2.dotProduct(d) > 0.999):
                if libre(punto, aire, d, propias):
                    suelo_pared = True
                    break
        if suelo_pared:
            datos['union_suelo_pared'] += 1
        elif a_lo_largo:
            if mm(arista.length) <= fondo_grabado:
                # Esquina viva de muy poca profundidad: letras o logotipos grabados.
                datos['esquinas_de_grabado'] += 1
                grabado['caras'] |= propias
                grabado['punto'] = punto
            else:
                violaciones.append({
                    'regla': 'radio_interno_minimo', 'detalle': 'esquina interna viva entre dos paredes',
                    'medido': 0.0, 'umbral': r['radio_herr_mm'], 'unidad': 'mm',
                    'ubicacion_mm': punto_mm(punto), 'caras': sorted(propias), 'arista': arista.tempId,
                })
        else:
            datos['esquinas_sin_acceso'] += 1
    if datos['esquinas_de_grabado']:
        violaciones.append({
            'regla': 'grabado', 'nivel': 'info',
            'detalle': '{} esquinas vivas de menos de {} mm de fondo: parece texto grabado'.format(
                datos['esquinas_de_grabado'], round(fondo_grabado, 2)),
            'medido': datos['esquinas_de_grabado'], 'umbral': 0, 'unidad': 'esquinas',
            'ubicacion_mm': punto_mm(grabado['punto']), 'caras': sorted(grabado['caras']),
        })

    # 3. Cilindros cóncavos: agujeros (vuelta completa) y redondeos internos.
    grupos = {}
    for cara in cuerpo.faces:
        cilindro = adsk.core.Cylinder.cast(cara.geometry)
        if not cilindro:
            continue
        eje = cilindro.axis.copy()
        eje.normalize()
        info = info_cilindro(cara, eje)
        if not info['concava']:
            continue
        sentido = tuple(round(abs(c), 4) for c in (eje.x, eje.y, eje.z))
        grupos.setdefault((sentido, info['centro'], round(info['radio'], 5)), []).append((cara, info, eje))
    for (_, _, radio), miembros in grupos.items():
        fraccion = sum(i['fraccion'] or 0 for _, i, _ in miembros)
        altura = max(i['altura'] for _, i, _ in miembros)
        caras = [c.tempId for c, _, _ in miembros]
        cara, _, eje = miembros[0]
        punto = cara.pointOnFace
        normal = normal_de_cara(cara, punto)
        ubicacion = punto_mm(punto)
        por_el_eje = any(abs(eje.dotProduct(d)) > 0.999 and libre(punto, normal, d, set(caras))
                         for d in direcciones)
        if fraccion >= 0.95:
            relacion = altura / (2.0 * radio)
            limite = r.get('relacion_agujero_limite', r['relacion_agujero_max'])
            if relacion > r['relacion_agujero_max']:
                duro = relacion > limite
                violaciones.append({
                    'regla': 'relacion_agujero' if duro else 'relacion_agujero_recomendada',
                    'nivel': 'violacion' if duro else 'aviso',
                    'detalle': 'agujero D{} x {} mm'.format(mm(2 * radio), mm(altura)),
                    'medido': round(relacion, 2), 'umbral': limite if duro else r['relacion_agujero_max'],
                    'unidad': 'prof/diam', 'ubicacion_mm': ubicacion, 'caras': caras,
                })
            continue
        de_fondo = any(abs(eje.dotProduct(d)) < 1e-3 and normal.dotProduct(d) > 1e-3
                       and libre(punto, normal, d, set(caras)) for d in direcciones)
        if de_fondo:
            datos['redondeos_de_fondo'] += 1  # lo hace una fresa tórica o esférica
        elif por_el_eje:
            limite, recomendado = umbrales_de_radio(mm(altura), r)
            if mm(radio) < limite - 1e-6:
                violaciones.append({
                    'regla': 'radio_interno_minimo', 'detalle': 'redondeo interno menor que el mínimo',
                    'medido': mm(radio), 'umbral': round(limite, 3), 'unidad': 'mm',
                    'ubicacion_mm': ubicacion, 'caras': caras,
                })
            elif mm(radio) < recomendado - 1e-6:
                violaciones.append({
                    'regla': 'radio_interno_recomendado', 'nivel': 'aviso',
                    'detalle': 'redondeo interno menor que el recomendado',
                    'medido': mm(radio), 'umbral': round(recomendado, 3), 'unidad': 'mm',
                    'ubicacion_mm': ubicacion, 'caras': caras,
                })
        else:
            datos['redondeos_sin_acceso'] += 1
    return violaciones, datos


# ------------------------------------------------------------------ común

def revisar_separaciones(cuerpo, r):
    """Pared y rendija mínimas exactas entre caras no adyacentes."""
    # La medición es separacion_minima [CALCULO] de comun.py; aquí solo se
    # compara con los umbrales del proceso [REGLA].
    recomendada = max(r.get('pared_recomendada_mm', 0.0), r['pared_min_mm'])
    limite = max(recomendada, r.get('rendija_min_mm', 0.0))
    por_tipo = separacion_minima(cuerpo, limite / 10.0)['por_tipo']
    reglas = [
        ('contacto', 'contacto_sin_arista', None, 'caras que se tocan sin compartir arista (espesor cero)'),
        ('pared', 'espesor_pared', recomendada, 'pared más delgada que el mínimo'),
        ('rendija', 'rendija', r.get('rendija_min_mm'), 'rendija más angosta que el mínimo'),
    ]
    violaciones = []
    for tipo, regla, minimo, detalle in reglas:
        s = por_tipo.get(tipo)
        if not s or (tipo != 'contacto' and (not minimo or s['valor_mm'] >= minimo - 1e-9)):
            continue
        nivel = 'violacion'
        if tipo == 'pared' and s['valor_mm'] >= r['pared_min_mm'] - 1e-9:  # entre el límite y lo recomendado
            regla, detalle, nivel = 'espesor_pared_recomendado', 'pared más delgada que lo recomendado', 'aviso'
        elif tipo == 'pared':
            minimo = r['pared_min_mm']
        violaciones.append({'regla': regla, 'nivel': nivel, 'detalle': detalle, 'umbral': minimo,
                            'medido': s['valor_mm'], 'unidad': 'mm', 'ubicacion_mm': s['ubicacion_mm'],
                            'caras': s['caras']})
    return violaciones


def revisar_proceso(proceso, diseno, reglas=None):
    """Todas las reglas del proceso sobre el diseño activo. Devuelve violaciones."""
    r = reglas or reglas_de(proceso)
    raiz = diseno.rootComponent
    solidos = [c for c in raiz.bRepBodies if c.isSolid]
    if not solidos:
        return [{'regla': 'sin_cuerpo', 'detalle': 'no hay cuerpo sólido', 'medido': 0, 'umbral': 1,
                 'unidad': 'cuerpos', 'ubicacion_mm': [0, 0, 0], 'caras': []}]
    cuerpo = solidos[0]
    if proceso == 'torneado':
        violaciones = revisar_torneado(cuerpo, r)
    elif proceso == 'fresado':
        violaciones, _, _ = revision_rapida(diseno, cuerpo, r)
        v, _ = medir_accesibilidad(raiz, cuerpo, vector_unitario(r['eje']), Crono())
        violaciones += v
    else:
        violaciones = revisar_fdm(cuerpo, r)
    violaciones += revisar_separaciones(cuerpo, r)
    if len(solidos) > 1:
        violaciones.append({'regla': 'pieza_partida', 'detalle': 'el diseño quedó en varios cuerpos',
                            'medido': len(solidos), 'umbral': 1, 'unidad': 'cuerpos',
                            'ubicacion_mm': punto_mm(solidos[1].physicalProperties.centerOfMass), 'caras': []})
    for v in violaciones:
        v.setdefault('nivel', 'violacion')
        v['sentido'] = SENTIDO.get(v['regla'])
    return violaciones


def aviso_de_fusion(diseno):
    """Lo que Fusion le muestra al usuario: operaciones que no están sanas."""
    # [FUSION] healthState y errorOrWarningMessage, solo con el HTML quitado.
    return ['{} {}: {}'.format(f['nombre'], f['salud'], (limpiar_mensaje(f['mensaje']) or '')[:100])
            for f in recorrer_historial(diseno) if f['salud'] not in ('Healthy', None)]


# ----------------------------------------------------------------- rastreo
# [CALCULO] Todo el rastreo y la corrección son nuestros: Fusion no relaciona
# un defecto con un parámetro. Lo que sí sale de Fusion se marca en cada línea.

def distancia_mm(a, b):
    return sum((a[i] - b[i]) ** 2 for i in range(3)) ** 0.5


# Reglas de la pieza entera: hay una sola por pieza y el punto que las señala
# se corre al corregir (23 mm al acortar el eje), así que no sirve para reconocerlas.
GLOBALES = {'esbeltez', 'esbeltez_recomendada', 'largo_maximo', 'diametro_maximo', 'envolvente_de_maquina',
            'pieza_partida'}


def buscar_gemela(violaciones, referencia, radio_mm=8.0):
    """La misma violación tras un recálculo: misma regla y lugar más cercano."""
    mismas = [v for v in violaciones if v['regla'] == referencia['regla']]
    if not mismas:
        return None
    cercana = min(mismas, key=lambda v: distancia_mm(v['ubicacion_mm'], referencia['ubicacion_mm']))
    if referencia['regla'] not in GLOBALES and \
            distancia_mm(cercana['ubicacion_mm'], referencia['ubicacion_mm']) > radio_mm:
        return None
    return cercana


def rastrear_por_caras(diseno, violacion):
    """Violación -> caras -> operaciones (Feature.faces) -> parámetros de la
    operación y de su boceto -> parámetros de usuario de los que dependen."""
    origen, _ = origen_de_caras(diseno)
    params = parametros_por_origen(diseno)
    bocetos = bocetos_por_operacion(diseno)
    trazar([violacion], origen, params, bocetos)
    # Las caras de un patrón o una simetría figuran como del patrón, no de la
    # operación copiada: hay que seguir sus entradas para llegar a ella.
    with grupos_abiertos(diseno):
        fuentes = [f for f in operaciones_copiadas(diseno, violacion['operaciones'])
                   if f not in violacion['operaciones']]
    candidatos = list(violacion['parametros_candidatos'])
    for fuente in fuentes:
        candidatos += [dict(p, origen=fuente) for p in params.get(fuente, [])]
        for boceto in bocetos.get(fuente, []):
            candidatos += [dict(p, origen=boceto) for p in params.get(boceto, [])]
    usuarios = []
    nombres_usuario = {p.name for p in diseno.userParameters}  # [FUSION]
    for candidato in candidatos:
        for nombre in candidato.get('depende_de', []):
            if nombre in nombres_usuario and nombre not in usuarios:
                usuarios.append(nombre)
    return {'operaciones': violacion['operaciones'], 'operaciones_copiadas': fuentes,
            'cotas': list(dict.fromkeys(c['nombre'] for c in candidatos)),
            'parametros_de_modelo': len(candidatos), 'parametros_de_usuario': usuarios}


def operaciones_copiadas(diseno, nombres):
    """Operaciones que copia cada patrón o simetría de la lista. La API solo
    deja leer sus entradas con el marcador del historial justo antes."""
    historial = diseno.timeline
    marcador = historial.markerPosition
    fuentes = []
    for _, item, entidad in entidades_del_historial(diseno):
        if item.name not in nombres:
            continue
        tipo = tipo_corto(entidad) or ''
        if 'Pattern' not in tipo and 'Mirror' not in tipo:
            continue
        try:
            item.rollTo(True)                                  # [FUSION] TimelineObject.rollTo
            for elemento in entidad.inputEntities:             # [FUSION] operaciones que copia el patrón
                operacion = adsk.fusion.Feature.cast(elemento)
                if operacion and operacion.name not in fuentes:
                    fuentes.append(operacion.name)
        except Exception:
            pass
        finally:
            historial.markerPosition = marcador
    return fuentes


def rastrear_por_sensibilidad(diseno, medir, violacion, relativo=0.01):
    """Mueve cada parámetro de usuario un 1 %, recalcula y mira cuánto cambia
    el valor medido de la violación. No usa caras ni historial: sirve también
    para violaciones globales (largo, volumen) que no tienen caras propias."""
    filas = []
    for p in diseno.userParameters:
        expresion, valor = p.expression, p.value
        referencia = valor if abs(valor) > 1e-9 else 0.1
        fila = {'parametro': p.name, 'expresion': expresion, 'efecto': 'nada', 'cambio': None}
        inicio = time.perf_counter()
        try:
            # Si con un 1 % la violación desaparece (la pared deja de existir o
            # ya quedó corregida) no hay pendiente: se prueba hacia el otro
            # lado y luego con pasos diez y cien veces más chicos.
            medido = False
            for fraccion in (relativo, relativo / 10.0, relativo / 100.0):
                for signo in (1.0, -1.0):
                    delta = signo * fraccion * referencia
                    try:
                        p.value = valor + delta                # Fusion recalcula el modelo
                        gemela = buscar_gemela(medir(), violacion)  # [CALCULO] se vuelve a medir
                    except Exception as error:
                        fila['efecto'] = 'excepción: ' + str(error).splitlines()[0]
                        continue
                    if gemela is None:
                        fila['efecto'] = 'desaparece'
                        continue
                    cambio = gemela['medido'] - violacion['medido']
                    fila['delta_interno'] = delta
                    fila['cambio'] = cambio
                    fila['por_1pct'] = round(cambio / (signo * fraccion) * relativo, 6)
                    fila['efecto'] = 'mueve' if abs(cambio) > 1e-9 else 'nada'
                    medido = True
                    break
                if medido:
                    break
        finally:
            p.expression = expresion
        fila['ms'] = round((time.perf_counter() - inicio) * 1000.0, 1)
        filas.append(fila)
    orden = {'mueve': 0, 'desaparece': 1}
    filas.sort(key=lambda f: (orden.get(f['efecto'], 2), -abs(f.get('por_1pct') or 0)))
    return filas


def sugerir_correccion(diseno, medir, violacion, fila, previas):
    """Con la sensibilidad del parámetro mejor rankeado, estima el valor que
    lleva la medida al umbral, lo aplica, vuelve a medir y lo revierte."""
    if violacion.get('sentido') not in ('min', 'max') or violacion.get('umbral') is None:
        return None
    if fila.get('efecto') != 'mueve' or not fila.get('cambio'):
        return None
    p = diseno.allParameters.itemByName(fila['parametro'])   # de usuario o una cota del modelo
    expresion, x0, m0 = p.expression, p.value, violacion['medido']  # expresión y valor [FUSION]
    objetivo = violacion['umbral'] * (1.05 if violacion['sentido'] == 'min' else 0.95)  # [REGLA] umbral + 5 %
    pendiente = fila['cambio'] / fila['delta_interno']              # [CALCULO]
    resultado = {'parametro': p.name, 'de': expresion, 'iteraciones': 0, 'resuelve': False}
    try:
        x = x0
        for _ in range(3):
            x1 = x + (objetivo - m0) / pendiente
            p.value = x1
            resultado['iteraciones'] += 1
            despues = medir()
            gemela = buscar_gemela(despues, violacion)
            resultado['a'] = diseno.unitsManager.formatInternalValue(x1, p.unit, True)
            if gemela is None:
                resultado['resuelve'] = True
                reales = [v for v in despues if v['nivel'] != 'info']
                # Nueva = no existía antes de corregir; restante = ya estaba y sigue.
                nuevas = [v for v in reales if buscar_gemela(previas, v) is None]
                resultado['violaciones_nuevas'] = ['{} ({})'.format(v['regla'], v['medido'])
                                                   for v in nuevas if v['nivel'] == 'violacion']
                resultado['avisos_nuevos'] = ['{} ({})'.format(v['regla'], v['medido'])
                                              for v in nuevas if v['nivel'] == 'aviso']
                resultado['violaciones_restantes'] = sorted({v['regla'] for v in reales
                                                             if buscar_gemela(previas, v) is not None})
                resultado['avisos_de_fusion'] = aviso_de_fusion(diseno)
                break
            m1 = gemela['medido']
            if abs(m1 - m0) < 1e-9 or abs(x1 - x) < 1e-12:
                break
            pendiente = (m1 - m0) / (x1 - x)  # secante
            x, m0 = x1, m1
    except Exception as error:
        resultado['error'] = str(error).splitlines()[0]
    finally:
        p.expression = expresion
    return resultado
