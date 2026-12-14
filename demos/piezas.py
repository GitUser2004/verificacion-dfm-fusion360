"""Tres piezas paramétricas de referencia, una por proceso. Se carga después
de comun.py y procesos.py.

Son modelos propios con dimensiones típicas de plano (un eje escalonado, un
soporte fresado y un soporte para imprimir), no copias de un plano concreto:
hace falta el historial paramétrico para poder inyectar errores cambiando
parámetros, y un archivo importado no lo tiene.

Cada constructor recibe un Design vacío. La pieza base cumple todas las
reglas de su proceso (procesos.REGLAS).
"""

from typing import TYPE_CHECKING

if TYPE_CHECKING:  # Solo para el editor; dentro de Fusion estos nombres los inyecta puente.py.
    from comun import *
    from procesos import *

_NUEVO = adsk.fusion.FeatureOperations.NewBodyFeatureOperation
_CORTE = adsk.fusion.FeatureOperations.CutFeatureOperation
_UNION = adsk.fusion.FeatureOperations.JoinFeatureOperation
_HORIZONTAL = adsk.fusion.DimensionOrientations.HorizontalDimensionOrientation
_VERTICAL = adsk.fusion.DimensionOrientations.VerticalDimensionOrientation


def _parametros(diseno, lista):
    for nombre, expresion, unidad in lista:
        diseno.userParameters.add(nombre, VAL(expresion), unidad, '')


def _boceto(diseno, nombre, plano=None):
    raiz = diseno.rootComponent
    boceto = raiz.sketches.add(plano or raiz.xYConstructionPlane)
    boceto.name = 'Boceto' + nombre
    return boceto


def _extruir(diseno, nombre, boceto, distancia, operacion):
    nueva = diseno.rootComponent.features.extrudeFeatures.addSimple(
        boceto.profiles.item(0), VAL(distancia), operacion)
    nueva.name = nombre
    return nueva


def _rect_en_modelo(boceto, p_modelo_1, p_modelo_2, **cotas):
    """Rectángulo dado por dos esquinas en coordenadas del modelo (cm), para
    bocetos que no están en el plano XY. Devuelve el signo de la extrusión
    que entra hacia +Y."""
    a = boceto.modelToSketchSpace(p_modelo_1)
    b = boceto.modelToSketchSpace(p_modelo_2)
    x1, x2 = sorted((a.x * 10.0, b.x * 10.0))
    y1, y2 = sorted((a.y * 10.0, b.y * 10.0))
    cotas.setdefault('pos_x', '{} mm'.format(round(abs(x1), 4)))
    cotas.setdefault('pos_y', '{} mm'.format(round(abs(y1), 4)))
    rectangulo(boceto, x1, y1, x2, y2, **cotas)
    normal = boceto.xDirection.crossProduct(boceto.yDirection)
    return '' if normal.y > 0 else '-'


# ---------------------------------------------------------------- torneado

