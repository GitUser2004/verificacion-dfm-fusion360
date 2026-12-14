"""Demo 03 - ¿Qué sabe la API sobre los errores del diseño activo?

Escalones 1 y 2 del asesor de diseño: detectar y localizar.
  - Estado de salud y mensaje de cada elemento del historial.
  - Para cada operación con problemas: qué puede nombrar la API aguas
    arriba (boceto de origen, parámetros propios y del boceto).
  - Bocetos sin restringir del todo (Fusion no los marca como error).
  - Elementos del historial sin entidad en la API (invisibles al complemento).

Solo lee: no modifica el diseño.

Marcas [FUSION], [CALCULO] y [REGLA]: ver el principio de comun.py. Esta demo
es casi toda [FUSION]; no aplica ninguna regla.
"""

from typing import TYPE_CHECKING

if TYPE_CHECKING:  # Solo para el editor; dentro de Fusion estos nombres los inyecta puente.py.
    from entorno_fusion import *


def revisar_salud():
    diseno = diseno_activo()
    crono = Crono()

    with crono.medir('recorrer_historial'):
        filas = recorrer_historial(diseno)          # [FUSION] salud y mensaje de cada operación
    with crono.medir('parametros'):
        params = parametros_por_origen(diseno)      # [FUSION] parámetros, agrupados por creador [CALCULO]

    # [CALCULO] Contexto de cada operación con problemas: el primero que falla y
    # qué boceto y parámetros tiene. Fusion da los datos, no esta relación.
    no_sanos = []
    primero_con_error = None
    with crono.medir('contexto_de_errores'):
        entidades = {i: entidad for i, _, entidad in entidades_del_historial(diseno)}
        for fila in filas:
            if fila['salud'] in ('Healthy', 'RolledBack', 'Suppressed'):
                continue
            if primero_con_error is None:
                primero_con_error = fila['indice']
            entidad = entidades.get(fila['indice'])
            bocetos = bocetos_de(entidad) if entidad else []
            contexto = dict(fila)
            contexto['bocetos_de_origen'] = bocetos
            contexto['parametros_propios'] = params.get(fila['nombre'], [])
            contexto['parametros_de_bocetos'] = {b: params.get(b, []) for b in bocetos}
            no_sanos.append(contexto)

    bocetos = []
    with crono.medir('bocetos'):
        for componente in diseno.allComponents:
            for boceto in componente.sketches:
                curvas = list(boceto.sketchCurves)
                libres = sum(1 for c in curvas if not seguro(lambda: c.isFullyConstrained, True))  # [FUSION] por curva
                bocetos.append({
                    'nombre': boceto.name,                                                 # [FUSION]
                    'totalmente_restringido': seguro(lambda: boceto.isFullyConstrained),   # [FUSION]
                    'curvas': len(curvas),                                                 # [FUSION]
                    'curvas_sin_restringir': libres,                                       # [FUSION]
                    'cotas': boceto.sketchDimensions.count,                                # [FUSION]
                    'perfiles': seguro(lambda: boceto.profiles.count),                     # [FUSION]
                    'salud': SALUD.get(seguro(lambda: boceto.healthState)),                # [FUSION]
                    'mensaje': seguro(lambda: boceto.errorOrWarningMessage) or None,       # [FUSION]
                })

    cuerpo = cuerpo_principal(diseno)
    with crono.medir('validez_basica'):
        validez = validez_basica(cuerpo) if cuerpo else None   # [FUSION] salvo dos conteos [CALCULO]

    # [FUSION] Filtros directos sobre los datos anteriores.
    sin_entidad = [f for f in filas if not f['tiene_entidad_api'] and f['tipo'] != 'Grupo']
    sueltos = [b for b in bocetos if b['totalmente_restringido'] is False]

    resumen = ['Diseño: {}'.format(diseno.parentDocument.name),
               'Elementos del historial: {}  salud: {}'.format(len(filas), resumen_salud(filas)),
               'Primer elemento con problema: {}'.format(
                   'ninguno' if primero_con_error is None else '#{}'.format(primero_con_error))]
    for c in no_sanos:
        resumen.append('  #{indice} {nombre} ({tipo}) {salud}: {mensaje}'.format(**c))
        resumen.append('      bocetos de origen: {}   parámetros propios: {}'.format(
            c['bocetos_de_origen'] or '-',
            ', '.join('{nombre}={expresion}'.format(**p) for p in c['parametros_propios']) or '-'))
    resumen.append('Bocetos sin restringir del todo: {}'.format(
        ', '.join('{} ({} de {} curvas)'.format(b['nombre'], b['curvas_sin_restringir'], b['curvas'])
                  for b in sueltos) or 'ninguno'))
    resumen.append('Elementos sin entidad en la API: {}'.format(
        ', '.join(f['nombre'] for f in sin_entidad) or 'ninguno'))
    resumen.append('Validez básica del cuerpo: {}'.format(validez))
    resumen.append('Tiempos (ms): {}'.format(crono.ms))
    return {'resumen': resumen, 'historial': filas, 'no_sanos': no_sanos, 'bocetos': bocetos,
            'validez': validez, 'tiempos_ms': crono.ms}


result = revisar_salud()
