"""Demo 01 - Pieza semilla con defectos de manufactura conocidos.

Crea un documento NUEVO (no toca los que tengas abiertos) con un bloque de
80 x 60 x 30 mm cuya cara superior queda en z = 0, y le siembra un defecto
de fresado de 3 ejes por operación. Sirve de "verdad conocida" para medir
qué detectan las otras demos.

Escribe: un documento nuevo sin guardar.
"""

from typing import TYPE_CHECKING

if TYPE_CHECKING:  # Solo para el editor; dentro de Fusion estos nombres los inyecta puente.py.
    from entorno_fusion import *


def construir_semilla_manufactura():
    diseno = nuevo_diseno_parametrico()
    raiz = diseno.rootComponent
    usuario = diseno.userParameters
    extrusiones = raiz.features.extrudeFeatures
    plano = raiz.xYConstructionPlane
    nuevo = adsk.fusion.FeatureOperations.NewBodyFeatureOperation
    corte = adsk.fusion.FeatureOperations.CutFeatureOperation
    eje_z = V(0, 0, 1)
    fallos = []

    for nombre, expresion, comentario in [
        ('bloque_x', '80 mm', 'largo del bloque'),
        ('bloque_y', '60 mm', 'ancho del bloque'),
        ('bloque_z', '30 mm', 'alto del bloque'),
        ('cajaA_prof', '10 mm', 'caja con esquinas vivas'),
        ('pared_AD', '0.5 mm', 'pared entre las cajas A y D'),
        ('cajaB_prof', '12 mm', 'caja con redondeo pequeño'),
        ('cajaB_radio', '1 mm', 'radio de esquina de la caja B'),
        ('ranura_ancho', '4 mm', 'ranura profunda y angosta'),
        ('ranura_prof', '26 mm', 'profundidad de la ranura'),
        ('agujero_diam', '3 mm', 'agujero profundo'),
        ('agujero_prof', '28 mm', 'profundidad del agujero'),
        ('socavado_prof', '10 mm', 'cavidad lateral'),
    ]:
        usuario.add(nombre, VAL(expresion), 'mm', comentario)

    def caja(nombre, x1, y1, x2, y2, profundidad, operacion=corte, **cotas):
        boceto = raiz.sketches.add(plano)
        boceto.name = 'Boceto' + nombre
        fallos.extend('{}: {}'.format(nombre, f) for f in rectangulo(boceto, x1, y1, x2, y2, **cotas))
        operacion_nueva = extrusiones.addSimple(boceto.profiles.item(0), VAL('-' + profundidad), operacion)
        operacion_nueva.name = nombre
        return operacion_nueva

    caja('Bloque', 0, 0, 80, 60, 'bloque_z', nuevo,
         ancho='bloque_x', alto='bloque_y', anclar_origen=True)
    caja('CajaA', 8, 8, 33, 30, 'cajaA_prof',
         ancho='25 mm', alto='22 mm', pos_x='8 mm', pos_y='8 mm')
    caja('CajaD', 33.5, 8, 50, 30, 'cajaA_prof',
         ancho='16.5 mm', alto='22 mm', pos_x='33 mm + pared_AD', pos_y='8 mm')
    caja_b = caja('CajaB', 8, 36, 33, 54, 'cajaB_prof',
                  ancho='25 mm', alto='18 mm', pos_x='8 mm', pos_y='36 mm')
    redondear(raiz, aristas_internas_de(caja_b, eje_z), 'cajaB_radio', 'RedondeoCajaB')
    caja('RanuraC', 58, 8, 62, 54, 'ranura_prof',
         ancho='ranura_ancho', alto='46 mm', pos_x='58 mm', pos_y='8 mm')

    # Agujero profundo con la operación Hole, sobre la cara superior.
    cuerpo = cuerpo_principal(diseno)
    superiores = []
    for cara in cuerpo.faces:
        if adsk.core.Plane.cast(cara.geometry) and abs(cara.pointOnFace.z) < 1e-6:
            normal = normal_de_cara(cara)
            if normal and normal.z > 0.99:
                superiores.append(cara)
    try:
        agujeros = raiz.features.holeFeatures
        entrada = agujeros.createSimpleInput(VAL('agujero_diam'))
        entrada.setPositionByPoint(max(superiores, key=lambda c: c.area), P(7.0, 3.0, 0))
        entrada.setDistanceExtent(VAL('agujero_prof'))
        agujeros.add(entrada).name = 'AgujeroProfundo'
    except Exception as error:
        fallos.append('AgujeroProfundo: ' + str(error).splitlines()[0])

    # Cavidad lateral: entra por la cara y = 0, no es visible desde +Z.
    try:
        boceto = raiz.sketches.add(raiz.xZConstructionPlane)
        boceto.name = 'BocetoSocavadoE'
        boceto.sketchCurves.sketchLines.addTwoPointRectangle(
            boceto.modelToSketchSpace(P(3.8, 0, -2.2)), boceto.modelToSketchSpace(P(5.0, 0, -1.4)))
        normal = boceto.xDirection.crossProduct(boceto.yDirection)
        signos = ['', '-'] if normal.y > 0 else ['-', '']
        socavado = None
        for signo in signos:  # si el primer sentido no toca el cuerpo, prueba el otro
            try:
                socavado = extrusiones.addSimple(boceto.profiles.item(0),
                                                 VAL(signo + 'socavado_prof'), corte)
                break
            except Exception:
                continue
        if socavado:
            socavado.name = 'SocavadoE'
        else:
            fallos.append('SocavadoE: el corte no tocó el cuerpo en ningún sentido')
    except Exception as error:
        fallos.append('SocavadoE: ' + str(error).splitlines()[0])

    esperado = [
        {'operacion': 'CajaA', 'defecto': '4 esquinas internas vivas', 'regla': 'radio_interno_minimo'},
        {'operacion': 'CajaD', 'defecto': '4 esquinas vivas y pared de 0.5 mm contra CajaA',
         'regla': 'radio_interno_minimo, espesor_pared'},
        {'operacion': 'RedondeoCajaB', 'defecto': 'radio interno de 1 mm (herramienta de 3 mm)',
         'regla': 'radio_interno_minimo'},
        {'operacion': 'RanuraC', 'defecto': '4 x 26 mm: relación 6.5, y 4 esquinas vivas',
         'regla': 'relacion_aspecto_cavidad, radio_interno_minimo'},
        {'operacion': 'AgujeroProfundo', 'defecto': 'D3 x 28 mm: relación 9.3', 'regla': 'relacion_agujero'},
        {'operacion': 'SocavadoE', 'defecto': 'cavidad lateral inaccesible desde +Z', 'regla': 'accesibilidad'},
    ]
    historial = recorrer_historial(diseno)
    resumen = ['Documento nuevo: {}'.format(diseno.parentDocument.name),
               'Operaciones en el historial: {}'.format(len(historial)),
               'Salud: {}'.format(resumen_salud(historial)),
               'Fallos al construir: {}'.format(fallos or 'ninguno'),
               'Defectos sembrados:']
    resumen += ['  {operacion}: {defecto}'.format(**e) for e in esperado]
    return {'resumen': resumen, 'documento': diseno.parentDocument.name, 'fallos': fallos,
            'esperado': esperado, 'historial': historial}


result = construir_semilla_manufactura()