def construir_eje(diseno):
    """Eje escalonado de 120 mm sobre el eje X: D30 x 30, D40 x 40, D20 x 50.
    Ranura de salida junto al hombro de D40, redondeo en el otro hombro,
    agujero axial y chavetero (operación secundaria de fresado)."""
    _parametros(diseno, [
        ('d1', '30 mm', 'mm'), ('l1', '30 mm', 'mm'),
        ('d2', '40 mm', 'mm'), ('l2', '40 mm', 'mm'),
        ('d3', '20 mm', 'mm'), ('l3', '50 mm', 'mm'),
        ('r_hombro', '1 mm', 'mm'),
        ('ranura_ancho', '3 mm', 'mm'), ('ranura_prof', '1.5 mm', 'mm'),
        ('d_agujero', '10 mm', 'mm'), ('prof_agujero', '30 mm', 'mm'),
        ('chavetero_ancho', '8 mm', 'mm'), ('chavetero_prof', '4 mm', 'mm'),
    ])
    raiz = diseno.rootComponent
    revoluciones = raiz.features.revolveFeatures

    # Perfil cerrado contra el eje, con cada largo y cada radio acotado.
    boceto = _boceto(diseno, 'Perfil')
    lineas = boceto.sketchCurves.sketchLines
    restricciones = boceto.geometricConstraints
    cotas = boceto.sketchDimensions
    tramos = [(30.0, 15.0, 'l1', 'd1/2'), (40.0, 20.0, 'l2', 'd2/2'), (50.0, 10.0, 'l3', 'd3/2')]
    x = 0.0
    anterior = boceto.originPoint
    horizontales = []
    for largo, radio, expr_largo, expr_radio in tramos:
        sube = lineas.addByTwoPoints(anterior, P(x / 10.0, radio / 10.0, 0))
        restricciones.addVertical(sube)
        tramo = lineas.addByTwoPoints(sube.endSketchPoint, P((x + largo) / 10.0, radio / 10.0, 0))
        restricciones.addHorizontal(tramo)
        horizontales.append((tramo, x, largo, radio, expr_largo, expr_radio))
        anterior = tramo.endSketchPoint
        x += largo
    baja = lineas.addByTwoPoints(anterior, P(x / 10.0, 0, 0))
    restricciones.addVertical(baja)
    eje = lineas.addByTwoPoints(baja.endSketchPoint, boceto.originPoint)
    restricciones.addHorizontal(eje)
    for tramo, x0, largo, radio, expr_largo, expr_radio in horizontales:
        cotas.addDistanceDimension(tramo.startSketchPoint, tramo.endSketchPoint, _HORIZONTAL,
                                   P((x0 + largo / 2.0) / 10.0, radio / 10.0 + 0.5, 0)
                                   ).parameter.expression = expr_largo
        cotas.addDistanceDimension(boceto.originPoint, tramo.startSketchPoint, _VERTICAL,
                                   P(x0 / 10.0 - 0.5, radio / 20.0, 0)).parameter.expression = expr_radio
    entrada = revoluciones.createInput(boceto.profiles.item(0), eje, _NUEVO)
    entrada.setAngleExtent(False, VAL('360 deg'))
    revoluciones.add(entrada).name = 'Torneado'

    # Redondeo en el hombro D40 -> D20 (x = 70 mm).
    aristas = adsk.core.ObjectCollection.create()
    for arista in cuerpo_principal(diseno).concaveEdges:
        circulo = adsk.core.Circle3D.cast(arista.geometry)
        if circulo and abs(circulo.center.x - 7.0) < 1e-6:
            aristas.add(arista)
    redondear(raiz, aristas, 'r_hombro', 'RedondeoHombro')

    # Ranura de salida en D30, pegada al hombro de D40 (x = 30 mm).
    boceto = _boceto(diseno, 'RanuraSalida')
    rectangulo(boceto, 27, 13.5, 30, 16, ancho='ranura_ancho', alto='ranura_prof + 1 mm',
               pos_x='l1 - ranura_ancho', pos_y='d1/2 - ranura_prof')
    entrada = revoluciones.createInput(boceto.profiles.item(0), raiz.xConstructionAxis, _CORTE)
    entrada.setAngleExtent(False, VAL('360 deg'))
    revoluciones.add(entrada).name = 'RanuraSalida'

    # Agujero axial desde el extremo derecho.
    extremo = None
    for cara in cuerpo_principal(diseno).faces:
        if adsk.core.Plane.cast(cara.geometry) and abs(cara.pointOnFace.x - 12.0) < 1e-6:
            normal = normal_de_cara(cara)
            if normal and normal.x > 0.99:
                extremo = cara
    agujeros = raiz.features.holeFeatures
    entrada = agujeros.createSimpleInput(VAL('d_agujero'))
    entrada.setPositionByPoint(extremo, P(12.0, 0, 0))
    entrada.setDistanceExtent(VAL('prof_agujero'))
    agujeros.add(entrada).name = 'AgujeroAxial'

    # Chavetero en D30: no es de revolución, pide una operación de fresado.
    planos = raiz.constructionPlanes
    entrada = planos.createInput()
    entrada.setByOffset(raiz.xYConstructionPlane, VAL('d1/2 - chavetero_prof'))
    plano = planos.add(entrada)
    plano.name = 'PlanoChavetero'
    boceto = _boceto(diseno, 'Chavetero', plano)
    rectangulo(boceto, 5, -4, 25, 4, ancho='20 mm', alto='chavetero_ancho',
               pos_x='5 mm', pos_y='chavetero_ancho/2')
    _extruir(diseno, 'Chavetero', boceto, 'chavetero_prof + 1 mm', _CORTE)


