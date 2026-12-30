"""Utilidades compartidas por las demos. Se ejecuta DENTRO de Fusion 360.

puente.py carga este archivo antes de cada demo, en el mismo espacio de
nombres, así que las demos usan estas funciones directamente.

Unidades: la API trabaja en cm; todo lo que se reporta aquí sale en mm.

Origen de cada dato. Los comentarios llevan una de estas marcas, sin tilde
para poder buscarlas con grep:

  [FUSION]   El valor sale tal cual de una propiedad o un método de la API de
             Fusion. Pasar de cm a mm, contar elementos de una colección de
             la API o traducir un enum a texto no cambia la marca.
  [CALCULO]  El valor lo calculamos nosotros combinando datos de Fusion:
             agrupar, proyectar, comparar geometría, elegir el mínimo, o
             contar con un criterio propio.
  [REGLA]    Se compara una medición con un umbral y se emite una violación
             o una alerta. Es el motor de reglas, no un dato.

Cuando una llamada de la API se usa como instrumento (por ejemplo
measureMinimumDistance entre dos caras que elegimos nosotros), la línea de la
llamada lleva [FUSION] y la lógica que decide qué medir o con qué resultado
quedarse lleva [CALCULO].
"""
import contextlib
import fractions
import math
import re
import time
import traceback

import adsk.core
import adsk.fusion

APP = adsk.core.Application.get()
UI = APP.userInterface

P = adsk.core.Point3D.create
V = adsk.core.Vector3D.create
VAL = adsk.core.ValueInput.createByString

# [REGLA] Umbrales de ejemplo. Son marcadores de posición hasta tener el
# catálogo de reglas con sus fuentes; todos se pueden cambiar desde ARGS.
CFG_DEFECTO = {
    'eje': [0, 0, 1],            # dirección de la pieza hacia la herramienta
    'radio_herr_mm': 3.0,        # fresa de 6 mm
    'relacion_max': 4.0,         # profundidad / ancho de una cavidad
    'relacion_agujero_max': 4.0, # profundidad / diámetro de un agujero
    'pared_min_mm': 0.8,
    'interes_mm': 1.0,           # solo se miden separaciones menores que esto
    'angulo_filo_grados': 30.0,  # material más agudo que esto es un filo
    'detalle_min_mm': 0.01,      # aristas más cortas que esto son sospechosas
}


# ---------------------------------------------------------------- básicos

def seguro(fn, defecto=None):
    """Llama fn() y devuelve defecto si la API lanza una excepción."""
    try:
        return fn()
    except Exception:
        return defecto


def nombres_enum(clase, sufijo):
    return {getattr(clase, n): n[:-len(sufijo)] for n in dir(clase) if n.endswith(sufijo)}


# [FUSION] Nombres de los enums de la API (0 -> 'Healthy', 1 -> 'Cut'...).
SALUD = nombres_enum(adsk.fusion.FeatureHealthStates, 'FeatureHealthState')
OPERACION = nombres_enum(adsk.fusion.FeatureOperations, 'FeatureOperation')
SUPERFICIE = nombres_enum(adsk.core.SurfaceTypes, 'SurfaceType')


def mm(cm, decimales=4):
    return None if cm is None else round(cm * 10.0, decimales)


def punto_mm(p):
    return [mm(p.x, 3), mm(p.y, 3), mm(p.z, 3)]


def tipo_corto(obj):
    # [FUSION] objectType, p. ej. 'adsk::fusion::ExtrudeFeature' -> 'ExtrudeFeature'.
    return obj.objectType.split('::')[-1] if obj else None


def diseno_activo():
    doc = APP.activeDocument
    producto = doc.products.itemByProductType('DesignProductType') if doc else None
    diseno = adsk.fusion.Design.cast(producto)
    if not diseno:
        raise RuntimeError('No hay un diseño activo en Fusion.')
    return diseno


def cuerpo_principal(diseno):
    """Primer cuerpo sólido del componente raíz (las demos usan un solo cuerpo)."""
    for cuerpo in diseno.rootComponent.bRepBodies:
        if cuerpo.isSolid:  # [FUSION]
            return cuerpo
    return None


class Crono:
    """Acumula milisegundos por etapa: with crono.medir('nombre'): ..."""

    def __init__(self):
        self.ms = {}

    @contextlib.contextmanager
    def medir(self, nombre):
        inicio = time.perf_counter()
        try:
            yield
        finally:
            transcurrido = (time.perf_counter() - inicio) * 1000.0
            self.ms[nombre] = round(self.ms.get(nombre, 0.0) + transcurrido, 3)


def cfg_desde_args(args):
    cfg = dict(CFG_DEFECTO)
    for clave in cfg:
        if clave in (args or {}):
            cfg[clave] = args[clave]
    return cfg


# -------------------------------------------------------------- historial

def items_del_historial(diseno):
    """[(índice, item)] con lo que hay dentro de los grupos. Un grupo cerrado es
    un solo elemento del historial, sin entidad: sus operaciones no se verían."""
    historial = diseno.timeline
    items = []
    for i in range(historial.count):
        item = historial.item(i)
        if seguro(lambda: item.isGroup, False):               # [FUSION]
            items += [item.item(k) for k in range(item.count)]  # [FUSION] TimelineGroup
        else:
            items.append(item)
    return list(enumerate(items))


@contextlib.contextmanager
def grupos_abiertos(diseno):
    """Para mover el marcador: con un grupo cerrado, salta de una vez todo lo
    que tiene dentro. Leer la posición y devolverla, siempre aquí dentro."""
    cerrados = [g for g in diseno.timeline.timelineGroups if g.isCollapsed]  # [FUSION]
    for grupo in cerrados:
        grupo.isCollapsed = False
    try:
        yield
    finally:
        for grupo in cerrados:
            grupo.isCollapsed = True


def recorrer_historial(diseno):
    """Una fila por elemento del historial con lo que la API deja leer."""
    filas = []
    for i, item in items_del_historial(diseno):
        entidad = seguro(lambda: item.entity)                 # [FUSION] TimelineObject.entity
        filas.append({
            'indice': i,                                              # [FUSION] posición en el historial
            'nombre': seguro(lambda: item.name),                      # [FUSION]
            'tipo': tipo_corto(entidad),                              # [FUSION]
            'tiene_entidad_api': entidad is not None,                 # [FUSION] null = sin API pública
            'salud': SALUD.get(seguro(lambda: item.healthState)),     # [FUSION] healthState
            'mensaje': seguro(lambda: item.errorOrWarningMessage) or None,  # [FUSION] tal cual, con HTML
            'suprimido': seguro(lambda: item.isSuppressed),           # [FUSION]
            'revertido': seguro(lambda: item.isRolledBack),           # [FUSION]
        })
    return filas


def resumen_salud(filas):
    # [CALCULO] Conteo de operaciones por estado de salud.
    conteo = {}
    for fila in filas:
        conteo[fila['salud']] = conteo.get(fila['salud'], 0) + 1
    return conteo


def entidades_del_historial(diseno):
    """[(indice, item, entidad)] de los elementos calculados (no revertidos)."""
    salida = []
    for i, item in items_del_historial(diseno):
        if seguro(lambda: item.isRolledBack, False):  # [FUSION]
            continue
        entidad = seguro(lambda: item.entity)         # [FUSION]
        if entidad is not None:
            salida.append((i, item, entidad))
    return salida


