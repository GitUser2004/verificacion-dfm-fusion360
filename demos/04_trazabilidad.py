"""Demo 04 - ¿Se puede ir de una cara a la operación y al parámetro que la originan?

La API no tiene "cara -> operación"; solo "operación -> caras". Esta demo
invierte esa relación y mide qué tan completa queda:
  - cuántas caras quedan con una operación de origen, con varias o con ninguna;
  - qué parámetros tiene cada operación y de qué boceto y parámetros de
    usuario dependen;
  - si se pueden leer las entradas de una operación (aristas de un redondeo)
    sin mover el marcador del historial;
  - opcional: si las referencias a caras sobreviven a un cambio de parámetro.

Marcas [FUSION], [CALCULO] y [REGLA]: ver el principio de comun.py. Esta demo
no aplica ninguna regla.

Solo lee, salvo dos pruebas que restauran lo que tocan:
  - mueve el marcador del historial para leer las aristas de un redondeo;
  - con param_prueba=<nombre> expresion_prueba="<expr>" cambia ese
    parámetro, mide y lo devuelve a su valor.
"""

from typing import TYPE_CHECKING

if TYPE_CHECKING:  # Solo para el editor; dentro de Fusion estos nombres los inyecta puente.py.
    from entorno_fusion import *


def revisar_trazabilidad():
    diseno = diseno_activo()
    cuerpo = cuerpo_principal(diseno)
    if not cuerpo:
        raise RuntimeError('El diseño activo no tiene un cuerpo sólido.')
    crono = Crono()

    with crono.medir('origen_de_caras'):
        origen, por_operacion = origen_de_caras(diseno)   # [CALCULO] inversión de Feature.faces [FUSION]
    with crono.medir('parametros_por_origen'):
        params = parametros_por_origen(diseno)            # [FUSION] agrupados por creador [CALCULO]
    with crono.medir('bocetos_por_operacion'):
        bocetos = bocetos_por_operacion(diseno)           # [FUSION]

    # [CALCULO] Qué tan completa queda la relación cara -> operación.
    ids = [c.tempId for c in cuerpo.faces]
    con_una = [i for i in ids if len(origen.get(i, [])) == 1]
    con_varias = {i: origen[i] for i in ids if len(origen.get(i, [])) > 1}
    sin_origen = [i for i in ids if not origen.get(i)]

    operaciones = []
    for indice, item, entidad in entidades_del_historial(diseno):
        if not adsk.fusion.Feature.cast(entidad):
            continue
        fila = {
            'indice': indice, 'nombre': item.name, 'tipo': tipo_corto(entidad),
            'caras_reportadas': por_operacion.get(item.name),
            'bocetos': bocetos.get(item.name, []),
            'parametros': params.get(item.name, []),
        }
        for grupo in ('startFaces', 'endFaces', 'sideFaces'):  # extrusiones y agujeros
            cantidad = seguro(lambda: getattr(entidad, grupo).count)  # [FUSION]
            if cantidad is not None:
                fila[grupo] = cantidad
        fila['parametros_de_bocetos'] = {b: params.get(b, []) for b in fila['bocetos']}
        operaciones.append(fila)

    # [FUSION] ¿Se leen las aristas de un redondeo sin retroceder el historial?
    # Prueba directa de la API: FilletFeature.edgeSets, antes y después de rollTo.
    lectura_redondeo = None
    historial = diseno.timeline
    for _, item, entidad in entidades_del_historial(diseno):
        redondeo = adsk.fusion.FilletFeature.cast(entidad)
        if not redondeo:
            continue
        lectura_redondeo = {'operacion': item.name}
        try:
            lectura_redondeo['directo'] = redondeo.edgeSets.item(0).edges.count
        except Exception as error:
            lectura_redondeo['directo'] = 'excepción: ' + str(error).splitlines()[0]
        marcador = historial.markerPosition
        try:
            with crono.medir('retroceder_y_volver'):
                item.rollTo(True)
                try:
                    lectura_redondeo['retrocediendo'] = redondeo.edgeSets.item(0).edges.count
                except Exception as error:
                    lectura_redondeo['retrocediendo'] = 'excepción: ' + str(error).splitlines()[0]
        finally:
            historial.markerPosition = marcador
        break

    # [FUSION] Grafo de parámetros: usuario -> parámetros de modelo que lo usan
    # (Parameter.dependentParameters, tal cual).
    grafo = {}
    for p in diseno.userParameters:
        dependientes = seguro(lambda: [q.name for q in p.dependentParameters], [])
        grafo[p.name] = {'expresion': p.expression, 'usado_por': dependientes}

    # Prueba opcional: ¿sobreviven las referencias a un recálculo?
    # entityToken y findEntityByToken son [FUSION]; los conteos, [CALCULO].
    estabilidad = None
    nombre_prueba = ARGS.get('param_prueba')
    if nombre_prueba:
        parametro = diseno.allParameters.itemByName(nombre_prueba)
        if not parametro:
            estabilidad = {'error': 'no existe el parámetro ' + nombre_prueba}
        else:
            with crono.medir('leer_tokens'):
                fichas = {c.tempId: c.entityToken for c in cuerpo.faces}
            anterior = parametro.expression
            estabilidad = {'parametro': nombre_prueba, 'de': anterior,
                           'a': ARGS.get('expresion_prueba'), 'caras_antes': len(fichas)}
            try:
                with crono.medir('cambiar_parametro'):
                    parametro.expression = str(ARGS.get('expresion_prueba'))
                resueltas = multiples = perdidas = mismo_id = 0
                with crono.medir('resolver_tokens'):
                    for tid, ficha in fichas.items():
                        encontradas = diseno.findEntityByToken(ficha)
                        if not encontradas:
                            perdidas += 1
                            continue
                        if len(encontradas) > 1:
                            multiples += 1
                        else:
                            resueltas += 1
                        if seguro(lambda: encontradas[0].tempId) == tid:
                            mismo_id += 1
                nuevo_cuerpo = cuerpo_principal(diseno)
                estabilidad.update({
                    'caras_despues': nuevo_cuerpo.faces.count if nuevo_cuerpo else None,
                    'tokens_resueltos_a_una_cara': resueltas,
                    'tokens_resueltos_a_varias': multiples,
                    'tokens_perdidos': perdidas,
                    'conservan_el_mismo_tempId': mismo_id,
                })
            finally:
                parametro.expression = anterior

    total = len(ids)
    resumen = ['Diseño: {}   caras del cuerpo: {}'.format(diseno.parentDocument.name, total),
               'Caras con UNA operación de origen: {} ({:.0f} %)'.format(
                   len(con_una), 100.0 * len(con_una) / total if total else 0),
               'Caras reclamadas por VARIAS operaciones: {}'.format(len(con_varias)),
               'Caras SIN operación de origen: {}'.format(len(sin_origen)),
               'Operaciones:']
    for op in operaciones:
        resumen.append('  #{indice} {nombre} ({tipo}): {caras_reportadas} caras; bocetos {b}; parámetros {p}'.format(
            b=op['bocetos'] or '-',
            p=', '.join('{}[{}]={}'.format(x['nombre'], x['rol'], x['expresion'])
                        for x in op['parametros']) or '-', **op))
    resumen.append('Aristas de un redondeo: {}'.format(lectura_redondeo))
    resumen.append('Parámetros de usuario y quién los usa:')
    for nombre, datos in grafo.items():
        resumen.append('  {} = {} -> {}'.format(nombre, datos['expresion'],
                                               ', '.join(datos['usado_por']) or '(nadie)'))
    if estabilidad:
        resumen.append('Estabilidad de referencias: {}'.format(estabilidad))
    resumen.append('Tiempos (ms): {}'.format(crono.ms))
    return {'resumen': resumen, 'operaciones': operaciones, 'caras_con_varias': con_varias,
            'caras_sin_origen': sin_origen, 'lectura_redondeo': lectura_redondeo,
            'grafo_parametros': grafo, 'estabilidad': estabilidad, 'tiempos_ms': crono.ms}


result = revisar_trazabilidad()