# ----------------------------------------------------------------- fresado

def construir_soporte(diseno):
    """Placa de 100 x 60 x 20 mm (cara superior en z = 0) con una caja central
    de esquinas redondeadas y cuatro agujeros pasantes hechos con un patrón."""
    _parametros(diseno, [
        ('caja_x', '50 mm', 'mm'), ('caja_y', '30 mm', 'mm'), ('caja_prof', '10 mm', 'mm'),
        ('r_caja', '4 mm', 'mm'),
        ('d_agujero', '6 mm', 'mm'), ('margen_agujero', '10 mm', 'mm'),
        ('paso_x', '80 mm', 'mm'), ('paso_y', '40 mm', 'mm'),
    ])
    raiz = diseno.rootComponent
    boceto = _boceto(diseno, 'Base')
    rectangulo(boceto, 0, 0, 100, 60, ancho='100 mm', alto='60 mm', anclar_origen=True)
    _extruir(diseno, 'Base', boceto, '-20 mm', _NUEVO)

    boceto = _boceto(diseno, 'Caja')
    rectangulo(boceto, 25, 15, 75, 45, ancho='caja_x', alto='caja_y',
               pos_x='(100 mm - caja_x)/2', pos_y='(60 mm - caja_y)/2')
    caja = _extruir(diseno, 'Caja', boceto, '-caja_prof', _CORTE)
    redondear(raiz, aristas_internas_de(caja, V(0, 0, 1)), 'r_caja', 'RedondeoCaja')

    boceto = _boceto(diseno, 'Agujero')
    punto = boceto.sketchPoints.add(P(1.0, 1.0, 0))
    cotas = boceto.sketchDimensions
    cotas.addDistanceDimension(boceto.originPoint, punto, _HORIZONTAL, P(0.5, -0.5, 0)
                               ).parameter.expression = 'margen_agujero'
    cotas.addDistanceDimension(boceto.originPoint, punto, _VERTICAL, P(-0.5, 0.5, 0)
                               ).parameter.expression = 'margen_agujero'
    agujeros = raiz.features.holeFeatures
    entrada = agujeros.createSimpleInput(VAL('d_agujero'))
    entrada.setPositionBySketchPoint(punto)
    entrada.setDistanceExtent(VAL('25 mm'))
    agujero = agujeros.add(entrada)
    agujero.name = 'Agujero'

    patrones = raiz.features.rectangularPatternFeatures
    entidades = adsk.core.ObjectCollection.create()
    entidades.add(agujero)
    entrada = patrones.createInput(entidades, raiz.xConstructionAxis, VAL('2'), VAL('paso_x'),
                                   adsk.fusion.PatternDistanceType.SpacingPatternDistanceType)
    entrada.setDirectionTwo(raiz.yConstructionAxis, VAL('2'), VAL('paso_y'))
    patrones.add(entrada).name = 'PatronAgujeros'


# --------------------------------------------------------------- impresión