def hace_cuerpos_aparte(entidad, nacen):
    """¿La operación que creó estos cuerpos los quería aparte? Sí, si es un
    «Nuevo cuerpo» o si copió cuerpos. No, si es un corte, una unión o su copia."""
    tipo = tipo_corto(entidad)
    if tipo == 'MirrorFeature':
        # [CALCULO] No dice qué copió. Si dejó caras en un cuerpo que ya estaba, copió un corte.
        return all(c.body in nacen for c in entidad.faces)                               # [FUSION]
    if tipo.endswith('PatternFeature'):
        return entidad.patternEntityType == adsk.fusion.PatternEntityTypes.BodiesPatternType  # [FUSION]
    return seguro(lambda: entidad.operation) == adsk.fusion.FeatureOperations.NewBodyFeatureOperation


def falta_unir(diseno, cuerpos):
    """True si todos los cuerpos se hicieron aparte a propósito: quizá solo
    falta unirlos. Si no, un corte partió la pieza o una unión no llegó a tocar."""
    # [CALCULO] Lo creó la primera operación que lo lista en Feature.bodies [FUSION].
    faltan = list(cuerpos)
    for _, _, entidad in entidades_del_historial(diseno):
        suyos = seguro(lambda: list(entidad.bodies), [])
        nacen = [c for c in faltan if c in suyos]
        if nacen and not hace_cuerpos_aparte(entidad, nacen):
            return False
        faltan = [c for c in faltan if c not in nacen]
    return not faltan


def caras_de_terminacion(diseno):
    """(tempId de las caras que hicieron los redondeos y chaflanes, si alguno falló)."""
    caras, fallo = set(), False
    estados = adsk.fusion.FeatureHealthStates
    for _, item, entidad in entidades_del_historial(diseno):
        if tipo_corto(entidad) in ('FilletFeature', 'ChamferFeature'):
            caras.update(seguro(lambda: [c.tempId for c in entidad.faces], []))               # [FUSION]
            fallo = fallo or item.healthState in (estados.WarningFeatureHealthState,          # [FUSION]
                                                  estados.ErrorFeatureHealthState)
    return caras, fallo


# ----------------------------------------------------------- trazabilidad

def origen_de_caras(diseno):
    """La API solo da operación -> caras (Feature.faces). Aquí se invierte:
    devuelve (origen, por_operacion) con
      origen[tempId de cara] = [nombres de operaciones que la reportan]
      por_operacion[nombre]  = cantidad de caras que reporta
    El tempId solo vale mientras el cuerpo no cambie."""
    # [CALCULO] El mapa cara -> operación no existe en la API: se construye
    # invirtiendo Feature.faces, que sí es [FUSION].
    origen = {}
    por_operacion = {}
    for _, item, entidad in entidades_del_historial(diseno):
        if not adsk.fusion.Feature.cast(entidad):
            continue
        caras = seguro(lambda: [c.tempId for c in entidad.faces], None)  # [FUSION] Feature.faces, BRepFace.tempId
        if caras is None:
            por_operacion[item.name] = None  # la API no pudo listar sus caras
            continue
        por_operacion[item.name] = len(caras)
        for cid in caras:
            lista = origen.setdefault(cid, [])
            if item.name not in lista:
                lista.append(item.name)
    return origen, por_operacion


def nombre_creador(obj):
    """Nombre legible del objeto que creó un parámetro de modelo."""
    if obj is None:
        return None
    nombre = seguro(lambda: obj.name)            # [FUSION]
    if nombre:
        return nombre
    boceto = seguro(lambda: obj.parentSketch)    # [FUSION] cotas de boceto
    if boceto:
        return boceto.name
    return tipo_corto(obj)


def info_parametro(diseno, p):
    unidades = diseno.unitsManager
    return {
        'nombre': p.name,                                                    # [FUSION]
        'rol': seguro(lambda: adsk.fusion.ModelParameter.cast(p).role),      # [FUSION] 'Radius', 'AlongDistance'...
        'expresion': p.expression,                                           # [FUSION]
        'valor': seguro(lambda: unidades.formatInternalValue(p.value, p.unit, True), str(p.value)),  # [FUSION]
        'depende_de': seguro(lambda: [q.name for q in p.dependencyParameters], []),  # [FUSION]
    }


def parametros_por_origen(diseno):
    """nombre de operación o boceto -> parámetros de modelo que creó."""
    # [CALCULO] Agrupación por creador; cada parámetro y su createdBy son [FUSION].
    resultado = {}
    for p in diseno.allParameters:
        modelo = adsk.fusion.ModelParameter.cast(p)
        if not modelo:
            continue
        creador = nombre_creador(seguro(lambda: modelo.createdBy))  # [FUSION] ModelParameter.createdBy
        resultado.setdefault(creador, []).append(info_parametro(diseno, modelo))
    return resultado


def bocetos_de(entidad):
    """Bocetos que usa una operación, para los tipos donde la API lo expone
    (Extrude, Revolve...: propiedad profile)."""
    # [FUSION] Cada lectura (profile, holePositionDefinition, parentSketch) es
    # de la API; saber dónde mirar según el tipo de operación es conocimiento nuestro.
    elementos = []
    perfil = seguro(lambda: entidad.profile)  # [FUSION]
    if perfil is not None:
        coleccion = adsk.core.ObjectCollection.cast(perfil)
        elementos += list(coleccion) if coleccion else [perfil]
    # Agujeros colocados con un punto de boceto: cada tipo de operación guarda
    # sus entradas en un sitio distinto y hay que conocerlo.
    posicion = seguro(lambda: entidad.holePositionDefinition)  # [FUSION]
    if posicion is not None:
        punto = seguro(lambda: posicion.sketchPoint)            # [FUSION]
        if punto is not None:
            elementos.append(punto)
        elementos += seguro(lambda: list(posicion.sketchPoints), [])  # [FUSION]
    nombres = []
    for elemento in elementos:
        boceto = seguro(lambda: elemento.parentSketch)          # [FUSION]
        if boceto and boceto.name not in nombres:
            nombres.append(boceto.name)
    return nombres


def bocetos_por_operacion(diseno):
    return {item.name: bocetos_de(entidad)
            for _, item, entidad in entidades_del_historial(diseno)
            if adsk.fusion.Feature.cast(entidad)}


def trazar(violaciones, origen, params, bocetos):
    """Completa cada violación con operaciones de origen y parámetros candidatos."""
    # [CALCULO] Cruce de los mapas anteriores: caras -> operaciones -> parámetros.
    for v in violaciones:
        # La rosca de un taladro no figura en sus caras ni en el historial: se sabe por la violación.
        operaciones = [v['operacion']] if v.get('operacion') in params else []
        for cid in v.get('caras', []):
            for nombre in origen.get(cid, []):
                if nombre not in operaciones:
                    operaciones.append(nombre)
        candidatos = []
        for op in operaciones:
            for p in params.get(op, []):
                candidatos.append(dict(p, origen=op))
            for boceto in bocetos.get(op, []):
                for p in params.get(boceto, []):
                    candidatos.append(dict(p, origen=boceto))
        v['operaciones'] = operaciones
        v['parametros_candidatos'] = candidatos
    return violaciones


# ------------------------------------------------------- geometría básica

def vector_unitario(xyz):
    v = V(float(xyz[0]), float(xyz[1]), float(xyz[2]))
    v.normalize()
    return v


