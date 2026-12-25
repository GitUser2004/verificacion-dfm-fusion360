"""Demo 22 - ¿Falta terminarlo o ya está mal?

El verificador muestra como pendiente lo que quizá solo falta terminar: una
esquina sin redondear, cuerpos sin unir, el documento vacío. Varios errores se
ven igual en la pieza (una esquina viva, dos cuerpos) y Fusion los da por
sanos. Aquí se arman los dos tipos de caso y se compara lo que dice el
verificador con lo que debería decir. En la revisión final, todo lo pendiente
tiene que contar como violación.

Escribe: documentos nuevos que cierra sin guardar.
"""

import json
import os
import sys
from typing import TYPE_CHECKING

if TYPE_CHECKING:  # Solo para el editor; dentro de Fusion estos nombres los inyecta puente.py.
    from entorno_fusion import *

_PROYECTO = os.path.dirname(DEMOS_DIR)
if os.path.join(_PROYECTO, 'prototipo') not in sys.path:
    sys.path.insert(0, os.path.join(_PROYECTO, 'prototipo'))
for _m in [m for m in sys.modules if m.split('.')[0] in ('motor', 'agente', 'extractor', 'sesion')]:
    del sys.modules[_m]  # Fusion no se reinicia entre corridas: vuelve a leer los archivos

from agente.modelos import crear
from motor.catalogo import umbrales_fresado
from sesion import Verificador, cargar_comun


def con(construir, **parametros):
    """Construye la pieza y después le cambia parámetros, como haría el diseñador."""
    def armar(d):
        construir(d)
        for nombre, valor in parametros.items():
            d.userParameters.itemByName(nombre).expression = valor
    return armar


def lista(*cosas):
    coleccion = adsk.core.ObjectCollection.create()
    for cosa in cosas:
        coleccion.add(cosa)
    return coleccion


# ------------------------------------------------------------- esquinas

def caja_redondeada(*orden):
    """Caja de 50 x 30 x 10 mm con las aristas dadas (0 a 3, por posición) redondeadas en ese orden. Si las dos
    primeras son del mismo extremo angosto, al angostarla Fusion avisa; si no, la da por sana (demo 20)."""
    def construir(d):
        bloque_parametro(d, 'caja_y', '30 mm')
        bloque_parametro(d, 'radio', '4 mm')
        boceto = _boceto(d, 'Base')
        rectangulo(boceto, 0, 0, 100, 60, ancho='100 mm', alto='60 mm', anclar_origen=True)
        _extruir(d, 'Base', boceto, '-20 mm', _NUEVO)
        caja = bloque_caja(d, 'Caja', 25, 15, 75, 45, '-10 mm', ancho='50 mm', alto='caja_y', pos_x='25 mm',
                           pos_y='(60 mm - caja_y)/2')
        if orden:
            aristas = sorted(aristas_internas_de(caja, V(0, 0, 1)),
                             key=lambda a: (round(a.pointOnEdge.x, 4), round(a.pointOnEdge.y, 4)))
            redondear(d.rootComponent, lista(*(aristas[i] for i in orden)), 'radio', 'Redondeo')
    return construir


# -------------------------------------------------------------- cuerpos

def torre_aparte(d, perforada=False):
    bloque_base(d)
    boceto = _boceto(d, 'Torre')
    boceto.sketchCurves.sketchCircles.addByCenterRadius(P(3.0, 2.0, 0), 1.0)
    _extruir(d, 'Torre', boceto, '15 mm', _NUEVO)
    if perforada:  # atraviesa los dos cuerpos: 35 mm en total, más de lo que alcanza la fresa
        boceto = _boceto(d, 'Paso')
        boceto.sketchCurves.sketchCircles.addByCenterRadius(P(3.0, 2.0, 0), 0.5)
        extrusiones = d.rootComponent.features.extrudeFeatures
        entrada = extrusiones.createInput(boceto.profiles.item(0), _CORTE)
        entrada.setSymmetricExtent(VAL('40 mm'), False)
        extrusiones.add(entrada)


def bloque_partido_y_torre(d):
    c_corte_que_parte(d)
    boceto = _boceto(d, 'Torre')
    boceto.sketchCurves.sketchCircles.addByCenterRadius(P(1.0, 1.0, 0), 0.5)
    _extruir(d, 'Torre', boceto, '10 mm', _NUEVO)


def en_otro_componente(d):
    componente = d.rootComponent.occurrences.addNewComponent(adsk.core.Matrix3D.create()).component
    boceto = componente.sketches.add(componente.xYConstructionPlane)
    rectangulo(boceto, 0, 0, 60, 40)
    componente.features.extrudeFeatures.addSimple(boceto.profiles.item(0), VAL('-20 mm'), _NUEVO)


def patron(d, copiado, paso):
    patrones = d.rootComponent.features.rectangularPatternFeatures
    entrada = patrones.createInput(lista(copiado), d.rootComponent.xConstructionAxis, VAL('2'), VAL(paso),
                                   adsk.fusion.PatternDistanceType.SpacingPatternDistanceType)
    entrada.setDirectionTwo(d.rootComponent.yConstructionAxis, VAL('1'), VAL('10 mm'))
    patrones.add(entrada)


