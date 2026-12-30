"""Demo 23 - Los límites de fresado nuevos, sobre piezas de medidas conocidas.

Cada caso arma una pieza y dice, desde antes, cuánto deben medir sus paredes,
sus roscas y su caja, y qué reglas nuevas deben saltar. Se compara con lo que
leen el extractor y el motor del prototipo, por el mismo camino que el add-in.
Con corregir=true pide consejo para una pieza rota de cada tipo, lo aplica y lo revierte.
Con nist=<n> mide cuánto tarda cada medición en las n piezas de NIST más grandes.

ARGS: corregir=true; nist=3.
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

import threading
from types import SimpleNamespace

import extractor
from agente.modelos import crear
from motor.catalogo import REGLAS as REGLAS_MOTOR, umbrales_fresado
from motor.nucleo import evaluar
from sesion import Verificador, cargar_comun

NUEVAS = {'profundidad_fresa', 'diametro_agujero', 'diametro_agujero_recomendado', 'pared', 'pared_recomendada',
          'altura_pared', 'altura_pared_limite', 'rosca_corta', 'rosca_recomendada', 'recorridos'}


# --------------------------------------------------------------- construir

def bloque(d, x, y, z):
    boceto = _boceto(d, 'Base')
    rectangulo(boceto, 0, 0, x, y)
    return _extruir(d, 'Base', boceto, '-{} mm'.format(z), _NUEVO)


def caja(d, x1, y1, x2, y2, fondo, radio=None):
    boceto = _boceto(d, 'Caja')
    rectangulo(boceto, x1, y1, x2, y2)
    corte = _extruir(d, 'Caja', boceto, '-{} mm'.format(fondo), _CORTE)
    if radio:
        redondear(d.rootComponent, aristas_internas_de(corte, V(0, 0, 1)), '{} mm'.format(radio), 'Redondeo')


def caja_girada(d, cx, cy, largo, ancho, grados, fondo):
    """Caja con centro en (cx, cy), girada."""
    boceto = _boceto(d, 'Girada')
    a = math.radians(grados)
    esquinas = [(cx + u * math.cos(a) - v * math.sin(a), cy + u * math.sin(a) + v * math.cos(a))
                for u, v in ((-largo / 2, -ancho / 2), (largo / 2, -ancho / 2), (largo / 2, ancho / 2), (-largo / 2, ancho / 2))]
    puntos = [P(x / 10, y / 10, 0) for x, y in esquinas]
    lineas = boceto.sketchCurves.sketchLines
    primera = previa = lineas.addByTwoPoints(puntos[0], puntos[1])
    for p in puntos[2:]:
        previa = lineas.addByTwoPoints(previa.endSketchPoint, p)
    lineas.addByTwoPoints(previa.endSketchPoint, primera.startSketchPoint)
    _extruir(d, 'Girada', boceto, '-{} mm'.format(fondo), _CORTE)


def redondo(d, nombre, x, y, diametro, alto, operacion):
    boceto = _boceto(d, nombre)
    boceto.sketchCurves.sketchCircles.addByCenterRadius(P(x / 10, y / 10, 0), diametro / 20)
    return _extruir(d, nombre, boceto, '{} mm'.format(alto), operacion)


def taladro(d, x, y, diametro, fondo, rosca=None, largo=None, abocardado=None):
    boceto = _boceto(d, 'Punto')
    punto = boceto.sketchPoints.add(P(x / 10, y / 10, 0))
    huecos = d.rootComponent.features.holeFeatures
    v = '{} mm'.format
    entrada = huecos.createCounterboreInput(VAL(v(diametro)), VAL(v(abocardado[0])), VAL(v(abocardado[1]))) \
        if abocardado else huecos.createSimpleInput(VAL(v(diametro)))
    entrada.setPositionBySketchPoint(punto)
    entrada.setDistanceExtent(VAL(v(fondo)))
    if rosca:
        entrada.setToTappedHole(rosca)
        if largo:
            entrada.setLengthAndOffset(VAL(v(largo)), VAL('0 mm'))
    return huecos.add(entrada)


def metrica(designacion, interior=True):
    return adsk.fusion.ThreadInfo.create(False, interior, 'ISO Metric profile', designacion,
                                         '6H' if interior else '6g', True)


def roscar(d, extrusion, rosca, largo=None, modelada=False):
    lados = d.rootComponent.features.threadFeatures
    caras = adsk.core.ObjectCollection.create()
    caras.add(next(f for f in extrusion.sideFaces if adsk.core.Cylinder.cast(f.geometry)))
    entrada = lados.createInput(caras, rosca)
    entrada.isModeled = modelada
    if largo:
        entrada.isFullLength = False
        entrada.threadLength = VAL('{} mm'.format(largo))
        entrada.threadOffset = VAL('0 mm')
    return lados.add(entrada)


def rosca_lateral(d):
    """Hueco de 5 x 6 mm que entra por la cara x = 0, con rosca entera."""
    raiz = d.rootComponent
    boceto = _boceto(d, 'Lateral', raiz.yZConstructionPlane)
    centro = boceto.modelToSketchSpace(P(0, 2, -1))
    boceto.sketchCurves.sketchCircles.addByCenterRadius(centro, 0.25)
    roscar(d, _extruir(d, 'Lateral', boceto, '6 mm', _CORTE), metrica('M6x1'))


# ------------------------------------------------------------------- casos

def varios(*pasos):
    def armar(d):
        for paso in pasos:
            paso(d)
    return armar


def con_bloque(x, y, z, *pasos):
    return varios(lambda d: bloque(d, x, y, z), *pasos)


def m6(x, y, fondo, **kw):
    return lambda d: taladro(d, x, y, 5, fondo, metrica('M6x1'), **kw)


# (nombre, construir, {medida: lo que debe dar}, reglas nuevas que deben saltar)
# 'altas' son pares (espesor, alto); 'roscas', pares (diámetro, largo).
CASOS = [
    ('placa lisa de 100 x 60 x 20', con_bloque(100, 60, 20),
     {'pieza': [100, 60, 20], 'pared': None, 'altas': [(60, 20), (100, 20)], 'roscas': []}, set()),
    ('caja a 2 mm del borde, 20 de fondo', con_bloque(40, 30, 30, lambda d: caja(d, 2, 5, 20, 25, 20, 4)),
     {'pared': 2, 'altas': [(2, 20), (5, 20), (5, 20), (20, 20)]}, {'altura_pared'}),
    ('caja a 0.6 mm del borde, 4 de fondo', con_bloque(40, 30, 30, lambda d: caja(d, 0.6, 5, 20, 25, 4, 4)),
     {'pared': 0.6, 'altas': [(0.6, 4), (5, 4), (5, 4), (20, 4)]}, {'pared_recomendada'}),
    ('caja a 0.4 mm del borde, 8 de fondo', con_bloque(40, 30, 30, lambda d: caja(d, 0.4, 5, 20, 25, 8, 4)),
     {'pared': 0.4, 'altas': [(0.4, 8), (5, 8), (5, 8), (20, 8)]}, {'pared', 'altura_pared_limite'}),
    ('nervio de 1.5 entre dos cajas de 15', con_bloque(
        60, 40, 30, lambda d: caja(d, 8, 10, 28, 30, 15), lambda d: caja(d, 29.5, 10, 50, 30, 15)),
     {'pared': 1.5, 'altas': [(1.5, 15), (8, 15), (10, 15), (10, 15), (10, 15), (10, 15), (10, 15)]}, {'altura_pared'}),
    ('nervio de 1.5 girado 30 grados', con_bloque(
        100, 100, 30, lambda d: caja_girada(d, 50, 50, 40, 10, 30, 15),
        lambda d: caja_girada(d, 50 - 11.5 * math.sin(math.radians(30)), 50 + 11.5 * math.cos(math.radians(30)), 40, 10, 30, 15)),
     {'pared': 1.5, 'altas_incluye': (1.5, 15)}, {'altura_pared'}),
    ('tubo de 1 mm de pared y 20 de alto', varios(
        lambda d: redondo(d, 'Tubo', 0, 0, 20, -20, _NUEVO), lambda d: redondo(d, 'Hueco', 0, 0, 18, -20, _CORTE)),
     {'pared': 1, 'altas': []}, set()),   # la altura de una pared curva no se mide: límite conocido
    ('agujeros de 2 y 2.8 mm', con_bloque(
        60, 40, 20, lambda d: taladro(d, 15, 20, 2, 6), lambda d: taladro(d, 45, 20, 2.8, 8)),
     {'pared': None}, {'diametro_agujero', 'diametro_agujero_recomendado'}),
    ('bloque de 800 mm', con_bloque(800, 100, 50), {'pieza': [800, 100, 50]}, {'recorridos'}),
    # sin pedir largo, Fusion deja 2 mm sin roscar al fondo de un taladro ciego
    ('taladro M6 de 12 de fondo, largo de rosca de Fusion', con_bloque(60, 40, 20, m6(30, 20, 12)),
     {'roscas': [(6, 10)]}, {'rosca_recomendada'}),
    ('taladro M6 con 9 de rosca, justo 1.5 diámetros', con_bloque(60, 40, 20, m6(30, 20, 15, largo=9)),
     {'roscas': [(6, 9)]}, {'rosca_recomendada'}),
    ('taladro M6 con 12 de rosca, justo 2 diámetros', con_bloque(60, 40, 20, m6(30, 20, 15, largo=12)),
     {'roscas': [(6, 12)]}, set()),
    ('rosca M6 de 12 que una caja deja en 5', con_bloque(
        60, 40, 20, m6(30, 20, 15, largo=12), lambda d: caja(d, 20, 10, 40, 30, 10, 4)),
     {'roscas': [(6, 5)]}, {'rosca_corta'}),
    ('rosca 1/4-20 UNC de 10', con_bloque(60, 40, 20, lambda d: taladro(
        d, 30, 20, 5, 15, adsk.fusion.ThreadInfo.create(False, True, 'ANSI Unified Screw Threads', '1/4-20 UNC', '2B', True),
        largo=10)), {'roscas': [(6.35, 10)]}, {'rosca_recomendada'}),
    ('rosca M6 en un cuerpo con el eje acostado', con_bloque(60, 40, 20, rosca_lateral), {'roscas': [(6, 6)]}, {'rosca_corta'}),
    ('taladro M6 con 6 de rosca', con_bloque(60, 40, 20, m6(30, 20, 15, largo=6)), {'roscas': [(6, 6)]}, {'rosca_corta'}),
    ('taladro M6 abocardado, 10 de rosca', con_bloque(60, 40, 25, m6(30, 20, 20, largo=10, abocardado=(12, 5))),
     {'roscas': [(6, 10)]}, {'rosca_recomendada'}),
    ('hueco de 5 mm con rosca M6 entera de 10', con_bloque(
        60, 40, 20, lambda d: roscar(d, redondo(d, 'Hueco', 30, 20, 5, -10, _CORTE), metrica('M6x1'))),
     {'roscas': [(6, 10)]}, {'rosca_recomendada'}),
    ('hueco de 5 mm con 6 de rosca M6', con_bloque(
        60, 40, 20, lambda d: roscar(d, redondo(d, 'Hueco', 30, 20, 5, -15, _CORTE), metrica('M6x1'), largo=6)),
     {'roscas': [(6, 6)]}, {'rosca_corta'}),
    ('perno M6 con rosca exterior', con_bloque(
        60, 40, 20, lambda d: roscar(d, redondo(d, 'Perno', 30, 20, 6, 8, _UNION), metrica('M6x1', False))),
     {'roscas': []}, set()),
    ('hueco con rosca M6 modelada', con_bloque(
        60, 40, 20, lambda d: roscar(d, redondo(d, 'Hueco', 30, 20, 5, -10, _CORTE), metrica('M6x1'), modelada=True)),
     {'roscas': [(6, 10)]}, {'rosca_recomendada'}),
]


# --------------------------------------------------------------- corregir

def caja_con_borde(d):
    """Caja de 20 x 20 a 'borde' de la cara x = 0 y con 'fondo'."""
    boceto = _boceto(d, 'Base')
    rectangulo(boceto, 0, 0, 60, 40)
    _extruir(d, 'Base', boceto, '-30 mm', _NUEVO)
    boceto = _boceto(d, 'Caja')
    borde = d.userParameters.itemByName('borde').value * 10
    rectangulo(boceto, borde, 10, borde + 20, 30, ancho='20 mm', alto='20 mm', pos_x='borde', pos_y='10 mm')
    corte = _extruir(d, 'Caja', boceto, '-fondo', _CORTE)
    redondear(d.rootComponent, aristas_internas_de(corte, V(0, 0, 1)), '4 mm', 'Redondeo')


def con_parametros(construir, **valores):
    def armar(d):
        _parametros(d, [(n, v, 'mm') for n, v in valores.items()])
        construir(d)
    return armar


def agujero_con_parametro(d):
    bloque(d, 60, 40, 20)
    taladro(d, 30, 20, 5, 6).holeDiameter.expression = 'd_agujero'


def bloque_con_largo(d):
    boceto = _boceto(d, 'Base')
    rectangulo(boceto, 0, 0, 800, 100, ancho='largo', alto='100 mm', anclar_origen=True)
    _extruir(d, 'Base', boceto, '-50 mm', _NUEVO)


# (regla, construir, parámetros que sirven; None si es una cota de la operación, sin nombre propio)
CORRECCIONES = [
    ('pared', con_parametros(caja_con_borde, borde='0.4 mm', fondo='4 mm'), {'borde'}),
    ('altura_pared_limite', con_parametros(caja_con_borde, borde='1 mm', fondo='18 mm'), {'borde', 'fondo'}),
    ('diametro_agujero', con_parametros(agujero_con_parametro, d_agujero='2 mm'), {'d_agujero'}),
    ('recorridos', con_parametros(bloque_con_largo, largo='800 mm'), {'largo'}),
    ('rosca_corta', con_bloque(60, 40, 20, m6(30, 20, 15, largo=6)), None),
    ('rosca_corta', con_bloque(60, 40, 20, lambda d: roscar(
        d, redondo(d, 'Hueco', 30, 20, 5, -15, _CORTE), metrica('M6x1'), largo=6)), None),
]


def corregir(regla, construir, sirven, comun, umbrales):
    d, fila, v = nuevo_diseno_parametrico(), {'regla': regla, 'malos': []}, None
    try:
        construir(d)
        antes, hay = huella_del_diseno(d), threading.Event()
        v = Verificador(comun, umbrales, crear('respaldo'), lambda: d, lambda estado: None, hay.set, pausa_ms=float('inf'))

        def hacer(tarea, **datos):
            v.encolar(tarea, **datos)
            v.atender()
        hacer('revisar')
        i = next((n for n, x in enumerate(v.estado['items']) if x['regla'] == regla), None)
        if i is None:
            fila['malos'].append('no detectada: {}'.format(v.estado['mensaje']))
            return fila
        fila['item'] = v.estado['items'][i]
        inicio = time.perf_counter()
        hacer('aconsejar', revision=v.estado['revision'], i=i)
        limite = time.time() + 20
        while v.estado['consejo']['fase'] == 'pensando' and time.time() < limite:
            hay.wait(0.05)
            hay.clear()
            v.atender()
        fila['ms'], fila['consejo'] = round((time.perf_counter() - inicio) * 1000), dict(v.estado['consejo'])
        if fila['consejo']['fase'] != 'propuesta':
            fila['malos'].append('sin propuesta: ' + fila['consejo']['texto'])
        elif sirven and fila['consejo']['parametro'] not in sirven:
            fila['malos'].append('propuso ' + fila['consejo']['parametro'])
        else:
            hacer('aplicar', revision=v.estado['revision'])
            fila['despues'] = [[x['regla'], x['nivel']] for x in v.estado['items']]
            if any(x[0] == regla for x in fila['despues']):
                fila['malos'].append('sigue después de aplicar')
            hacer('revertir')
        if huella_del_diseno(d) != antes:
            fila['malos'].append('la pieza no volvió a ser la misma')
        return fila
    except Exception as error:
        fila['malos'].append(str(error).splitlines()[0])
        fila['traza'] = traceback.format_exc()
        return fila
    finally:
        if v:
            v.cerrar()
        seguro(lambda: d.parentDocument.close(False))


# ------------------------------------------------------------------- medir

def leido(ctx):
    paredes = [p['espesor_mm'] for p in ctx['paredes']]
    return {'pieza': ctx['pieza_mm'], 'pared': paredes[0] if paredes else None,
            'altas': sorted((p['espesor_mm'], p['altura_mm']) for p in ctx['paredes_altas']),
            'roscas': sorted((r['diametro_mm'], r['largo_mm']) for r in ctx['roscas'])}


def igual(a, b):
    if a is None or b is None:
        return a is b
    if isinstance(b, (list, tuple)):
        return len(a) == len(b) and all(igual(x, y) for x, y in zip(a, b))
    return abs(a - b) < 0.01


def revisar_caso(nombre, construir, esperado, reglas, comun, umbrales):
    d = nuevo_diseno_parametrico()
    try:
        construir(d)
        ctx = extractor.extraer(d, comun)
        res = evaluar(ctx, REGLAS_MOTOR, umbrales)
        visto, malos = leido(ctx), []
        for clave, valor in esperado.items():
            if clave == 'altas_incluye':
                if not any(igual(p, valor) for p in visto['altas']):
                    malos.append('altas: falta {} en {}'.format(valor, visto['altas']))
            elif not igual(visto[clave], sorted(valor) if clave in ('altas', 'roscas') else valor):
                malos.append('{}: {} y no {}'.format(clave, visto[clave], valor))
        saltan = {v.regla.id for v in res.violaciones} & NUEVAS
        if saltan != reglas:
            malos.append('reglas: {} y no {}'.format(sorted(saltan), sorted(reglas)))
        malos += ['no corrió {}'.format(f) for f in res.fallos]
        return {'caso': nombre, 'malos': malos, 'leido': visto, 'no_medido': ctx['no_medido'],
                'todas': [v.texto() for v in res.violaciones], 'fusion': aviso_de_fusion(d)}
    except Exception as error:
        return {'caso': nombre, 'malos': ['no se pudo armar o leer: ' + str(error).splitlines()[0]],
                'leido': None, 'no_medido': [], 'todas': [], 'fusion': [], 'traza': traceback.format_exc()}
    finally:
        seguro(lambda: d.parentDocument.close(False))


def tiempos_nist(cuantas, comun, umbrales):
    carpeta = os.path.join(DEMOS_DIR, 'referencias', 'nist', 'step', 'NIST-PMI-STEP-Files', 'AP203 geometry only')
    archivos = sorted((f for f in os.listdir(carpeta) if f.lower().endswith('.stp')),
                      key=lambda f: -os.path.getsize(os.path.join(carpeta, f)))
    filas, arriba = [], vector_unitario((0, 0, 1))
    for archivo in archivos[:cuantas]:
        doc = APP.importManager.importToNewDocument(
            APP.importManager.createSTEPImportOptions(os.path.join(carpeta, archivo)))
        try:
            diseno = adsk.fusion.Design.cast(doc.products.itemByProductType('DesignProductType'))
            cuerpo = max((b for k in diseno.allComponents for b in k.bRepBodies if b.isSolid), key=lambda b: b.volume)
            crono = Crono()
            with crono.medir('pared'):
                comun.separacion_minima(cuerpo, extractor.PARED_INTERES_MM / 10)
            with crono.medir('altura'):
                altas = comun.paredes_verticales(cuerpo, arriba)
            pieza = SimpleNamespace(timeline=diseno.timeline, allComponents=diseno.allComponents, rootComponent=
                                    SimpleNamespace(bRepBodies=[cuerpo], features=diseno.rootComponent.features))
            with crono.medir('extraer_todo'):
                ctx = extractor.extraer(pieza, comun)
            res, conteo = evaluar(ctx, REGLAS_MOTOR, umbrales), {}
            for v in res.violaciones:
                conteo[v.regla.id] = conteo.get(v.regla.id, 0) + 1
            filas.append({'pieza': archivo[:14], 'caras': cuerpo.faces.count, 'ms': crono.ms, 'altas': len(altas),
                          'conteo': conteo, 'no_medido': ctx['no_medido'],
                          'nuevas': [v.resumen() for v in res.violaciones if v.regla.id in NUEVAS]})
        finally:
            seguro(lambda: doc.close(False))
    return filas


def limites_fresado():
    with open(os.path.join(_PROYECTO, 'perfiles', 'haas_referencia.json'), encoding='utf-8') as f:
        umbrales = umbrales_fresado(json.load(f))
    comun = cargar_comun(DEMOS_DIR)
    if ARGS.get('nist'):
        filas = tiempos_nist(int(ARGS['nist']), comun, umbrales)
        return {'resumen': ['{pieza} ({caras} caras)  ms {ms}  {conteo}  sin medir {no_medido}'.format(**f) for f in filas],
                'piezas': filas}
    if ARGS.get('corregir'):
        filas = [corregir(*caso, comun, umbrales) for caso in CORRECCIONES]
        return {'resumen': ['{} {}: {}  {} ms  queda {}'.format(
            'MAL' if f['malos'] else 'ok ', f['regla'], '; '.join(f['malos']) or f['consejo']['texto'], f.get('ms'),
            f.get('despues')) for f in filas], 'correcciones': filas}
    filas = [revisar_caso(*caso, comun, umbrales) for caso in CASOS]
    resumen = []
    for f in filas:
        resumen.append('{} {}'.format('MAL' if f['malos'] else 'ok ', f['caso']))
        resumen += ['      ' + m for m in f['malos']] + ['      sin medir: {operacion} ({motivo})'.format(**n) for n in f['no_medido']]
    resumen.append('{} de {} como se espera'.format(sum(not f['malos'] for f in filas), len(filas)))
    return {'resumen': resumen, 'casos': filas}


result = limites_fresado()