def indice_eje(arriba):
    """0, 1 o 2 si 'arriba' coincide con X, Y o Z; None si es oblicuo."""
    componentes = [abs(arriba.x), abs(arriba.y), abs(arriba.z)]
    k = componentes.index(max(componentes))
    return k if componentes[k] > 0.999 else None


def extension_caja(caja):
    # [CALCULO] Largo, ancho y alto de una caja envolvente de la API.
    return [caja.maxPoint.x - caja.minPoint.x,
            caja.maxPoint.y - caja.minPoint.y,
            caja.maxPoint.z - caja.minPoint.z]


def normal_de_cara(cara, punto=None):
    """Normal hacia afuera del sólido en un punto de la cara."""
    punto = punto or cara.pointOnFace                      # [FUSION]
    ok, normal = cara.evaluator.getNormalAtPoint(punto)    # [FUSION] SurfaceEvaluator.getNormalAtPoint
    return normal if ok else None


def info_cilindro(cara, arriba):
    """Datos de una cara cilíndrica, o None si la cara no es un cilindro."""
    cilindro = adsk.core.Cylinder.cast(cara.geometry)  # [FUSION] tipo de superficie
    if not cilindro:
        return None
    eje = cilindro.axis.copy()                          # [FUSION] eje del cilindro
    eje.normalize()
    punto = cara.pointOnFace                            # [FUSION]
    normal = normal_de_cara(cara, punto)                # [FUSION]
    hacia_punto = cilindro.origin.vectorTo(punto)
    axial = hacia_punto.dotProduct(eje)
    radial = V(hacia_punto.x - eje.x * axial, hacia_punto.y - eje.y * axial,
               hacia_punto.z - eje.z * axial)
    # [CALCULO] Altura: extensión de la caja de la cara proyectada sobre el eje.
    ext = extension_caja(cara.boundingBox)              # boundingBox es [FUSION]
    altura = abs(ext[0] * eje.x) + abs(ext[1] * eje.y) + abs(ext[2] * eje.z)
    # [CALCULO] Fracción de vuelta: área real / área de un cilindro completo.
    # Cerca de 1 es un agujero; menos, un redondeo. Usa BRepFace.area [FUSION].
    fraccion = None
    if altura > 1e-9 and cilindro.radius > 1e-9:
        fraccion = cara.area / (2.0 * math.pi * cilindro.radius * altura)
    # [CALCULO] Centro del eje proyectado sobre el plano perpendicular (para agrupar).
    origen = cilindro.origin
    t = origen.asVector().dotProduct(eje)
    centro = (round(origen.x - eje.x * t, 5), round(origen.y - eje.y * t, 5),
              round(origen.z - eje.z * t, 5))
    return {
        'radio': cilindro.radius,                                    # [FUSION] Cylinder.radius
        'altura': altura,                                            # [CALCULO]
        'fraccion': fraccion,                                        # [CALCULO]
        'paralelo_a_herramienta': eje.isParallelTo(arriba),          # [CALCULO]
        'concava': (normal.dotProduct(radial) < 0) if normal else None,  # [CALCULO] normal hacia el eje = hueco
        'centro': centro,                                            # [CALCULO]
    }


# ------------------------------------------------ comprobaciones de fresado
# Cada función devuelve (violaciones, datos). Una violación es un dict con:
#   regla, medido, umbral, unidad, ubicacion_mm, caras (tempIds), detalle

def revisar_esquinas_vivas(cuerpo, arriba, cfg):
    """Aristas cóncavas rectas paralelas a la herramienta: esquina interna
    de radio 0, imposible con una fresa cilíndrica."""
    violaciones = []
    datos = {'concavas': 0, 'paralelas': 0, 'perpendiculares': 0, 'otras': 0}
    for arista in cuerpo.concaveEdges:                       # [FUSION] BRepBody.concaveEdges
        datos['concavas'] += 1
        linea = adsk.core.Line3D.cast(arista.geometry)       # [FUSION] tipo de curva
        if not linea:
            datos['otras'] += 1
            continue
        # [CALCULO] Dirección de la arista respecto de la herramienta.
        direccion = linea.startPoint.vectorTo(linea.endPoint)
        if direccion.length < 1e-9:
            datos['otras'] += 1
        elif direccion.isParallelTo(arriba):
            datos['paralelas'] += 1
            violaciones.append({                             # [REGLA]
                'regla': 'radio_interno_minimo',
                'detalle': 'esquina interna viva (sin radio)',
                'medido': 0.0, 'umbral': cfg['radio_herr_mm'], 'unidad': 'mm',
                'ubicacion_mm': punto_mm(arista.pointOnEdge),
                'caras': [c.tempId for c in arista.faces],
                'arista': arista.tempId,
            })
        elif direccion.isPerpendicularTo(arriba):
            datos['perpendiculares'] += 1  # unión pared-suelo: válida con fresa plana
        else:
            datos['otras'] += 1
    return violaciones, datos


def umbrales_de_radio(fondo_mm, cfg):
    """(límite, recomendado) del radio interno para una cavidad de ese fondo.
    El límite sale de la herramienta y del fondo; el recomendado, de un fondo
    más holgado y de no usar una fresa casi igual al radio. Sin las claves
    nuevas hay un solo nivel, como en las demos 05 y 06."""
    # [REGLA]
    holgado = fondo_mm * cfg.get('radio_por_profundidad', 0.0)
    limite = max(cfg['radio_herr_mm'], fondo_mm * cfg['radio_por_profundidad_limite']
                 if 'radio_por_profundidad_limite' in cfg else holgado)
    if 'fresa_por_radio_max' in cfg:
        holgado = max(holgado, 2.0 * cfg['radio_herr_mm'] / cfg['fresa_por_radio_max'])
    return limite, holgado


def revisar_cilindros(cuerpo, arriba, cfg):
    """Radios internos (redondeos cóncavos) y agujeros (cilindros cóncavos
    completos) con eje paralelo a la herramienta."""
    violaciones = []
    grupos = {}
    datos = {'cilindros': 0, 'concavos_paralelos': 0, 'redondeos_internos': [], 'agujeros': []}
    for cara in cuerpo.faces:
        info = info_cilindro(cara, arriba)
        if not info:
            continue
        datos['cilindros'] += 1
        if not (info['concava'] and info['paralelo_a_herramienta']):
            continue
        datos['concavos_paralelos'] += 1
        # [CALCULO] Un agujero puede venir partido en varias caras: se juntan
        # las que comparten eje y radio.
        clave = (info['centro'], round(info['radio'], 5))
        grupos.setdefault(clave, []).append((cara, info))

    for (_, radio), miembros in grupos.items():
        fraccion = sum(i['fraccion'] or 0 for _, i in miembros)   # [CALCULO]
        altura = max(i['altura'] for _, i in miembros)            # [CALCULO]
        caras = [c.tempId for c, _ in miembros]
        ubicacion = punto_mm(miembros[0][0].pointOnFace)
        if fraccion >= 0.95:  # [CALCULO] vuelta completa: agujero
            relacion = altura / (2.0 * radio)                     # [CALCULO]
            datos['agujeros'].append({'diametro_mm': mm(2 * radio), 'profundidad_mm': mm(altura),
                                      'relacion': round(relacion, 2)})
            # [REGLA] Con 'relacion_agujero_limite' hay dos niveles: aviso y violación.
            limite = cfg.get('relacion_agujero_limite', cfg['relacion_agujero_max'])
            if relacion > cfg['relacion_agujero_max']:
                duro = relacion > limite
                violaciones.append({
                    'regla': 'relacion_agujero' if duro else 'relacion_agujero_recomendada',
                    'nivel': 'violacion' if duro else 'aviso',
                    'detalle': 'agujero D{} x {} mm'.format(mm(2 * radio), mm(altura)),
                    'medido': round(relacion, 2), 'umbral': limite if duro else cfg['relacion_agujero_max'],
                    'unidad': 'prof/diam', 'ubicacion_mm': ubicacion, 'caras': caras,
                })
        else:  # [CALCULO] arco parcial: redondeo de esquina interna
            datos['redondeos_internos'].append({'radio_mm': mm(radio), 'fraccion': round(fraccion, 3)})
            limite, recomendado = umbrales_de_radio(mm(altura), cfg)
            if mm(radio) < max(limite, recomendado) - 1e-6:      # [REGLA]
                duro = mm(radio) < limite - 1e-6
                violaciones.append({
                    'regla': 'radio_interno_minimo' if duro else 'radio_interno_recomendado',
                    'nivel': 'violacion' if duro else 'aviso',
                    'detalle': 'redondeo interno menor que el ' + ('mínimo' if duro else 'recomendado'),
                    'medido': mm(radio), 'umbral': round(limite if duro else recomendado, 3), 'unidad': 'mm',
                    'ubicacion_mm': ubicacion, 'caras': caras,
                })
    return violaciones, datos


