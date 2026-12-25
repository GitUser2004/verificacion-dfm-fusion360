"""Demo 20 - ¿Los mismos parámetros dan siempre la misma pieza?

En la demo 18, el soporte con caja_y = 5 mm y r_caja = 4 mm (dos radios de 4 no
caben en 5) quedó unas veces con 2 esquinas vivas y otras con 4.
  paso=caminos (por defecto): llega a esos mismos valores por caminos
    distintos, varias veces, y anota qué entrega Fusion y qué dice de la salud.
  paso=barrido: cambia un parámetro, como en la demo 08, y recalcula todo
    varias veces. Si la huella o la salud varían, Fusion no es repetible ahí.
  paso=orden: construye la caja eligiendo las cuatro aristas del redondeo en
    los 24 órdenes posibles y luego la angosta a 5 mm.
  paso=aviso: lleva a 0 un parámetro que el boceto no puede cumplir, y
    compara lo que dice el parámetro con lo que mide el boceto, antes y
    después de recalcular todo.

ARGS: paso, veces=3 (caminos) u 8 (recálculos del barrido),
      pieza=eje|soporte|impreso (barrido).
Escribe: documentos nuevos que cierra sin guardar.
"""

from itertools import permutations
from typing import TYPE_CHECKING

if TYPE_CHECKING:  # Solo para el editor; dentro de Fusion estos nombres los inyecta puente.py.
    from entorno_fusion import *

# (parámetro, valores): los de las inyecciones y los valores degenerados de la demo 08.
CAMBIOS = {
    'eje': [('r_hombro', ['0.1 mm']), ('ranura_ancho', ['0.6 mm']), ('d3', ['12 mm']), ('d_agujero', ['19.4 mm', '19.99 mm', '20 mm', '22 mm']),
            ('prof_agujero', ['60 mm']), ('l3', ['700 mm']), ('ranura_prof', ['14.9 mm', '14.999 mm', '15 mm']),
            ('d2', ['30 mm', '29 mm']), ('l2', ['0.001 mm', '0 mm'])],
    'soporte': [('r_caja', ['1 mm', '14.9 mm', '15 mm', '16 mm']), ('caja_prof', ['19.5 mm', '19.999 mm', '20 mm']), ('d_agujero', ['1.5 mm']),
                ('margen_agujero', ['3.2 mm', '3.01 mm', '3 mm', '2.5 mm']), ('paso_x', ['86.8 mm', '87 mm', '90 mm']),
                ('caja_x', ['74 mm', '80 mm', '7 mm']), ('caja_y', ['8 mm', '7 mm', '5 mm'])],
    'impreso': [('ang_voladizo', ['60 deg', '89 deg', '0 deg', '-30 deg']), ('ventana_ancho', ['12 mm', '20 mm', '31.9 mm', '32 mm', '40 mm']),
                ('nervio_esp', ['0.3 mm', '0.001 mm', '0 mm']), ('d_pin', ['1 mm']), ('d_horizontal', ['12 mm']),
                ('pared_alto', ['300 mm']), ('pared_esp', ['0.3 mm', '0.001 mm'])],
}

CAMINOS = {
    'directo 30 -> 5': [('caja_y', '5 mm')],
    'por pasos 30 -> 12 -> 8 -> 5': [('caja_y', '12 mm'), ('caja_y', '8 mm'), ('caja_y', '5 mm')],
    'desde abajo 30 -> 3 -> 5': [('caja_y', '3 mm'), ('caja_y', '5 mm')],
    'radio al final': [('r_caja', '1 mm'), ('caja_y', '5 mm'), ('r_caja', '4 mm')],
    'ida y vuelta 30 -> 5 -> 30 -> 5': [('caja_y', '5 mm'), ('caja_y', '30 mm'), ('caja_y', '5 mm')],
    'directo, tras medir la pieza': [('medir', None), ('caja_y', '5 mm')],
    'directo, y recalcular todo': [('caja_y', '5 mm'), ('recalcular', None)],
}


def foto_de(diseno):
    cuerpo = cuerpo_principal(diseno)
    vivas, _ = revisar_esquinas_vivas(cuerpo, V(0, 0, 1), {'radio_herr_mm': 0})
    cortes = revisar_cavidades_por_operacion(diseno, V(0, 0, 1), {'relacion_max': 1e9})[1]['cavidades']
    return {'huella': huella_del_diseno(diseno), 'esquinas_vivas': len(vivas),
            'paredes_de_la_caja': len(next(c['caras'] for c in cortes if c['operacion'] == 'Caja')),
            'radios': sum(1 for f in cuerpo.faces if (info_cilindro(f, V(0, 0, 1)) or {}).get('concava')
                          and (info_cilindro(f, V(0, 0, 1))['fraccion'] or 1) < 0.95),
            'fusion': aviso_de_fusion(diseno)}


