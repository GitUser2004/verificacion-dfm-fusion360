"""Demo 06 - Verificación progresiva simulada: ¿en qué operación aparece cada defecto?

Reproduce el historial del diseño activo paso a paso (mueve el marcador,
como "Play" en la línea de tiempo) y, tras cada operación, corre las
comprobaciones baratas. Para cada violación anota:
  - en qué paso apareció por primera vez (momento de detección);
  - a qué operación la atribuye el trazado por caras (Feature.faces);
  - si ambas atribuciones coinciden.
También mide cuánto cuesta cada paso, que es el presupuesto de latencia
de una verificación "tras cada operación".

Mueve el marcador del historial y lo devuelve a donde estaba.
ARGS: los mismos umbrales que la demo 05.
"""

from typing import TYPE_CHECKING

if TYPE_CHECKING:  # Solo para el editor; dentro de Fusion estos nombres los inyecta puente.py.
    from entorno_fusion import *


def reproducir():
    diseno = diseno_activo()
    cfg = cfg_desde_args(ARGS)
    historial = diseno.timeline
    marcador_original = historial.markerPosition
    pasos = []
    primera_vez = {}  # clave de violación -> datos de su primera aparición
    activas_antes = set()

    try:
        for posicion in range(1, historial.count + 1):
            item = historial.item(posicion - 1)
            inicio = time.perf_counter()
            historial.markerPosition = posicion
            ms_mover = (time.perf_counter() - inicio) * 1000.0

            paso = {'paso': posicion, 'operacion': item.name,
                    'salud': SALUD.get(seguro(lambda: item.healthState)),
                    'ms_mover_marcador': round(ms_mover, 2)}
            cuerpo = cuerpo_principal(diseno)
            if not cuerpo:
                paso['nota'] = 'todavía no hay cuerpo'
                pasos.append(paso)
                continue

            inicio = time.perf_counter()
            violaciones, _, tiempos = revision_rapida(diseno, cuerpo, cfg)
            ms_revisar = (time.perf_counter() - inicio) * 1000.0
            inicio = time.perf_counter()
            origen, _ = origen_de_caras(diseno)
            trazar(violaciones, origen, {}, {})
            ms_trazar = (time.perf_counter() - inicio) * 1000.0

            activas = {}
            for v in violaciones:
                activas[clave_violacion(v)] = v
            nuevas = [k for k in activas if k not in activas_antes]
            resueltas = [k for k in activas_antes if k not in activas]
            for clave in nuevas:
                if clave not in primera_vez:
                    v = activas[clave]
                    primera_vez[clave] = {
                        'regla': v['regla'], 'detalle': v['detalle'], 'medido': v['medido'],
                        'aparece_en_paso': posicion, 'operacion_del_paso': item.name,
                        'origen_por_caras': v['operaciones'],
                        'coinciden': item.name in v['operaciones'],
                    }
            activas_antes = set(activas)
            paso.update({'caras': cuerpo.faces.count, 'violaciones': len(violaciones),
                         'nuevas': len(nuevas), 'resueltas': len(resueltas),
                         'ms_revisar': round(ms_revisar, 2), 'ms_trazar': round(ms_trazar, 2),
                         'detalle_ms': tiempos})
            pasos.append(paso)
    finally:
        historial.markerPosition = marcador_original

    apariciones = sorted(primera_vez.values(), key=lambda a: a['aparece_en_paso'])
    coinciden = sum(1 for a in apariciones if a['coinciden'])
    con_cuerpo = [p for p in pasos if 'ms_revisar' in p]
    resumen = ['Diseño: {}   pasos: {}'.format(diseno.parentDocument.name, len(pasos))]
    for p in pasos:
        if 'ms_revisar' in p:
            resumen.append('  paso {paso:>2} {operacion:<18} caras {caras:>3}  violaciones {violaciones:>2} '
                           '(+{nuevas} -{resueltas})  mover {ms_mover_marcador} ms  revisar {ms_revisar} ms  '
                           'trazar {ms_trazar} ms'.format(**p))
        else:
            resumen.append('  paso {paso:>2} {operacion:<18} {nota}'.format(**p))
    if con_cuerpo:
        resumen.append('Costo por paso: revisar máx {} ms, trazar máx {} ms'.format(
            max(p['ms_revisar'] for p in con_cuerpo), max(p['ms_trazar'] for p in con_cuerpo)))
    resumen.append('Violaciones distintas: {}.  El paso en que aparecen coincide con el origen '
                   'por caras en {} de {}.'.format(len(apariciones), coinciden, len(apariciones)))
    por_operacion = {}
    for a in apariciones:
        clave = (a['operacion_del_paso'], a['regla'], tuple(a['origen_por_caras']))
        por_operacion[clave] = por_operacion.get(clave, 0) + 1
    for (operacion, regla, origen), cantidad in por_operacion.items():
        resumen.append('  aparece con {}: {} x {}   (origen por caras: {})'.format(
            operacion, cantidad, regla, ', '.join(origen) or 'SIN ORIGEN'))
    return {'resumen': resumen, 'pasos': pasos, 'apariciones': apariciones}


with grupos_abiertos(diseno_activo()):
    result = reproducir()