def revisar_cavidades_por_operacion(diseno, arriba, cfg, cuerpo=None):
    """Relación de aspecto usando el árbol de operaciones: cada extrusión de
    corte ya ES una cavidad, no hay que reconocerla sobre la B-Rep. Con
    'cuerpo', mide solo lo que cada corte dejó en él."""
    violaciones = []
    cavidades = []
    k = indice_eje(arriba)
    corte = adsk.fusion.FeatureOperations.CutFeatureOperation
    for _, item, entidad in entidades_del_historial(diseno):
        extrusion = adsk.fusion.ExtrudeFeature.cast(entidad)
        if not extrusion or seguro(lambda: extrusion.operation) != corte:  # [FUSION] ExtrudeFeature.operation
            continue
        laterales = seguro(lambda: list(extrusion.sideFaces), [])          # [FUSION] ExtrudeFeature.sideFaces
        if not laterales:
            cavidades.append({'operacion': item.name, 'nota': 'sin caras laterales legibles'})
            continue
        if cuerpo:
            laterales = [c for c in laterales if c.body == cuerpo]          # [FUSION] BRepFace.body
            if not laterales:
                cavidades.append({'operacion': item.name, 'nota': 'está en otro cuerpo'})
                continue
        # [CALCULO] Caja que envuelve las paredes del corte.
        caja = laterales[0].boundingBox.copy()
        for cara in laterales[1:]:
            caja.combine(cara.boundingBox)
        ext = extension_caja(caja)
        # [CALCULO] Dirección del corte: normal de una cara plana de fondo, si existe.
        fondo = seguro(lambda: [c for c in extrusion.endFaces], [])         # [FUSION] ExtrudeFeature.endFaces
        normal_fondo = None
        for cara in fondo:
            if adsk.core.Plane.cast(cara.geometry):
                normal_fondo = normal_de_cara(cara)
                break
        fila = {'operacion': item.name, 'caras': [c.tempId for c in laterales]}
        if k is None:
            fila['nota'] = 'eje de herramienta oblicuo: no implementado en la demo'
        elif normal_fondo is not None and not normal_fondo.isParallelTo(arriba):
            fila['nota'] = 'corte lateral: no entra por el eje de herramienta'
            fila['lateral'] = True
        else:
            profundidad = ext[k]                                            # [CALCULO]
            ancho = min(ext[i] for i in range(3) if i != k)                 # [CALCULO]
            relacion = profundidad / ancho if ancho > 1e-9 else None        # [CALCULO]
            fila.update({'profundidad_mm': mm(profundidad), 'ancho_mm': mm(ancho),
                         'relacion': round(relacion, 2) if relacion else None})
            if relacion and relacion > cfg['relacion_max']:                # [REGLA]
                violaciones.append({
                    'regla': 'relacion_aspecto_cavidad', 'nivel': cfg.get('relacion_nivel', 'violacion'),
                    'detalle': 'cavidad {} x {} mm (prof x ancho)'.format(mm(profundidad), mm(ancho)),
                    'medido': round(relacion, 2), 'umbral': cfg['relacion_max'],
                    'unidad': 'prof/ancho', 'ubicacion_mm': punto_mm(laterales[0].pointOnFace),
                    'caras': fila['caras'],
                })
        cavidades.append(fila)
    return violaciones, {'cavidades': cavidades}


def paredes_verticales(cuerpo, arriba):
    """Paredes paralelas a la herramienta: su espesor y el alto que comparten sus dos caras.
    separacion_minima solo da la más delgada; para la esbeltez hacen falta todas."""
    # [CALCULO] Con la normal, los vértices y pointContainment [FUSION]. Solo caras planas.
    def tupla(p):
        return (p.x, p.y, p.z)

    def escalar(a, b):
        return sum(x * y for x, y in zip(a, b))

    def rango(puntos, eje):
        valores = [escalar(p, eje) for p in puntos]
        return min(valores), max(valores)

    u = tupla(arriba)
    planas = []
    for cara in cuerpo.faces:
        if not adsk.core.Plane.cast(cara.geometry):                # [FUSION]
            continue
        normal = normal_de_cara(cara)
        puntos = [tupla(v.geometry) for v in cara.vertices]        # [FUSION]
        if normal and puntos and abs(escalar(tupla(normal), u)) <= 1e-3:
            planas.append((cara, tupla(normal), puntos))
    paredes, vistas = [], set()
    for i, (cara, n, de_a) in enumerate(planas):
        t = (u[1] * n[2] - u[2] * n[1], u[2] * n[0] - u[0] * n[2], u[0] * n[1] - u[1] * n[0])
        alto_a, ancho_a, plano = rango(de_a, u), rango(de_a, t), escalar(de_a[0], n)
        mejor = None   # la cara enfrentada más cercana por detrás: entre las dos hay material
        for j, (_, m, de_b) in enumerate(planas):
            espesor = plano - escalar(de_b[0], n)
            if escalar(n, m) > -0.999 or espesor <= 1e-6 or (mejor and espesor >= mejor[0]):
                continue
            alto_b, ancho_b = rango(de_b, u), rango(de_b, t)
            alto = (max(alto_a[0], alto_b[0]), min(alto_a[1], alto_b[1]))
            ancho = (max(ancho_a[0], ancho_b[0]), min(ancho_a[1], ancho_b[1]))
            if alto[1] - alto[0] > 1e-6 and ancho[1] - ancho[0] > 1e-6:
                mejor = (espesor, j, alto, ancho)
        if not mejor or frozenset((i, mejor[1])) in vistas:
            continue
        espesor, j, alto, ancho = mejor
        vistas.add(frozenset((i, j)))
        medio = [n[k] * (plano - espesor / 2) + u[k] * sum(alto) / 2 + t[k] * sum(ancho) / 2 for k in range(3)]
        dentro = adsk.fusion.PointContainment.PointInsidePointContainment
        if cuerpo.pointContainment(P(*medio)) != dentro:           # [FUSION] no es una pared: hay aire
            continue
        paredes.append({'altura_mm': mm(alto[1] - alto[0]), 'espesor_mm': mm(espesor),
                        'caras': [cara.tempId, planas[j][0].tempId], 'donde': [mm(x) for x in medio]})
    return paredes


