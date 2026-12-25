"""Demo 21 - Avisos pasajeros: los que salen mientras se modela y se van solos.

Revisar tras cada operación tiene un costo: una caja recién cortada tiene las
esquinas vivas hasta que se redondea, y el verificador las marca aunque el
diseñador ya pensara redondearlas. Aquí se arman piezas que terminan sanas,
así que todo aviso que salga en el camino es pasajero, y se anota de qué regla
es y cuántas operaciones tarda en irse.

Revisa el Verificador del add-in (prototipo/sesion.py), no una copia, de dos
maneras: en vivo, al terminar cada operación, y después reproduciendo el
historial con el marcador. Si coinciden, lo segundo sirve para piezas ajenas,
de las que solo se tiene el archivo.

El resultado depende del orden en que se modela, así que cada pieza se arma:
  en el boceto  con las esquinas ya dibujadas redondas;
  enseguida     redondeando cada caja apenas se corta;
  al final      con los redondeos al final, como pide la estrategia RMS y en
                la línea de lo que aconseja Autodesk (fuentes en el README);
  por cuerpos   (solo la brida) con la torre como otro cuerpo que se une al final;
  al azar       en hasta 12 de los demás órdenes posibles, para no depender
                de los que elegí.
Como contraste, la semilla de la demo 01, que tiene defectos de verdad.

ARGS: pieza=soporte|tapa|brida|semilla (sin nada, todas);
      actual=true reproduce el diseño abierto: mueve el marcador y lo devuelve.
      Con salida=<nombre> (de puente.py) no pisa los datos de las piezas propias.
Escribe: documentos nuevos que cierra sin guardar.
"""

import json
import os
import random
import sys
from functools import partial
from itertools import permutations
from typing import TYPE_CHECKING

if TYPE_CHECKING:  # Solo para el editor; dentro de Fusion estos nombres los inyecta puente.py.
    from entorno_fusion import *

_PROYECTO = os.path.dirname(DEMOS_DIR)
if os.path.join(_PROYECTO, 'prototipo') not in sys.path:
    sys.path.insert(0, os.path.join(_PROYECTO, 'prototipo'))
for _m in [m for m in sys.modules if m.split('.')[0] in ('motor', 'agente', 'extractor', 'sesion', 'pasajeros')]:
    del sys.modules[_m]  # Fusion no se reinicia entre corridas: vuelve a leer los archivos

from agente.modelos import crear
from motor.catalogo import umbrales_fresado
from pasajeros import aviso, seguir, vida
from sesion import Verificador, cargar_comun

with open(os.path.join(_PROYECTO, 'perfiles', 'haas_referencia.json'), encoding='utf-8') as _perfil:
    UMBRALES = umbrales_fresado(json.load(_perfil))
COMUN = cargar_comun(DEMOS_DIR)
AL_AZAR = 12

# Bloque (largo, ancho, alto) y operaciones, en mm, con la cara superior en z = 0. Sanas para haas_referencia.
#   caja: esquinas x1 y1 x2 y2, fondo, radio (None: abierta, sin esquinas)    agujeros: diámetro, centros (pasantes)
#   torre: diámetro, alto, centro
PIEZAS_SANAS = {
    'soporte': ((100, 60, 20), [  # las medidas del soporte de la demo 08
        ('caja', 'Caja', (25, 15, 75, 45), 10, 4),
        ('agujeros', 'Agujeros', 6, [(10, 10), (90, 10), (10, 50), (90, 50)])]),
    'tapa': ((120, 80, 20), [
        ('caja', 'Hueco', (15, 15, 105, 65), 10, 5),
        ('caja', 'Asiento', (40, 28, 80, 52), 16, 4),     # un escalón dentro del hueco
        ('caja', 'Salida', (100, 34, 125, 46), 8, None),  # del hueco hacia afuera
        ('agujeros', 'Tornillos', 6, [(8, 8), (112, 8), (8, 72), (112, 72)])]),
    'brida': ((100, 100, 15), [
        ('torre', 'Torre', 50, 20, (50, 50)),
        ('agujeros', 'Paso', 30, [(50, 50)]),
        ('caja', 'AlivioA', (6, 25, 20, 75), 8, 4),
        ('caja', 'AlivioB', (80, 25, 94, 75), 8, 4),
        ('agujeros', 'Tornillos', 8, [(10, 10), (90, 10), (10, 90), (90, 90)])]),
}
TRAS = {'Paso': 'Torre'}  # al revés, la torre taparía el agujero y sería otra pieza


# ------------------------------------------------------------ construcción