def recorrer_camino(pasos):
    diseno = nuevo_diseno_parametrico()
    try:
        construir_soporte(diseno)
        for nombre, valor in pasos:
            if nombre == 'medir':
                foto_de(diseno)
            elif nombre == 'recalcular':
                diseno.computeAll()
            else:
                diseno.userParameters.itemByName(nombre).expression = valor
        return foto_de(diseno)
    except Exception:
        return {'error': traceback.format_exc()}
    finally:
        seguro(lambda: diseno.parentDocument.close(False))


def misma_receta():
    filas, resumen = [], []
    for camino, pasos in CAMINOS.items():
        for n in range(int(ARGS.get('veces', 3))):
            filas.append(dict(recorrer_camino(pasos), camino=camino, vez=n + 1))
    for f in filas:
        resumen.append('{:34} #{}  {}'.format(f['camino'], f['vez'], f.get('error') or
                       '{esquinas_vivas} vivas, {paredes_de_la_caja} paredes, {radios} radios, {huella}  Fusion: {f}'.format(
                           f='; '.join(f['fusion']) or 'sano', **{k: v for k, v in f.items() if k != 'f'})))
    distintas = sorted({(f['esquinas_vivas'], f['paredes_de_la_caja'], tuple(f['huella'])) for f in filas if 'huella' in f})
    resumen.append('{} geometrías distintas con los mismos parámetros: {}'.format(len(distintas), distintas))
    return {'resumen': resumen, 'filas': filas}


def repetir_recalculo(pieza, parametro, valor, veces):
    diseno = nuevo_diseno_parametrico()
    fila = {'pieza': pieza, 'parametro': parametro, 'valor': valor, 'ms': []}
    try:
        PIEZAS[pieza][1](diseno)
        diseno.userParameters.itemByName(parametro).expression = valor
        fotos = [(huella_del_diseno(diseno), tuple(aviso_de_fusion(diseno)))]
        for _ in range(veces):
            inicio = time.perf_counter()
            diseno.computeAll()
            fila['ms'].append(round((time.perf_counter() - inicio) * 1000, 1))
            fotos.append((huella_del_diseno(diseno), tuple(aviso_de_fusion(diseno))))
        fila['fotos'] = [{'huella': h, 'fusion': f, 'veces': fotos.count((h, f))} for h, f in dict.fromkeys(fotos)]
    except Exception as error:
        fila['error'] = str(error).splitlines()[0]
    finally:
        seguro(lambda: diseno.parentDocument.close(False))
    return fila


def barrido():
    veces = int(ARGS.get('veces', 8))
    filas = [repetir_recalculo(p, n, v, veces) for p, cambios in CAMBIOS.items() if ARGS.get('pieza', p) == p
             for n, valores in cambios for v in valores]
    buenas = [f for f in filas if 'error' not in f]
    resumen = []
    for f in buenas:
        if len(f['fotos']) > 1:
            resumen.append('{pieza} {parametro} = {valor}: {n} resultados distintos'.format(n=len(f['fotos']), **f))
            resumen += ['     {veces} veces {huella}  Fusion: {f}'.format(f='; '.join(x['fusion']) or 'sano', **x) for x in f['fotos']]
    resumen += ['{pieza} {parametro} = {valor}: ERROR {error}'.format(**f) for f in filas if 'error' in f]
    ms = [m for f in buenas for m in f['ms']]
    resumen.append('{} cambios, {} recálculos cada uno: {} no repetibles; Fusion avisa en {}. Recalcular todo: {} a {} ms'.format(
        len(buenas), veces, sum(len(f['fotos']) > 1 for f in buenas),
        sum(any(x['fusion'] for x in f['fotos']) for f in buenas), min(ms), max(ms)))
    return {'resumen': resumen, 'filas': filas}