def diametro_nominal(datos):
    """Diámetro nominal en mm. majorDiameter no sirve: en un M6 interior es 6.147 mm. threadSize viene en
    mm o en pulgadas según el tipo; en las de tubo no es un diámetro, y ahí sí vale el mayor."""
    mayor = datos.majorDiameter * 10.0                             # [FUSION] ThreadInfo
    try:
        tamano = float(sum(fractions.Fraction(x) for x in datos.threadSize.split()))   # '6.0', '1 3/8'
    except ValueError:
        return mm(datos.majorDiameter)
    cercano = min((tamano, tamano * 25.4), key=lambda x: abs(x - mayor))
    return round(cercano if abs(cercano - mayor) <= 0.1 * mayor else mayor, 4)


def roscas(diseno, arriba):
    """Roscas interiores del componente raíz, también las de los taladros: diámetro nominal y largo."""
    filas = []
    for r in diseno.rootComponent.features.threadFeatures:         # [FUSION]
        if r.isSuppressed or seguro(lambda: r.timelineObject.isRolledBack, False) or not r.threadInfo.isInternal:
            continue
        # [FUSION] ThreadFeature.faces: inputCylindricalFaces obliga a retroceder el historial (demo 23).
        huecos = {}   # un hueco puede venir partido en varias caras: mismo eje
        for cara in r.faces:
            info = info_cilindro(cara, arriba)
            if info:
                huecos.setdefault(info['centro'], []).append((cara, info['altura']))
        for caras in huecos.values():
            alto = max(a for _, a in caras)
            largo = alto if r.isFullLength else min(alto, r.threadLength.value)
            filas.append({'operacion': r.name, 'diametro_mm': diametro_nominal(r.threadInfo), 'largo_mm': mm(largo),
                          'caras': [f.tempId for f, _ in caras], 'donde': punto_mm(caras[0][0].pointOnFace)})
        if not huecos:
            filas.append({'operacion': r.name, 'nota': 'sin cara cilíndrica que medir'})
    return filas


def lanzar_rayo(raiz, origen, direccion):
    """[(cara, distancia en cm)] ordenado de más cerca a más lejos."""
    # [FUSION] Component.findBRepUsingRay: caras que corta el rayo y dónde.
    puntos = adsk.core.ObjectCollection.create()
    caras = raiz.findBRepUsingRay(origen, direccion,
                                  adsk.fusion.BRepEntityTypes.BRepFaceEntityType,
                                  -1.0, True, puntos)
    return [(caras.item(i), origen.distanceTo(puntos.item(i))) for i in range(caras.count)]


def medir_accesibilidad(raiz, cuerpo, arriba, crono):
    """Caras que la herramienta no ve desde 'arriba' (un rayo por cara)."""
    # [CALCULO] La accesibilidad no la da la API: se decide lanzando un rayo
    # [FUSION] por cara hacia la herramienta y mirando si choca con algo.
    violaciones = []
    desplazamiento = 1e-3  # 0.01 mm: separa el origen del rayo de la propia cara
    mira_abajo, tapadas = [], []
    with crono.medir('accesibilidad_por_rayo'):
        for cara in cuerpo.faces:
            punto = cara.pointOnFace                    # [FUSION] un solo punto por cara
            normal = normal_de_cara(cara, punto)        # [FUSION]
            if not normal:
                continue
            if normal.dotProduct(arriba) < -1e-3:       # [CALCULO] la cara mira en contra
                mira_abajo.append(cara.tempId)
                continue
            origen = P(punto.x + (normal.x + arriba.x) * desplazamiento,
                       punto.y + (normal.y + arriba.y) * desplazamiento,
                       punto.z + (normal.z + arriba.z) * desplazamiento)
            golpes = [(c, d) for c, d in lanzar_rayo(raiz, origen, arriba)
                      if d > 1e-5 and c.tempId != cara.tempId]
            if golpes:
                tapadas.append(cara.tempId)
                violaciones.append({                    # [REGLA]
                    'regla': 'accesibilidad', 'detalle': 'cara tapada desde la herramienta',
                    'medido': mm(golpes[0][1]), 'umbral': None, 'unidad': 'mm hasta el obstáculo',
                    'ubicacion_mm': punto_mm(punto), 'caras': [cara.tempId],
                })
    return violaciones, {'caras_que_miran_abajo': len(mira_abajo), 'caras_tapadas': len(tapadas)}


def validez_basica(cuerpo):
    """La API no tiene un 'verificar cuerpo'; estos son los indicadores que sí da."""
    aristas = list(cuerpo.edges)
    return {
        'es_solido': cuerpo.isSolid,                                            # [FUSION]
        'bultos': cuerpo.lumps.count,                                           # [FUSION]
        'cascaras': cuerpo.shells.count,                                        # [FUSION]
        'cascaras_abiertas': sum(1 for s in cuerpo.shells if not s.isClosed),   # [FUSION] BRepShell.isClosed
        'vacios_internos': sum(1 for s in cuerpo.shells if s.isVoid),           # [FUSION] BRepShell.isVoid
        'volumen_mm3': round(cuerpo.volume * 1000.0, 3),                        # [FUSION]
        'caras': cuerpo.faces.count,                                            # [FUSION]
        'aristas': len(aristas),                                                # [FUSION]
        'aristas_degeneradas': sum(1 for a in aristas if a.isDegenerate),       # [FUSION] BRepEdge.isDegenerate
        'aristas_tolerantes': sum(1 for a in aristas if a.isTolerant),          # [FUSION] BRepEdge.isTolerant
        'aristas_menores_0.01mm': sum(1 for a in aristas if a.length < 0.001),  # [CALCULO] límite propio sobre length
        'caras_menores_0.01mm2': sum(1 for c in cuerpo.faces if c.area < 0.0001),  # [CALCULO] límite propio sobre area
    }


def revision_rapida(diseno, cuerpo, cfg):
    """Las comprobaciones baratas, pensadas para correr tras cada operación.
    Devuelve (violaciones, datos, tiempos_ms)."""
    arriba = vector_unitario(cfg['eje'])
    crono = Crono()
    violaciones = []
    datos = {}
    with crono.medir('esquinas_vivas'):
        v, datos['aristas'] = revisar_esquinas_vivas(cuerpo, arriba, cfg)
        violaciones += v
    with crono.medir('cilindros'):
        v, datos['cilindros'] = revisar_cilindros(cuerpo, arriba, cfg)
        violaciones += v
    with crono.medir('cavidades_por_operacion'):
        v, d = revisar_cavidades_por_operacion(diseno, arriba, cfg)
        datos.update(d)
        violaciones += v
    return violaciones, datos, crono.ms


def clave_violacion(v):
    """Identidad de una violación que sobrevive a un recálculo (los tempId no)."""
    u = v.get('ubicacion_mm') or [0, 0, 0]
    return '{}@{:.2f},{:.2f},{:.2f}'.format(v['regla'], u[0], u[1], u[2])


# ---------------------------------------------------- defectos silenciosos
# Indicadores de geometría degenerada que Fusion deja pasar como "sana".

def limpiar_mensaje(texto):
    """Los mensajes de Fusion llegan con HTML y sin separadores."""
    # [CALCULO] Solo formato: el contenido es el errorOrWarningMessage [FUSION].
    if not texto:
        return None
    return re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', texto)).strip()