def _caja(diseno, nombre, _, esquinas, fondo, radio, dibujada=False):
    boceto = _boceto(diseno, nombre)
    rectangulo(boceto, *esquinas)
    if dibujada:
        lados = list(boceto.sketchCurves.sketchLines)
        for a, b in zip(lados, lados[1:] + lados[:1]):
            boceto.sketchCurves.sketchArcs.addFillet(a, a.endSketchPoint.geometry, b, b.startSketchPoint.geometry,
                                                     radio / 10.0)
    return _extruir(diseno, nombre, boceto, '-{} mm'.format(fondo), _CORTE)


def _redondeo(diseno, nombre, hechas, caja, radio):
    return redondear(diseno.rootComponent, aristas_internas_de(hechas[caja], V(0, 0, 1)), '{} mm'.format(radio), nombre)


def _agujeros(diseno, nombre, _, diametro, centros):
    boceto = _boceto(diseno, nombre)
    for x, y in centros:
        boceto.sketchCurves.sketchCircles.addByCenterRadius(P(x / 10.0, y / 10.0, 0), diametro / 20.0)
    perfiles = adsk.core.ObjectCollection.create()
    for perfil in boceto.profiles:
        perfiles.add(perfil)
    extrusiones = diseno.rootComponent.features.extrudeFeatures
    entrada = extrusiones.createInput(perfiles, _CORTE)
    entrada.setSymmetricExtent(VAL('40 mm'), False)  # a los dos lados: atraviesa también la torre
    nueva = extrusiones.add(entrada)
    nueva.name = nombre
    return nueva


def _torre(diseno, nombre, _, diametro, alto, centro, operacion=_UNION):
    boceto = _boceto(diseno, nombre)
    boceto.sketchCurves.sketchCircles.addByCenterRadius(P(centro[0] / 10.0, centro[1] / 10.0, 0), diametro / 20.0)
    return _extruir(diseno, nombre, boceto, '{} mm'.format(alto), operacion)


def _unir(diseno, nombre, _):
    primero, *resto = diseno.rootComponent.bRepBodies
    otros = adsk.core.ObjectCollection.create()
    for cuerpo in resto:
        otros.add(cuerpo)
    uniones = diseno.rootComponent.features.combineFeatures
    nueva = uniones.add(uniones.createInput(primero, otros))
    nueva.name = nombre
    return nueva


HACER = {'caja': _caja, 'caja dibujada': partial(_caja, dibujada=True), 'redondeo': _redondeo, 'agujeros': _agujeros,
         'torre': _torre, 'torre aparte': partial(_torre, operacion=_NUEVO), 'unir': _unir}


def construir(diseno, bloque, orden):
    """Generador: hace una operación por vez, para poder revisar entre una y otra."""
    boceto, hechas = _boceto(diseno, 'Bloque'), {}
    rectangulo(boceto, 0, 0, bloque[0], bloque[1])
    _extruir(diseno, 'Bloque', boceto, '-{} mm'.format(bloque[2]), _NUEVO)
    yield
    for tipo, nombre, *datos in orden:
        hechas[nombre] = HACER[tipo](diseno, nombre, hechas, *datos)
        yield


def ordenes(pieza):
    """{nombre del orden: [operaciones]}. Todos terminan en la misma pieza."""
    operaciones = PIEZAS_SANAS[pieza][1]
    redondeo = {op[1]: ('redondeo', 'Redondeo' + op[1], op[1], op[4])
                for op in operaciones if op[0] == 'caja' and op[4]}
    fijos = {
        'en el boceto': [('caja dibujada',) + op[1:] if op[1] in redondeo else op for op in operaciones],
        'enseguida': [x for op in operaciones for x in (op, redondeo.get(op[1])) if x],
        'al final': operaciones + list(redondeo.values()),
    }
    if pieza == 'brida':
        fijos['por cuerpos'] = [('torre aparte',) + op[1:] if op[0] == 'torre' else op for op in fijos['enseguida']]
        fijos['por cuerpos'].append(('unir', 'Unir'))
    tras = dict({r[1]: caja for caja, r in redondeo.items()}, **TRAS)

    def posible(orden):
        lugar = {op[1]: i for i, op in enumerate(orden)}
        return all(lugar[a] > lugar[b] for a, b in tras.items() if a in lugar)
    otros = [list(o) for o in permutations(fijos['al final']) if posible(o) and list(o) not in fijos.values()]
    elegidos = random.Random(21).sample(otros, min(AL_AZAR, len(otros)))
    return dict(fijos, **{'al azar {}'.format(i): o for i, o in enumerate(elegidos, 1)})


# ---------------------------------------------------------------- medición