def construir_impreso(diseno):
    """Soporte para imprimir en FDM, apoyado en la cama (z = 0): base, pared
    vertical con una ventana (puente) y un agujero horizontal, un nervio
    delgado, un saliente de caras inclinadas y un agujero vertical."""
    _parametros(diseno, [
        ('base_esp', '4 mm', 'mm'), ('pared_alto', '40 mm', 'mm'), ('pared_esp', '4 mm', 'mm'),
        ('ventana_ancho', '4 mm', 'mm'), ('ventana_alto', '10 mm', 'mm'),
        ('nervio_esp', '1.6 mm', 'mm'), ('ang_voladizo', '30 deg', 'deg'),
        ('d_pin', '3 mm', 'mm'), ('d_horizontal', '6 mm', 'mm'),
    ])
    raiz = diseno.rootComponent
    extrusiones = raiz.features.extrudeFeatures

    boceto = _boceto(diseno, 'Base')
    rectangulo(boceto, 0, 0, 60, 40, ancho='60 mm', alto='40 mm', anclar_origen=True)
    _extruir(diseno, 'Base', boceto, 'base_esp', _NUEVO)

    boceto = _boceto(diseno, 'Pared')
    rectangulo(boceto, 0, 0, 60, 4, ancho='60 mm', alto='pared_esp', anclar_origen=True)
    _extruir(diseno, 'Pared', boceto, 'base_esp + pared_alto', _UNION)

    # Ventana que atraviesa la pared: su techo es un puente.
    boceto = _boceto(diseno, 'Ventana', raiz.xZConstructionPlane)
    signo = _rect_en_modelo(boceto, P(2.8, 0, 2.0), P(3.2, 0, 3.0),
                            ancho='ventana_ancho', alto='ventana_alto')
    _extruir(diseno, 'Ventana', boceto, signo + '(pared_esp + 1 mm)', _CORTE)

    boceto = _boceto(diseno, 'Nervio')
    rectangulo(boceto, 45, 4, 46.6, 30, ancho='nervio_esp', alto='26 mm', pos_x='45 mm', pos_y='pared_esp')
    _extruir(diseno, 'Nervio', boceto, 'base_esp + 20 mm', _UNION)

    # Saliente que se abre hacia arriba: sus caras laterales son voladizos.
    boceto = _boceto(diseno, 'Saliente')
    rectangulo(boceto, 8, 14, 24, 30, ancho='16 mm', alto='16 mm', pos_x='8 mm', pos_y='14 mm')
    entrada = extrusiones.createInput(boceto.profiles.item(0), _UNION)
    entrada.setOneSideExtent(adsk.fusion.DistanceExtentDefinition.create(VAL('12 mm')),
                             adsk.fusion.ExtentDirections.PositiveExtentDirection, VAL('ang_voladizo'))
    saliente = extrusiones.add(entrada)
    saliente.name = 'Saliente'
    techo = max((c.area for c in saliente.endFaces), default=0.0)
    if techo < 2.56:  # 16 x 16 mm = 2.56 cm2: si se cerró en vez de abrirse, invertir
        saliente.taperAngleOne.expression = '-ang_voladizo'

    # Agujero vertical en la base.
    boceto = _boceto(diseno, 'Pin')
    circulo = boceto.sketchCurves.sketchCircles.addByCenterRadius(P(5.3, 3.4, 0), 0.15)
    cotas = boceto.sketchDimensions
    cotas.addDiameterDimension(circulo, P(5.8, 3.9, 0)).parameter.expression = 'd_pin'
    cotas.addDistanceDimension(boceto.originPoint, circulo.centerSketchPoint, _HORIZONTAL,
                               P(2.6, -0.5, 0)).parameter.expression = '53 mm'
    cotas.addDistanceDimension(boceto.originPoint, circulo.centerSketchPoint, _VERTICAL,
                               P(-0.5, 1.7, 0)).parameter.expression = '34 mm'
    _extruir(diseno, 'Pin', boceto, 'base_esp', _CORTE)

    # Agujero horizontal que atraviesa la pared.
    boceto = _boceto(diseno, 'AgujeroHorizontal', raiz.xZConstructionPlane)
    centro = boceto.modelToSketchSpace(P(4.8, 0, 3.0))
    circulo = boceto.sketchCurves.sketchCircles.addByCenterRadius(centro, 0.3)
    cotas = boceto.sketchDimensions
    cotas.addDiameterDimension(circulo, P(centro.x + 0.5, centro.y + 0.5, 0)).parameter.expression = 'd_horizontal'
    cotas.addDistanceDimension(boceto.originPoint, circulo.centerSketchPoint, _HORIZONTAL,
                               P(centro.x / 2.0, 0.5, 0)).parameter.expression = '{} mm'.format(
                                   round(abs(centro.x) * 10.0, 4))
    cotas.addDistanceDimension(boceto.originPoint, circulo.centerSketchPoint, _VERTICAL,
                               P(0.5, centro.y / 2.0, 0)).parameter.expression = '{} mm'.format(
                                   round(abs(centro.y) * 10.0, 4))
    normal = boceto.xDirection.crossProduct(boceto.yDirection)
    _extruir(diseno, 'AgujeroHorizontal', boceto,
             ('' if normal.y > 0 else '-') + '(pared_esp + 1 mm)', _CORTE)