def _distancia_entre_bordes(cara_a, cara_b):
    """Menor distancia entre las aristas de dos caras: (cm, punto, punto)."""
    def hueco(a, b):
        """Distancia entre las cajas de dos aristas: nunca supera la real."""
        total = 0.0
        for eje in ('x', 'y', 'z'):
            g = max(getattr(b.minPoint, eje) - getattr(a.maxPoint, eje),
                    getattr(a.minPoint, eje) - getattr(b.maxPoint, eje), 0.0)
            total += g * g
        return total ** 0.5

    aristas_b = [(e, e.boundingBox) for e in cara_b.edges]
    pares = []
    for a in cara_a.edges:
        caja = a.boundingBox                                        # [FUSION]
        pares.extend((hueco(caja, caja_b), len(pares) + k, a, b) for k, (b, caja_b) in enumerate(aristas_b))
    mejor = None
    for cota, _, a, b in sorted(pares, key=lambda p: p[:2]):
        if mejor and cota >= mejor[0]:
            break
        m = seguro(lambda: APP.measureManager.measureMinimumDistance(a, b))  # [FUSION]
        if m and (mejor is None or m.value < mejor[0]):
            mejor = (m.value, m.positionOne, m.positionTwo)
    return mejor


def distancia_entre_caras(cara_a, cara_b, medida):
    """Comprueba una medida de measureMinimumDistance entre dos caras y la
    corrige si hace falta. Devuelve (cm, punto en una cara, punto en la otra).

    Entre dos caras planas paralelas la API puede devolver la distancia entre
    los PLANOS infinitos, con puntos fuera de las caras: dos paredes separadas
    3 mm de lado y 0.4 mm en perpendicular miden 0.4."""
    # [CALCULO] Los puntos [FUSION] deben caer uno en cada cara.
    def en(cara, punto):
        return seguro(lambda: cara.isPointOnFace(punto, 1e-5), False)  # [FUSION]

    p1, p2 = medida.positionOne, medida.positionTwo                 # [FUSION]
    if (en(cara_a, p1) and en(cara_b, p2)) or (en(cara_a, p2) and en(cara_b, p1)):
        return medida.value, p1, p2
    plano_a = adsk.core.Plane.cast(cara_a.geometry)
    plano_b = adsk.core.Plane.cast(cara_b.geometry)
    if not plano_a or not plano_b or not plano_a.normal.isParallelTo(plano_b.normal):
        return medida.value, p1, p2  # el fallo solo se ha visto entre planos paralelos
    normal = plano_a.normal.copy()
    normal.normalize()
    salto = plano_a.origin.vectorTo(plano_b.origin).dotProduct(normal)
    # [CALCULO] Si algún punto de una cara, trasladado hasta el otro plano, cae
    # en la otra cara, las dos se solapan y la distancia entre planos es la real.
    for origen, destino, paso, invertido in ((cara_a, cara_b, salto, False), (cara_b, cara_a, -salto, True)):
        muestras = [v.geometry for v in origen.vertices] + [e.pointOnEdge for e in origen.edges]
        muestras.append(origen.pointOnFace)
        for p in muestras:
            q = P(p.x + normal.x * paso, p.y + normal.y * paso, p.z + normal.z * paso)
            if en(destino, q):
                return (abs(salto), q, p) if invertido else (abs(salto), p, q)
    # Sin solape (o solo cruzadas): la distancia real está entre los bordes.
    return _distancia_entre_bordes(cara_a, cara_b)


def separacion_minima(cuerpo, interes_cm):
    """Distancia mínima exacta entre caras NO adyacentes que estén a menos de
    'interes_cm'. Si entre ellas hay material es una pared; si hay aire, una
    rendija; si la distancia es 0, se tocan sin compartir arista. Los pares
    cuyas normales no están enfrentadas (menos de 120° entre sí), como las dos
    paredes a los lados de un redondeo o un chaflán, no son ni pared ni rendija.
    La excepción es un escalón menor que 'detalle_min_mm', que sí se informa.

    Los campos de arriba describen la menor separación. 'por_tipo' guarda
    además la menor de cada tipo, para que una rendija no oculte una pared
    delgada en otro lugar de la pieza (ni al revés)."""
    # [CALCULO] La API no tiene "espesor mínimo del cuerpo". Se mide la
    # distancia exacta [FUSION] entre cada par de caras que elegimos, nos
    # quedamos con la menor y decidimos si es pared o rendija.
    caras = list(cuerpo.faces)
    vecinos, cajas = [], []
    margen = interes_cm / 2.0
    for cara in caras:
        # [CALCULO] Adyacencia: dos caras son vecinas si comparten vértice o
        # arista (los vértices y aristas de cada cara son [FUSION]).
        ids = {('v', v.tempId) for v in cara.vertices}
        ids |= {('a', a.tempId) for a in cara.edges}
        vecinos.append(ids)
        caja = cara.boundingBox                                     # [FUSION]
        cajas.append(adsk.core.BoundingBox3D.create(
            P(caja.minPoint.x - margen, caja.minPoint.y - margen, caja.minPoint.z - margen),
            P(caja.maxPoint.x + margen, caja.maxPoint.y + margen, caja.maxPoint.z + margen)))
    medidor = APP.measureManager
    candidatos = []
    pares = 0
    for i in range(len(caras)):
        for j in range(i + 1, len(caras)):
            # [CALCULO] Descarta pares vecinos o demasiado lejos para importar.
            if vecinos[i] & vecinos[j] or not cajas[i].intersects(cajas[j]):
                continue
            pares += 1
            medida = seguro(lambda: medidor.measureMinimumDistance(caras[i], caras[j]))  # [FUSION]
            # La API nunca da de más: si ya supera el interés, no hay que comprobar.
            if medida is None or medida.value > interes_cm:
                continue
            real = distancia_entre_caras(caras[i], caras[j], medida)  # [CALCULO]
            if real and real[0] <= interes_cm:
                candidatos.append((real[0], real[1], real[2], i, j))
    if not candidatos:
        return {'pares_medidos': pares, 'valor_mm': None, 'por_tipo': {}}
    candidatos.sort(key=lambda c: c[0])

    def orientacion(candidato):
        """(suma, entre_normales). La suma de (normal · dirección hacia la otra
        cara) en ambas caras está cerca de -2 si están espalda con espalda (hay
        material entre ellas) y de +2 si se miran (hay aire). entre_normales es
        el producto de las dos normales: -1 si las caras están enfrentadas."""
        # [CALCULO] Con las normales [FUSION] de las dos caras.
        _, p1, p2, i, j = candidato
        # measureMinimumDistance no garantiza qué punto cae en qué cara.
        if not seguro(lambda: caras[i].isPointOnFace(p1, 1e-6), False):  # [FUSION]
            p1, p2 = p2, p1
        direccion = p1.vectorTo(p2)
        if direccion.length < 1e-9:
            return 0.0, None
        direccion.normalize()
        n1 = seguro(lambda: normal_de_cara(caras[i], p1))
        n2 = seguro(lambda: normal_de_cara(caras[j], p2))
        if not n1 or not n2:
            return 0.0, None
        return n1.dotProduct(direccion) - n2.dotProduct(direccion), n1.dotProduct(n2)

    def clasificar(candidato):
        """(fuerza de la orientación, resultado) de un par de caras."""
        distancia, p1, p2, i, j = candidato
        medio = P((p1.x + p2.x) / 2.0, (p1.y + p2.y) / 2.0, (p1.z + p2.z) / 2.0)
        valor, entre_normales = orientacion(candidato)
        # [CALCULO] Tipo de separación: contacto, pared (material) o rendija
        # (aire). 'esquina': caras no enfrentadas, no se informa.
        if distancia < 1e-7:
            tipo = 'contacto'
        elif (entre_normales is not None and entre_normales > 0.99
              and distancia < CFG_DEFECTO['detalle_min_mm'] / 10.0):
            # Dos caras que miran al mismo lado casi a la misma altura: un
            # saliente o rebaje microscópico. Sin esto, uno redondo (sin
            # aristas cortas) no lo vería ningún indicador.
            tipo = 'escalón'
        elif entre_normales is not None and entre_normales > -0.5 + 1e-6:
            tipo = 'esquina'
        elif valor < -0.5:
            tipo = 'pared'
        elif valor > 0.5:
            tipo = 'rendija'
        else:
            donde = cuerpo.pointContainment(medio)                     # [FUSION] BRepBody.pointContainment
            tipo = {adsk.fusion.PointContainment.PointInsidePointContainment: 'pared',
                    adsk.fusion.PointContainment.PointOutsidePointContainment: 'rendija'}.get(donde, 'separación')
        return abs(valor), {'valor_mm': mm(distancia, 5), 'tipo': tipo, 'ubicacion_mm': punto_mm(medio),
                            'caras': [caras[i].tempId, caras[j].tempId]}

    # [CALCULO] Recorre las distancias de menor a mayor. Varios pares pueden dar
    # la misma: entre los empatados gana el de caras más enfrentadas.
    primero, por_tipo = None, {}
    k = 0
    while k < len(candidatos) and not ('pared' in por_tipo and 'rendija' in por_tipo):
        fin = k + 1
        while fin < len(candidatos) and candidatos[fin][0] <= candidatos[k][0] + 1e-9:
            fin += 1
        grupo = sorted((clasificar(c) for c in candidatos[k:fin]), key=lambda x: -x[0])
        for _, resultado in grupo:
            if resultado['tipo'] == 'esquina':
                continue
            primero = primero or resultado
            por_tipo.setdefault(resultado['tipo'], resultado)
        k = fin
    if primero is None:
        return {'pares_medidos': pares, 'valor_mm': None, 'por_tipo': {}}
    return dict(primero, pares_medidos=pares, por_tipo=por_tipo)