def con_orden(orden):
    """La caja del soporte, sola, con las aristas del redondeo en el orden dado (0 a 3, por posición)."""
    diseno = nuevo_diseno_parametrico()
    try:
        raiz = diseno.rootComponent
        diseno.userParameters.add('caja_y', VAL('30 mm'), 'mm', '')
        extrusiones, op = raiz.features.extrudeFeatures, adsk.fusion.FeatureOperations
        base = raiz.sketches.add(raiz.xYConstructionPlane)
        rectangulo(base, 0, 0, 100, 60, ancho='100 mm', alto='60 mm', anclar_origen=True)
        extrusiones.addSimple(base.profiles.item(0), VAL('-20 mm'), op.NewBodyFeatureOperation)
        boceto = raiz.sketches.add(raiz.xYConstructionPlane)
        rectangulo(boceto, 25, 15, 75, 45, ancho='50 mm', alto='caja_y', pos_x='25 mm', pos_y='(60 mm - caja_y)/2')
        caja = extrusiones.addSimple(boceto.profiles.item(0), VAL('-10 mm'), op.CutFeatureOperation)
        caja.name = 'Caja'
        aristas = sorted(aristas_internas_de(caja, V(0, 0, 1)), key=lambda a: (round(a.pointOnEdge.x, 4), round(a.pointOnEdge.y, 4)))
        elegidas = adsk.core.ObjectCollection.create()
        for i in orden:
            elegidas.add(aristas[i])
        redondear(raiz, elegidas, '4 mm', 'Redondeo')
        antes = huella_del_diseno(diseno)
        diseno.userParameters.itemByName('caja_y').expression = '5 mm'
        return {'orden': orden, 'antes': antes, 'huella': huella_del_diseno(diseno), 'fusion': aviso_de_fusion(diseno)}
    except Exception as error:
        return {'orden': orden, 'error': str(error).splitlines()[0]}
    finally:
        seguro(lambda: diseno.parentDocument.close(False))


def ordenes():
    filas = [dict(con_orden(o), vez=n + 1) for n in range(int(ARGS.get('veces', 1))) for o in permutations(range(4))]
    resumen = ['{} #{}  {}'.format(''.join(map(str, f['orden'])), f['vez'], f.get('error') or '{}  Fusion: {}'.format(
        f['huella'], '; '.join(f['fusion'])[:60] or 'sano')) for f in filas]
    fallan = sorted(''.join(map(str, f['orden'])) for f in filas if f.get('fusion'))
    resumen.append('{} de {} fallan: {}'.format(len(fallan), len(filas), ' '.join(fallan) or '-'))
    return {'resumen': resumen, 'filas': filas}


AVISOS = [('eje', 'l2', '0 mm', 'BocetoPerfil'), ('eje', 'd2', '30 mm', 'BocetoPerfil'), ('impreso', 'nervio_esp', '0 mm', 'BocetoNervio')]


def cotas_que_no_cumplen(boceto):
    """Cotas lineales cuyo valor no coincide con la distancia real entre lo que acotan."""
    malas = []
    for cota in boceto.sketchDimensions:
        lineal = adsk.fusion.SketchLinearDimension.cast(cota)
        if not lineal:
            continue
        puntos = [e.geometry for e in (lineal.entityOne, lineal.entityTwo) if adsk.fusion.SketchPoint.cast(e)]
        if len(puntos) != 2:
            continue
        a, b = puntos
        orientacion = adsk.fusion.DimensionOrientations
        real = {orientacion.HorizontalDimensionOrientation: abs(a.x - b.x),
                orientacion.VerticalDimensionOrientation: abs(a.y - b.y)}.get(lineal.orientation, a.distanceTo(b))
        if abs(real - abs(cota.parameter.value)) > 1e-5:
            malas.append('{} = {} pide {} mm y mide {}'.format(
                cota.parameter.name, cota.parameter.expression, mm(cota.parameter.value), mm(real)))
    return malas


def aviso_que_desaparece():
    filas = []
    for pieza, parametro, valor, nombre in AVISOS:
        diseno = nuevo_diseno_parametrico()
        fila = {'pieza': pieza, 'parametro': parametro, 'pasos': []}
        try:
            PIEZAS[pieza][1](diseno)
            p = diseno.userParameters.itemByName(parametro)
            original = p.expression

            def anotar(paso):
                boceto = diseno.rootComponent.sketches.itemByName(nombre)
                fila['pasos'].append({'paso': paso, 'valor': p.expression, 'huella': huella_del_diseno(diseno),
                                      'fusion': aviso_de_fusion(diseno), 'restringido': boceto.isFullyConstrained,
                                      'no_cumplen': cotas_que_no_cumplen(boceto)})
            anotar('original, ' + original)
            p.expression = valor
            anotar('cambiado a ' + valor)
            diseno.computeAll()
            anotar('recalculado todo')
            p.expression = original
            anotar('devuelto a ' + original)
        except Exception as error:
            fila['error'] = str(error).splitlines()[0]
        finally:
            seguro(lambda: diseno.parentDocument.close(False))
        filas.append(fila)
    resumen = []
    for f in filas:
        resumen.append('== {} {} {}'.format(f['pieza'], f['parametro'], f.get('error', '')))
        resumen += ['   {:24} {valor:8} {huella}  Fusion: {f}  restringido: {restringido}  cotas que no cumplen: {n}'.format(
            x['paso'], f='; '.join(x['fusion'])[:70] or 'sano', n=x['no_cumplen'] or '-', **x) for x in f['pasos']]
    return {'resumen': resumen, 'filas': filas}


result = {'barrido': barrido, 'orden': ordenes, 'aviso': aviso_que_desaparece}.get(ARGS.get('paso'), misma_receta)()