PIEZAS = {
    'eje': ('torneado', construir_eje),
    'soporte': ('fresado', construir_soporte),
    'impreso': ('fdm', construir_impreso),
}

# ------------------------------------- piezas de los defectos silenciosos
# Bloque de 60 x 40 x 20 mm con la cara superior en z = 0 y un rasgo que
# un solo parámetro lleva a un valor degenerado. Las usan las demos 07 y 11.

def bloque_parametro(diseno, nombre, expresion):
    diseno.userParameters.add(nombre, VAL(expresion), 'mm', '')


def bloque_base(diseno):
    """Bloque de 60 x 40 x 20 mm con la cara superior en z = 0."""
    raiz = diseno.rootComponent
    boceto = raiz.sketches.add(raiz.xYConstructionPlane)
    boceto.name = 'BocetoBase'
    rectangulo(boceto, 0, 0, 60, 40, ancho='60 mm', alto='40 mm', anclar_origen=True)
    operacion = raiz.features.extrudeFeatures.addSimple(boceto.profiles.item(0), VAL('-20 mm'), _NUEVO)
    operacion.name = 'Base'


def bloque_caja(diseno, nombre, x1, y1, x2, y2, distancia, operacion=_CORTE, **cotas):
    raiz = diseno.rootComponent
    boceto = raiz.sketches.add(raiz.xYConstructionPlane)
    boceto.name = 'Boceto' + nombre
    rectangulo(boceto, x1, y1, x2, y2, **cotas)
    nueva = raiz.features.extrudeFeatures.addSimple(boceto.profiles.item(0), VAL(distancia), operacion)
    nueva.name = nombre
    return nueva


def bloque_taladro(diseno, nombre, cx, cy, diametro, pos_x, pos_y):
    """Agujero pasante hecho con un círculo acotado respecto al origen."""
    raiz = diseno.rootComponent
    boceto = raiz.sketches.add(raiz.xYConstructionPlane)
    boceto.name = 'Boceto' + nombre
    circulo = boceto.sketchCurves.sketchCircles.addByCenterRadius(
        P(cx / 10.0, cy / 10.0, 0), diametro / 20.0)
    cotas = boceto.sketchDimensions
    horizontal = adsk.fusion.DimensionOrientations.HorizontalDimensionOrientation
    vertical = adsk.fusion.DimensionOrientations.VerticalDimensionOrientation
    cotas.addDiameterDimension(circulo, P(cx / 10.0 + 0.6, cy / 10.0 + 0.6, 0)
                               ).parameter.expression = '{} mm'.format(diametro)
    cotas.addDistanceDimension(boceto.originPoint, circulo.centerSketchPoint, horizontal,
                               P(cx / 20.0, -0.6, 0)).parameter.expression = pos_x
    cotas.addDistanceDimension(boceto.originPoint, circulo.centerSketchPoint, vertical,
                               P(-0.6, cy / 20.0, 0)).parameter.expression = pos_y
    nueva = raiz.features.extrudeFeatures.addSimple(boceto.profiles.item(0), VAL('-25 mm'), _CORTE)
    nueva.name = nombre