def angulo_minimo(aristas):
    """Menor ángulo entre las dos caras de una arista, en grados. En aristas
    convexas es el ángulo de material (filo); en cóncavas, el de aire (rendija)."""
    # [CALCULO] El ángulo entre caras no lo da la API: se obtiene de las
    # normales [FUSION] de las dos caras en un punto de la arista [FUSION].
    minimo = None
    for arista in aristas:
        caras = arista.faces                                        # [FUSION]
        if caras.count != 2:
            continue
        punto = arista.pointOnEdge                                  # [FUSION] un solo punto por arista
        n1 = seguro(lambda: normal_de_cara(caras.item(0), punto))
        n2 = seguro(lambda: normal_de_cara(caras.item(1), punto))
        if not n1 or not n2:
            continue
        angulo = math.degrees(math.pi - n1.angleTo(n2))             # [CALCULO]
        if minimo is None or angulo < minimo[0]:
            minimo = (angulo, punto)
    return {'grados': round(minimo[0], 2), 'ubicacion_mm': punto_mm(minimo[1])} if minimo else None


def indicadores_geometricos(diseno, cfg):
    """Mide lo que Fusion no reporta. Devuelve (datos, alertas)."""
    solidos = [c for c in diseno.rootComponent.bRepBodies if c.isSolid]
    datos, alertas = indicadores_de_cuerpos(solidos, cfg)
    with grupos_abiertos(diseno):
        sin_efecto = operaciones_sin_efecto(diseno)                 # [CALCULO]
    datos['operaciones_sin_efecto'] = sin_efecto
    if sin_efecto:
        alertas.append('sin efecto: ' + ', '.join(sin_efecto))      # [REGLA]
    return datos, alertas


def indicadores_de_cuerpos(solidos, cfg):
    """Indicadores que solo necesitan la geometría (sirven para piezas
    importadas, sin historial). Devuelve (datos, alertas)."""
    datos = {
        'cuerpos_solidos': len(solidos),                                         # [FUSION]
        'bultos': sum(c.lumps.count for c in solidos),                           # [FUSION]
        'vacios_internos': sum(1 for c in solidos for s in c.shells if s.isVoid),  # [FUSION]
        'caras': sum(c.faces.count for c in solidos),                            # [FUSION]
        'aristas': sum(c.edges.count for c in solidos),                          # [FUSION]
        'volumen_mm3': round(sum(c.volume for c in solidos) * 1000.0, 3),        # [FUSION]
    }
    # [REGLA] Alertas a partir de los datos anteriores.
    alertas = []
    if len(solidos) != 1:
        alertas.append('{} cuerpos sólidos'.format(len(solidos)))
    if datos['bultos'] > len(solidos):
        alertas.append('cuerpo con {} bultos'.format(datos['bultos']))
    if datos['vacios_internos']:
        alertas.append('vacío interno cerrado')

    no_variedad, arista_min, separacion, filo, rendija = 0, None, None, None, None
    for cuerpo in solidos:
        for arista in cuerpo.edges:
            if arista.isDegenerate:                    # [FUSION]
                continue  # la punta de un cono es una arista degenerada legítima
            if arista.coEdges.count != 2:              # [CALCULO] no variedad: co-aristas [FUSION] distintas de 2
                no_variedad += 1
            if arista_min is None or arista.length < arista_min:  # [CALCULO] mínimo de BRepEdge.length [FUSION]
                arista_min = arista.length
        s = separacion_minima(cuerpo, cfg['interes_mm'] / 10.0)  # [CALCULO]
        if s.get('valor_mm') is not None and (separacion is None or s['valor_mm'] < separacion['valor_mm']):
            separacion = s
        f = angulo_minimo(cuerpo.convexEdges)          # [CALCULO] sobre convexEdges [FUSION]
        if f and (filo is None or f['grados'] < filo['grados']):
            filo = f
        r = angulo_minimo(cuerpo.concaveEdges)         # [CALCULO] sobre concaveEdges [FUSION]
        if r and (rendija is None or r['grados'] < rendija['grados']):
            rendija = r
    datos.update({'aristas_no_variedad': no_variedad, 'arista_minima_mm': mm(arista_min, 5),
                  'separacion_minima': separacion, 'filo_minimo': filo, 'rendija_minima': rendija})

    # [REGLA] Comparación con los umbrales de cfg.
    if no_variedad:
        alertas.append('{} aristas no variedad'.format(no_variedad))
    if separacion:
        if separacion['tipo'] == 'contacto':
            alertas.append('caras no adyacentes en contacto')
        elif separacion['valor_mm'] < cfg['pared_min_mm']:
            alertas.append('{} de {} mm'.format(separacion['tipo'], separacion['valor_mm']))
    if filo and filo['grados'] < cfg['angulo_filo_grados']:
        alertas.append('filo de {}°'.format(filo['grados']))
    if rendija and rendija['grados'] < cfg['angulo_filo_grados']:
        alertas.append('rendija en cuña de {}°'.format(rendija['grados']))
    if arista_min is not None and mm(arista_min, 5) < cfg['detalle_min_mm']:
        alertas.append('arista de {} mm'.format(mm(arista_min, 5)))
    return datos, alertas