def revisor(diseno):
    """El Verificador del add-in, sin panel. Devuelve una función que hace lo que él hace tras cada comando y
    entrega lo que quedaría en pantalla."""
    v = Verificador(COMUN, UMBRALES, crear('respaldo'), lambda: diseno, lambda estado: None, lambda: None,
                    pausa_ms=float('inf'))  # si pasara a manual, los pasos siguientes repetirían avisos viejos
    evaluar_de_verdad, vistos = v._evaluar, []

    def espiar(d):
        ctx, res = evaluar_de_verdad(d)
        vistos[:] = [aviso(x) for x in res.violaciones]
        return ctx, res
    v._evaluar = espiar

    def revisar():
        v.quiza_cambio()
        v.atender()
        if v.estado['mensaje'].startswith('Error') or 'No corrieron' in v.estado['mensaje']:
            raise RuntimeError(v.estado['mensaje'])
        return {'mensaje': v.estado['mensaje'], 'ms': v.estado['ms'], 'avisos': list(vistos)}
    return revisar


def reproducir(diseno):
    """Mueve el marcador desde el documento vacío hasta donde estaba, revisa en cada posición y sigue cada aviso."""
    historial = diseno.timeline
    final = historial.markerPosition
    items = [historial.item(i) for i in range(final)]
    nombres = ['(documento vacío)'] + [x.name for x in items]
    es_operacion = [False] + [adsk.fusion.Feature.cast(seguro(lambda: x.entity)) is not None for x in items]
    revisar, pasos = revisor(diseno), []
    try:
        for n in range(final + 1):
            historial.markerPosition = n
            pasos.append(dict(revisar(), con=nombres[n], es_operacion=es_operacion[n]))
    finally:
        historial.markerPosition = final
    avisos = {}
    for a in seguir([p['avisos'] for p in pasos]):  # las cuatro esquinas de una caja son un aviso en cuatro lugares
        avisos.setdefault((tuple(a['reglas']), a['clave'], a['desde'], a['hasta']), []).append(a)
    return {'pasos': pasos, 'avisos': [
        {'reglas': list(reglas), 'clave': clave, 'lugares': len(lugares), 'desde': desde, 'hasta': hasta,
         'sale_con': nombres[desde], 'se_va_con': hasta and nombres[hasta], 'vida': vida(lugares[0], es_operacion)}
        for (reglas, clave, desde, hasta), lugares in avisos.items()]}


def mismos(a, b):
    def clave(registro):
        return sorted((x['regla'], x['medido'], x['umbral'], str(x['clave'])) for x in registro['avisos'])
    return clave(a) == clave(b)


def medir_pieza(pieza, nombre, orden):
    diseno = nuevo_diseno_parametrico()
    try:
        revisar, vivo = revisor(diseno), {}
        for _ in construir(diseno, PIEZAS_SANAS[pieza][0], orden):
            vivo[diseno.timeline.markerPosition] = revisar()
        r = reproducir(diseno)
        return dict(r, pieza=pieza, orden=nombre, huella=huella_del_diseno(diseno), fusion=aviso_de_fusion(diseno),
                    momentos=len(vivo), coinciden=sum(mismos(x, r['pasos'][n]) for n, x in vivo.items()))
    finally:
        seguro(lambda: diseno.parentDocument.close(False))


def medir_semilla():
    ruta = os.path.join(DEMOS_DIR, '01_semilla_manufactura.py')
    with open(ruta, encoding='utf-8') as f:
        exec(compile(f.read(), ruta, 'exec'), dict(globals()))  # la construye en un documento nuevo
    diseno = diseno_activo()
    try:
        return dict(reproducir(diseno), pieza='semilla', orden='con defectos')
    finally:
        seguro(lambda: diseno.parentDocument.close(False))


# ----------------------------------------------------------------- resumen

def es_inicio(a):
    """«No hay cuerpo» sale en toda pieza antes del primer sólido: se cuenta aparte."""
    return a['clave'] == 'sin_cuerpo'


def puede_faltar_terminar(a):
    """Esquina sin redondear, documento vacío o cuerpos sin unir: no se sabe si es un error o si falta hacerlo."""
    return a['clave'] in ('sin_cuerpo', 'cuerpos_de_mas') or (a['medida'] == 'radios_internos' and a['medido'] == 0)


def que_es(a):
    return ' > '.join(a['reglas']) + (' ({})'.format(a['clave']) if a['reglas'][0] == 'topologia' else '')


def linea(a):
    return '      {} x{}: sale con {}'.format(que_es(a), a['lugares'], a['sale_con']) + (
        ', se va con {} ({} op.)'.format(a['se_va_con'], a['vida']) if a['hasta'] else ' y se queda')