# Cada caso recibe un Design vacío y construye la pieza sana; la demo
# cambia después un parámetro hacia un valor degenerado.

def c_pared_entre_cajas(d):
    bloque_parametro(d, 'pared', '2 mm')
    bloque_base(d)
    bloque_caja(d, 'CajaA', 10, 10, 25, 30, '-8 mm', ancho='15 mm', alto='20 mm', pos_x='10 mm', pos_y='10 mm')
    bloque_caja(d, 'CajaB', 27, 10, 42, 30, '-8 mm', ancho='15 mm', alto='20 mm',
         pos_x='25 mm + pared', pos_y='10 mm')


def c_pared_exterior(d):
    bloque_parametro(d, 'margen', '2 mm')
    bloque_base(d)
    bloque_caja(d, 'Caja', 20, 2, 40, 17, '-8 mm', ancho='20 mm', alto='15 mm', pos_x='20 mm', pos_y='margen')


def c_suelo(d):
    bloque_parametro(d, 'prof', '10 mm')
    bloque_base(d)
    bloque_caja(d, 'Caja', 20, 10, 40, 30, '-prof', ancho='20 mm', alto='20 mm', pos_x='20 mm', pos_y='10 mm')


def c_agujero_tangente(d):
    bloque_parametro(d, 'dist', '8 mm')
    bloque_base(d)
    bloque_taladro(d, 'Agujero', 30, 8, 8, '30 mm', 'dist')


def c_agujeros_que_se_tocan(d):
    bloque_parametro(d, 'paso', '12 mm')
    bloque_base(d)
    bloque_taladro(d, 'Agujero1', 20, 20, 8, '20 mm', '20 mm')
    bloque_taladro(d, 'Agujero2', 32, 20, 8, '20 mm + paso', '20 mm')


def c_corte_que_parte(d):
    bloque_parametro(d, 'prof_corte', '10 mm')
    bloque_base(d)
    bloque_caja(d, 'Ranura', 28, -5, 32, 45, '-prof_corte')


def c_saliente(d):
    bloque_parametro(d, 'alto', '5 mm')
    bloque_base(d)
    bloque_caja(d, 'Saliente', 25, 15, 35, 25, 'alto', _UNION,
         ancho='10 mm', alto='10 mm', pos_x='25 mm', pos_y='15 mm')


def c_tapa_sobre_caja(d):
    bloque_parametro(d, 'lado', '24 mm')
    bloque_base(d)
    bloque_caja(d, 'Caja', 20, 10, 40, 30, '-10 mm', ancho='20 mm', alto='20 mm', pos_x='20 mm', pos_y='10 mm')
    bloque_caja(d, 'Tapa', 18, 8, 42, 32, '3 mm', _UNION, ancho='lado', alto='lado',
         pos_x='30 mm - lado/2', pos_y='20 mm - lado/2')


def c_redondeo_exterior(d):
    bloque_parametro(d, 'radio_ext', '3 mm')  # 'r' no es un nombre de parámetro válido en Fusion
    bloque_base(d)
    redondear(d.rootComponent, aristas_rectas_paralelas(cuerpo_principal(d), V(0, 0, 1)),
              'radio_ext', 'RedondeoExterior')


def c_ancho_de_caja(d):
    bloque_parametro(d, 'ancho', '5 mm')
    bloque_base(d)
    bloque_caja(d, 'Caja', 20, 10, 25, 30, '-8 mm', ancho='ancho', alto='20 mm', pos_x='20 mm', pos_y='10 mm')