def espejo(d, copiado, x='0 mm'):
    planos, espejos = d.rootComponent.constructionPlanes, d.rootComponent.features.mirrorFeatures
    entrada = planos.createInput()
    entrada.setByOffset(d.rootComponent.yZConstructionPlane, VAL(x))
    espejos.add(espejos.createInput(lista(copiado), planos.add(entrada)))


def borde(d):
    """Corta una orilla del bloque, sin partirlo. Su copia, corrida hacia adentro, sí lo parte."""
    bloque_base(d)
    return bloque_caja(d, 'Corte', 0, -5, 4, 45, '-25 mm')


def cuerpo_copiado(copiar, taladrado=False):
    def construir(d):
        bloque_base(d)
        copiar(d, d.rootComponent.bRepBodies.item(0))
        if taladrado:
            bloque_taladro(d, 'Agujero', 20, 20, 8, '20 mm', '20 mm')
    return construir


def saliente_reflejado_afuera(d):
    bloque_base(d)
    espejo(d, bloque_caja(d, 'Saliente', 45, 15, 55, 25, '5 mm', _UNION), '70 mm')


CASOS = [
    ('nada', 'caja redondeada', caja_redondeada(0, 1, 2, 3)),
    ('pendiente', 'documento vacío', lambda d: None),
    ('pendiente', 'caja recién cortada', caja_redondeada()),
    ('pendiente', 'dos esquinas redondeadas, faltan dos', caja_redondeada(0, 1)),
    ('pendiente', 'torre aparte', torre_aparte),
    ('pendiente', 'torre aparte y un agujero que atraviesa los dos cuerpos', lambda d: torre_aparte(d, True)),
    ('pendiente', 'patrón de un cuerpo', cuerpo_copiado(lambda d, cuerpo: patron(d, cuerpo, '80 mm'))),
    ('pendiente', 'media pieza reflejada', cuerpo_copiado(espejo)),
    ('pendiente', 'media pieza reflejada y después taladrada', cuerpo_copiado(espejo, True)),
    ('violacion', 'el redondeo no cabe y Fusion lo da por sano (error 15)', con(caja_redondeada(0, 2, 1, 3), caja_y='5 mm')),
    ('violacion', 'el redondeo no cabe y Fusion avisa', con(caja_redondeada(0, 1, 2, 3), caja_y='5 mm')),
    ('violacion', 'redondeo de 16 mm en una caja de 30', con(caja_redondeada(0, 2, 1, 3), radio='16 mm')),
    ('violacion', 'un corte parte la pieza (error 9)', con(c_corte_que_parte, prof_corte='20 mm')),
    ('violacion', 'una unión que no llega a tocar', con(c_tapa_sobre_caja, lado='16 mm')),
    ('violacion', 'bloque partido y, además, una torre aparte', con(bloque_partido_y_torre, prof_corte='20 mm')),
    ('violacion', 'patrón de un corte que parte la pieza', lambda d: patron(d, borde(d), '30 mm')),
    ('violacion', 'reflejo de un corte que parte la pieza', lambda d: espejo(d, borde(d), '15 mm')),
    ('violacion', 'el sólido está dentro de otro componente', en_otro_componente),
]
# Limitación conocida: es un error (una unión que no llega a tocar), pero la simetría no dice qué copió.
CONOCIDO = ('violacion', 'saliente reflejado que cae fuera de la pieza', saliente_reflejado_afuera)


def revisar_caso(esperado, nombre, construir, comun, umbrales):
    d = nuevo_diseno_parametrico()
    try:
        construir(d)
        v = Verificador(comun, umbrales, crear('respaldo'), lambda: d, lambda estado: None, lambda: None,
                        pausa_ms=float('inf'))
        fila = {'caso': nombre, 'esperado': esperado, 'fusion': aviso_de_fusion(d)}
        for clave, tarea in (('modelando', 'revisar'), ('final', 'revision_final')):
            v.encolar(tarea)
            v.atender()
            fila[clave] = {'mensaje': v.estado['mensaje'], 'nivel': v.estado['items'][0]['nivel'] if v.estado['items'] else 'nada',
                           'items': [[i['nivel'], i['texto'], i['veces'], i['operacion']] for i in v.estado['items']]}
        fila['bien'] = fila['modelando']['nivel'] == esperado and \
            fila['final']['nivel'] == ('nada' if esperado == 'nada' else 'violacion')
        return fila
    finally:
        seguro(lambda: d.parentDocument.close(False))


def pendiente_o_error():
    with open(os.path.join(_PROYECTO, 'perfiles', 'haas_referencia.json'), encoding='utf-8') as f:
        umbrales = umbrales_fresado(json.load(f))
    comun = cargar_comun(DEMOS_DIR)
    filas = [revisar_caso(*caso, comun, umbrales) for caso in CASOS + [CONOCIDO]]
    resumen = ['{} {:10} {}: {}{}'.format('ok ' if f['bien'] else 'MAL', f['modelando']['nivel'], f['caso'],
                                          '; '.join(i[1] for i in f['modelando']['items']) or 'sin avisos',
                                          '' if f['fusion'] else '  [Fusion: sano]') for f in filas]
    resumen.append('{} de {} como se espera. El último es una limitación conocida.'.format(
        sum(f['bien'] for f in filas[:-1]), len(CASOS)))
    return {'resumen': resumen, 'casos': filas}


result = pendiente_o_error()