def huella_del_diseno(diseno):
    """Firma barata de la geometría: (cuerpos, caras, volumen, área). Sirve
    para comprobar que revertir un parámetro devolvió de verdad la pieza."""
    # [CALCULO] Firma propia hecha con conteos, volumen y área [FUSION].
    solidos = [c for c in diseno.rootComponent.bRepBodies if c.isSolid]
    return (len(solidos), sum(c.faces.count for c in solidos),
            round(sum(c.volume for c in solidos) * 1000.0, 3),
            round(sum(c.area for c in solidos) * 100.0, 3))


def operaciones_sin_efecto(diseno):
    """Operaciones sanas que no cambian el cuerpo. Se compara una huella
    (cuerpos, caras, volumen, área) antes y después de cada una moviendo el
    marcador. No sirve mirar Feature.faces (una unión que no añade nada se
    queda con una cara ajena) ni revisionId (cambia aunque nada cambie)."""
    # [CALCULO] Fusion no marca una operación que no hace nada; se deduce
    # moviendo el marcador del historial [FUSION] y comparando huellas.
    historial = diseno.timeline
    raiz = diseno.rootComponent
    marcador = historial.markerPosition                       # [FUSION]
    sano = adsk.fusion.FeatureHealthStates.HealthyFeatureHealthState

    def huella():
        solidos = [c for c in raiz.bRepBodies if c.isSolid]
        return (len(solidos), sum(c.faces.count for c in solidos),
                round(sum(c.volume for c in solidos), 9), round(sum(c.area for c in solidos), 9))

    sin_efecto = []
    anterior = None
    try:
        for i in range(min(marcador, historial.count)):
            item = historial.item(i)
            historial.markerPosition = i + 1
            actual = huella()
            entidad = seguro(lambda: item.entity)
            if (adsk.fusion.Feature.cast(entidad) and actual == anterior
                    and seguro(lambda: item.healthState) == sano):
                sin_efecto.append(item.name)
            anterior = actual
    finally:
        historial.markerPosition = marcador
    return sin_efecto


# ------------------------------------------ construcción de piezas semilla
# Esta sección crea geometría para las pruebas; no extrae datos.

def nuevo_diseno_parametrico():
    """Abre un documento nuevo (sin guardar) y devuelve su Design."""
    doc = APP.documents.add(adsk.core.DocumentTypes.FusionDesignDocumentType)
    diseno = adsk.fusion.Design.cast(doc.products.itemByProductType('DesignProductType'))
    diseno.designType = adsk.fusion.DesignTypes.ParametricDesignType
    return diseno


def rectangulo(boceto, x1, y1, x2, y2, ancho=None, alto=None, pos_x=None, pos_y=None,
               anclar_origen=False):
    """Rectángulo en mm (coordenadas del boceto). Con expresiones, añade
    restricciones y cotas paramétricas. Devuelve la lista de lo que falló."""
    lineas = boceto.sketchCurves.sketchLines.addTwoPointRectangle(
        P(x1 / 10.0, y1 / 10.0, 0), P(x2 / 10.0, y2 / 10.0, 0))
    cuatro = [lineas.item(i) for i in range(lineas.count)]
    fallos = []
    if not (ancho or alto or pos_x or pos_y or anclar_origen):
        return fallos

    restricciones = boceto.geometricConstraints
    cotas = boceto.sketchDimensions
    horizontal = adsk.fusion.DimensionOrientations.HorizontalDimensionOrientation
    vertical = adsk.fusion.DimensionOrientations.VerticalDimensionOrientation

    def intentar(nombre, fn):
        try:
            fn()
        except Exception as error:
            fallos.append('{}: {}'.format(nombre, str(error).splitlines()[0]))

    horizontales, verticales = [], []
    for linea in cuatro:
        a = linea.startSketchPoint.geometry
        b = linea.endSketchPoint.geometry
        if abs(a.y - b.y) < 1e-9:
            horizontales.append(linea)
            intentar('horizontal', lambda: restricciones.addHorizontal(linea))
        else:
            verticales.append(linea)
            intentar('vertical', lambda: restricciones.addVertical(linea))
    inferior = min(horizontales, key=lambda l: l.startSketchPoint.geometry.y)
    izquierda = min(verticales, key=lambda l: l.startSketchPoint.geometry.x)
    a, b = inferior.startSketchPoint, inferior.endSketchPoint
    esquina = a if a.geometry.x <= b.geometry.x else b

    def cota(p1, p2, orientacion, texto, expresion):
        dimension = cotas.addDistanceDimension(p1, p2, orientacion, texto)
        dimension.parameter.expression = expresion

    cx, cy = (x1 + x2) / 20.0, (y1 + y2) / 20.0
    if anclar_origen:
        intentar('coincidente con origen',
                 lambda: restricciones.addCoincident(esquina, boceto.originPoint))
    if ancho:
        intentar('cota ancho', lambda: cota(inferior.startSketchPoint, inferior.endSketchPoint,
                                            horizontal, P(cx, y1 / 10.0 - 0.4, 0), ancho))
    if alto:
        intentar('cota alto', lambda: cota(izquierda.startSketchPoint, izquierda.endSketchPoint,
                                           vertical, P(x1 / 10.0 - 0.4, cy, 0), alto))
    if pos_x:
        intentar('cota pos_x', lambda: cota(boceto.originPoint, esquina, horizontal,
                                            P(x1 / 20.0, y1 / 10.0 - 0.8, 0), pos_x))
    if pos_y:
        intentar('cota pos_y', lambda: cota(boceto.originPoint, esquina, vertical,
                                            P(x1 / 10.0 - 0.8, y1 / 20.0, 0), pos_y))
    return fallos


def aristas_rectas_paralelas(cuerpo, direccion):
    """Aristas rectas del cuerpo paralelas a una dirección."""
    coleccion = adsk.core.ObjectCollection.create()
    for arista in cuerpo.edges:
        linea = adsk.core.Line3D.cast(arista.geometry)
        if linea and linea.startPoint.vectorTo(linea.endPoint).isParallelTo(direccion):
            coleccion.add(arista)
    return coleccion


def aristas_internas_de(extrusion, direccion):
    """Aristas rectas paralelas a 'direccion' donde se unen dos caras
    laterales de la misma extrusión (las esquinas de una caja)."""
    laterales = {c.tempId for c in extrusion.sideFaces}
    coleccion = adsk.core.ObjectCollection.create()
    vistas = set()
    for cara in extrusion.sideFaces:
        for arista in cara.edges:
            if arista.tempId in vistas:
                continue
            vistas.add(arista.tempId)
            linea = adsk.core.Line3D.cast(arista.geometry)
            if not linea or not linea.startPoint.vectorTo(linea.endPoint).isParallelTo(direccion):
                continue
            if all(c.tempId in laterales for c in arista.faces):
                coleccion.add(arista)
    return coleccion


def redondear(raiz, aristas, expresion_radio, nombre):
    redondeos = raiz.features.filletFeatures
    entrada = redondeos.createInput()
    entrada.edgeSetInputs.addConstantRadiusEdgeSet(aristas, VAL(expresion_radio), False)
    redondeo = redondeos.add(entrada)
    redondeo.name = nombre
    return redondeo