def describir(f):
    pasajeros = [a for a in f['avisos'] if a['hasta'] and not es_inicio(a)]
    con_cuerpo = [n for n, p in enumerate(f['pasos']) if not any(x['clave'] == 'sin_cuerpo' for x in p['avisos'])]
    f['pasajeros'] = len(pasajeros)
    f['pasos_con_cuerpo'] = len(con_cuerpo)
    f['pasos_con_pasajeros'] = sum(any(a['desde'] <= n < a['hasta'] for a in pasajeros) for n in con_cuerpo)
    f['quedan'] = sum(a['lugares'] for a in f['avisos'] if not a['hasta'])
    f['ms_max'] = max(p['ms'] for p in f['pasos'])
    otros = seguir([[a for a in p['avisos'] if not puede_faltar_terminar(a)] for p in f['pasos']])
    f['sin_lo_que_puede_faltar'] = {'pasajeros': sum(a['hasta'] is not None for a in otros),
                                    'quedan': sum(a['hasta'] is None for a in otros)}
    texto = ('{pieza}, {orden}: {pasajeros} pasajeros, en pantalla en {pasos_con_pasajeros} de {pasos_con_cuerpo} '
             'pasos; al final quedan {quedan}; revisar {ms_max} ms máx.').format(**f)
    if 'momentos' in f:
        texto += '; en vivo igual en {coinciden} de {momentos}'.format(**f)
    return texto


def totales(filas):
    resumen = []
    for grupo in ('en el boceto', 'enseguida', 'al final', 'por cuerpos', 'al azar'):
        fs = [f for f in filas if f['orden'].startswith(grupo)]
        if not fs:
            continue
        pasajeros = [a for f in fs for a in f['avisos'] if a['hasta'] and not es_inicio(a)]
        vidas, reglas = sorted(a['vida'] for a in pasajeros), {}
        for a in pasajeros:
            reglas[que_es(a)] = reglas.get(que_es(a), 0) + 1
        resumen.append('{}: {} armados, {} avisos pasajeros {}; en pantalla en {} de {} pasos; vida en operaciones {}; '
                       'si esperara 1, 2 o 3 operaciones quedarían {}'.format(
                           grupo.upper(), len(fs), len(vidas), reglas or '', sum(f['pasos_con_pasajeros'] for f in fs),
                           sum(f['pasos_con_cuerpo'] for f in fs), vidas,
                           [sum(v > n for v in vidas) for n in (1, 2, 3)]))
    return resumen


def avisos_pasajeros():
    if ARGS.get('actual'):
        diseno = diseno_activo()
        with grupos_abiertos(diseno):
            fila = dict(reproducir(diseno), pieza=diseno.parentDocument.name, orden='tal como está')
        return {'resumen': [describir(fila)] + [linea(a) for a in fila['avisos']], 'filas': [fila]}
    filas = []
    for pieza in PIEZAS_SANAS:
        if ARGS.get('pieza', pieza) == pieza:
            filas += [medir_pieza(pieza, nombre, orden) for nombre, orden in ordenes(pieza).items()]
    sanas = list(filas)
    if ARGS.get('pieza', 'semilla') == 'semilla':
        filas.append(medir_semilla())
    resumen = []
    for f in filas:
        resumen.append(describir(f))
        if not f['orden'].startswith('al azar'):  # el detalle de esos queda en el JSON
            resumen += [linea(a) for a in f['avisos'] if not es_inicio(a)]
        if f in sanas and (f['quedan'] or f['fusion']):
            resumen.append('      NO TERMINA SANA: {}'.format(f['fusion'] or f['pasos'][-1]['mensaje']))
    resumen += totales(sanas)
    finales = {}
    for f in sanas:
        finales.setdefault(f['pieza'], set()).add(tuple(round(x, 1) for x in f['huella']))
    resumen.append('Piezas finales distintas (debe ser 1): {}'.format({p: len(h) for p, h in finales.items()}))
    resumen.append('«No hay cuerpo» al empezar: en {} de {}'.format(
        sum(any(es_inicio(a) for a in f['avisos']) for f in filas), len(filas)))
    resumen.append('Sin contar lo que quizá solo falta terminar (esquina viva, documento vacío, cuerpos sin unir): '
                   'avisos pasajeros en {} de {} armados sanos{}'.format(
                       sum(f['sin_lo_que_puede_faltar']['pasajeros'] > 0 for f in sanas), len(sanas),
                       ''.join('; en la {pieza} se verían antes de terminar {n} de {quedan} lugares'.format(
                           n=f['sin_lo_que_puede_faltar']['quedan'], **f) for f in filas if f['pieza'] == 'semilla')))
    return {'resumen': resumen, 'filas': filas}


result = avisos_pasajeros()
