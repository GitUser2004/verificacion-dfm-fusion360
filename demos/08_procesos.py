"""Demo 08 - Torneado, fresado e impresión FDM: errores inyectados y su rastreo.

Para cada pieza de piezas.py (eje torneado, soporte fresado, soporte impreso):
  1. Línea base: la pieza sana no debe violar ninguna regla de su proceso.
  2. Errores inyectados: se cambia UN parámetro de usuario, como haría un
     diseñador, para romper una regla concreta. Se anota:
       - si Fusion avisó;
       - si la regla lo detectó;
       - rastreo por caras: violación -> caras -> operación -> parámetros;
       - rastreo por sensibilidad: se mueve cada parámetro un 1 % y se mira
         cuál cambia la medida (no usa caras ni historial);
       - corrección sugerida: valor que lleva la medida al umbral, aplicado,
         verificado y revertido.
  3. Errores silenciosos: parámetros llevados a valores degenerados, con los
     indicadores geométricos de la demo 07.

ARGS: pieza=eje|soporte|impreso (todas por defecto);
      fase=base|inyecciones|silenciosos (todas por defecto);
      conservar=<pieza> para dejar abierto su documento.
Escribe: documentos nuevos que cierra sin guardar.
"""

from typing import TYPE_CHECKING

if TYPE_CHECKING:  # Solo para el editor; dentro de Fusion estos nombres los inyecta puente.py.
    from entorno_fusion import *

# (parámetro, valor que rompe, regla que debería saltar, qué significa)
INYECCIONES = {
    'eje': [
        ('r_hombro', '0.1 mm', 'radio_interno_torneado', 'redondeo de hombro menor que la punta del inserto'),
        ('ranura_ancho', '0.6 mm', 'ranura_angosta', 'ranura más angosta que el inserto de ranurar'),
        ('d3', '12 mm', 'esbeltez', 'extremo demasiado delgado para el largo del eje'),
        ('d_agujero', '19.4 mm', 'espesor_pared', 'agujero axial casi tan grande como el eje'),
        ('prof_agujero', '60 mm', 'relacion_agujero_axial', 'agujero axial demasiado profundo'),
        ('l3', '700 mm', 'largo_maximo', 'eje más largo que el recorrido del torno'),
    ],
    'soporte': [
        ('r_caja', '1 mm', 'radio_interno_minimo', 'esquinas de la caja más cerradas que la fresa'),
        ('caja_prof', '19.5 mm', 'espesor_pared', 'suelo de la caja de 0.5 mm'),
        ('d_agujero', '1.5 mm', 'relacion_agujero', 'agujeros demasiado profundos para su diámetro'),
        ('margen_agujero', '3.2 mm', 'espesor_pared', 'agujeros a 0.2 mm del borde'),
        ('paso_x', '86.8 mm', 'espesor_pared', 'el patrón lleva dos agujeros a 0.2 mm del borde'),
    ],
    'impreso': [
        ('ang_voladizo', '60 deg', 'voladizo', 'caras inclinadas a más de 45 grados'),
        ('ventana_ancho', '12 mm', 'puente', 'techo de la ventana demasiado largo'),
        ('ventana_ancho', '20 mm', 'puente', 'la ventana crece hasta chocar con el agujero horizontal'),
        ('nervio_esp', '0.3 mm', 'espesor_pared', 'nervio más delgado que dos pasadas de boquilla'),
        ('d_pin', '1 mm', 'agujero_minimo', 'agujero vertical demasiado pequeño'),
        ('d_horizontal', '12 mm', 'agujero_horizontal', 'agujero horizontal que necesita soporte'),
        ('pared_alto', '300 mm', 'volumen_de_impresion', 'pieza más alta que la impresora'),
    ],
}

# (parámetro, valores degenerados en orden)
SILENCIOSOS = {
    'eje': [
        ('d_agujero', ['19.99 mm', '20 mm', '22 mm']),
        ('ranura_prof', ['14.9 mm', '14.999 mm', '15 mm']),
        ('d2', ['30 mm', '29 mm']),
        ('l2', ['0.001 mm', '0 mm']),
    ],
    'soporte': [
        ('margen_agujero', ['3.01 mm', '3 mm', '2.5 mm']),
        ('caja_prof', ['19.999 mm', '20 mm']),
        ('caja_x', ['74 mm', '80 mm']),
        ('paso_x', ['87 mm', '90 mm']),
    ],
    'impreso': [
        ('nervio_esp', ['0.001 mm', '0 mm']),
        ('ventana_ancho', ['31.9 mm', '32 mm', '40 mm']),
        ('pared_esp', ['0.3 mm', '0.001 mm']),
        ('ang_voladizo', ['89 deg', '0 deg', '-30 deg']),
    ],
}


def texto_violacion(v):
    return '{} ({} vs {} {})'.format(v['regla'], v['medido'], v['umbral'], v['unidad'])


def cambiar(parametro, expresion):
    try:
        parametro.expression = expresion
        return None
    except Exception as error:
        return str(error).splitlines()[0]


def inyectar(diseno, medir, claves_base, caso):
    nombre, valor, regla, significado = caso
    p = diseno.userParameters.itemByName(nombre)
    antes = p.expression
    fila = {'parametro': nombre, 'de': antes, 'a': valor, 'regla_esperada': regla, 'significado': significado}
    try:
        fila['excepcion'] = cambiar(p, valor)
        fila['fusion'] = aviso_de_fusion(diseno)
        actuales = medir()
        nuevas = [v for v in actuales if v['nivel'] != 'info' and clave_violacion(v) not in claves_base]
        fila['violaciones_nuevas'] = [texto_violacion(v) for v in nuevas]
        objetivo = next((v for v in nuevas if v['regla'] == regla), None)
        fila['detectada'] = objetivo is not None
        if objetivo:
            inicio = time.perf_counter()
            por_caras = rastrear_por_caras(diseno, objetivo)
            por_caras['ms'] = round((time.perf_counter() - inicio) * 1000.0, 1)
            por_caras['acierta'] = nombre in por_caras['parametros_de_usuario']
            fila['por_caras'] = por_caras

            inicio = time.perf_counter()
            ranking = rastrear_por_sensibilidad(diseno, medir, objetivo)
            utiles = [f for f in ranking if f['efecto'] in ('desaparece', 'mueve')]
            posicion = next((i + 1 for i, f in enumerate(utiles) if f['parametro'] == nombre), None)
            fila['por_sensibilidad'] = {
                'ms': round((time.perf_counter() - inicio) * 1000.0, 1),
                'parametros_probados': len(ranking),
                'con_efecto': [{'parametro': f['parametro'], 'efecto': f['efecto'],
                                'cambio_por_1pct': f.get('por_1pct')} for f in utiles],
                'posicion_del_culpable': posicion,
            }
            primero = next((f for f in utiles if f['efecto'] == 'mueve'), None)
            fila['correccion'] = sugerir_correccion(diseno, medir, objetivo, primero,
                                                    actuales) if primero else None
    finally:
        cambiar(p, antes)
    fila['restaurado'] = {clave_violacion(v) for v in medir()} == claves_base
    return fila


def barrer_silenciosos(diseno, proceso, medir, claves_base, parametro, valores):
    p = diseno.userParameters.itemByName(parametro)
    antes = p.expression
    cfg = reglas_de(proceso)
    pasos = []
    try:
        for valor in valores:
            excepcion = cambiar(p, valor)
            fusion = ([('EXCEPCIÓN: ' + excepcion)] if excepcion else []) + aviso_de_fusion(diseno)
            try:
                _, alertas = indicadores_geometricos(diseno, cfg)
            except Exception as error:
                alertas = ['indicadores fallaron: ' + str(error).splitlines()[0]]
            try:
                reglas = sorted({v['regla'] for v in medir()
                                 if v['nivel'] != 'info' and clave_violacion(v) not in claves_base})
            except Exception as error:
                reglas = ['reglas fallaron: ' + str(error).splitlines()[0]]
            pasos.append({'parametro': parametro, 'valor': valor, 'fusion': fusion,
                          'alertas': alertas, 'reglas': reglas})
    finally:
        cambiar(p, antes)
    return pasos


def probar_pieza(nombre, fase, conservar):
    proceso, constructor = PIEZAS[nombre]
    diseno = nuevo_diseno_parametrico()
    salida = {'pieza': nombre, 'proceso': proceso}
    lineas = ['== {} ({})'.format(nombre, proceso)]
    try:
        constructor(diseno)
        medir = lambda: revisar_proceso(proceso, diseno)
        inicio = time.perf_counter()
        base = medir()
        ms_medir = (time.perf_counter() - inicio) * 1000.0
        cuerpo = cuerpo_principal(diseno)
        claves_base = {clave_violacion(v) for v in base}
        huella_base = huella_del_diseno(diseno)
        salida['no_restaurados'] = []
        historial = recorrer_historial(diseno)

        def comprobar_restauracion(parametro):
            """Tras devolver el parámetro a su valor, ¿la pieza es la misma?"""
            despues = huella_del_diseno(diseno)
            if despues == huella_base:
                return True
            _, alertas = indicadores_geometricos(diseno, reglas_de(proceso))
            salida['no_restaurados'].append({
                'parametro': parametro, 'huella_base': huella_base, 'huella_despues': despues,
                'fusion': aviso_de_fusion(diseno), 'alertas': alertas})
            lineas.append('   OJO: al devolver {} a su valor la pieza NO volvió a ser la misma. '
                          'Fusion: {}. Huella (cuerpos, caras, mm3, mm2) {} en vez de {}. Geometría: {}'.format(
                              parametro, '; '.join(aviso_de_fusion(diseno)) or 'sano', despues, huella_base,
                              '; '.join(alertas) or '-'))
            return False
        salida['base'] = {
            'operaciones': len(historial), 'salud': resumen_salud(historial),
            'caras': cuerpo.faces.count if cuerpo else 0,
            'parametros_de_usuario': diseno.userParameters.count,
            'violaciones': [texto_violacion(v) for v in base if v['nivel'] != 'info'],
            'informativas': [v['detalle'] for v in base if v['nivel'] == 'info'],
            'ms_revisar': round(ms_medir, 1),
        }
        lineas.append('   base: {operaciones} operaciones {salud}, {caras} caras, {parametros_de_usuario} '
                      'parámetros; revisar tarda {ms_revisar} ms'.format(**salida['base']))
        lineas.append('   violaciones en la pieza sana: {}'.format(salida['base']['violaciones'] or 'ninguna'))
        for texto in salida['base']['informativas']:
            lineas.append('   info: ' + texto)

        if fase in (None, 'inyecciones'):
            salida['inyecciones'] = []
            for caso in INYECCIONES[nombre]:
                fila = inyectar(diseno, medir, claves_base, caso)
                salida['inyecciones'].append(fila)
                lineas.append('   {parametro}: {de} -> {a}  ({significado})'.format(**fila))
                lineas.append('      Fusion: {}   regla {}: {}'.format(
                    'AVISA ' + '; '.join(fila['fusion']) if fila['fusion'] or fila['excepcion'] else 'sano',
                    fila['regla_esperada'], 'DETECTADA' if fila['detectada'] else 'NO detectada'))
                lineas.append('      violaciones nuevas: {}'.format(fila['violaciones_nuevas'] or 'ninguna'))
                if fila.get('por_caras'):
                    c = fila['por_caras']
                    lineas.append('      por caras ({} ms): {}{} -> {} parámetros de modelo -> usuario {}  [{}]'.format(
                        c['ms'], c['operaciones'] or 'SIN ORIGEN',
                        ' (copia de {})'.format(c['operaciones_copiadas']) if c['operaciones_copiadas'] else '',
                        c['parametros_de_modelo'], c['parametros_de_usuario'] or '-',
                        'acierta' if c['acierta'] else 'NO acierta'))
                    s = fila['por_sensibilidad']
                    lineas.append('      por sensibilidad ({} ms, {} parámetros): {}  [culpable en posición {}]'.format(
                        s['ms'], s['parametros_probados'],
                        ', '.join('{}:{}'.format(f['parametro'], f['cambio_por_1pct']
                                                 if f['cambio_por_1pct'] is not None else f['efecto'])
                                  for f in s['con_efecto']) or 'ninguno mueve',
                        s['posicion_del_culpable']))
                    k = fila.get('correccion')
                    if k:
                        lineas.append('      corrección: {} de {} a {} en {} paso(s): {}{}{}{}'.format(
                            k['parametro'], k['de'], k.get('a'), k['iteraciones'],
                            'RESUELVE' if k['resuelve'] else 'no resuelve',
                            '; nuevas: {}'.format(k['violaciones_nuevas']) if k.get('violaciones_nuevas') else '',
                            '; avisos nuevos: {}'.format(k['avisos_nuevos']) if k.get('avisos_nuevos') else '',
                            '; quedan: {}'.format(k['violaciones_restantes'])
                            if k.get('violaciones_restantes') else ''))
                    else:
                        lineas.append('      corrección: no hay parámetro que mover de forma continua')
                if not comprobar_restauracion(fila['parametro']):
                    seguro(lambda: diseno.parentDocument.close(False))
                    diseno = nuevo_diseno_parametrico()
                    constructor(diseno)

        if fase in (None, 'silenciosos'):
            salida['silenciosos'] = []
            for parametro, valores in SILENCIOSOS[nombre]:
                pasos = barrer_silenciosos(diseno, proceso, medir, claves_base, parametro, valores)
                salida['silenciosos'] += pasos
                for paso in pasos:
                    lineas.append('   silencioso {} = {:<10} Fusion: {:<6} | geometría: {} | reglas: {}'.format(
                        parametro, paso['valor'], 'AVISA' if paso['fusion'] else 'sano',
                        '; '.join(paso['alertas']) or '-', ', '.join(paso['reglas']) or '-'))
                    for texto in paso['fusion']:
                        lineas.append('        > ' + texto)
                if not comprobar_restauracion(parametro):
                    # Se reconstruye para que el siguiente barrido parta de una pieza sana.
                    seguro(lambda: diseno.parentDocument.close(False))
                    diseno = nuevo_diseno_parametrico()
                    constructor(diseno)
    except Exception:
        salida['error'] = traceback.format_exc()
        lineas.append('   ERROR: ' + salida['error'].strip().splitlines()[-1])
    finally:
        if conservar not in (nombre, 'todos'):
            seguro(lambda: diseno.parentDocument.close(False))
    return salida, lineas


def procesos():
    solo = ARGS.get('pieza')
    fase = ARGS.get('fase')
    conservar = ARGS.get('conservar')
    piezas, resumen = [], []
    for nombre in PIEZAS:
        if solo and solo != nombre:
            continue
        salida, lineas = probar_pieza(nombre, fase, conservar)
        piezas.append(salida)
        resumen += lineas

    inyecciones = [f for p in piezas for f in p.get('inyecciones', [])]
    if inyecciones:
        detectadas = [f for f in inyecciones if f['detectada']]
        resumen.append('TOTAL inyecciones: {}; Fusion avisó en {}; regla detectada en {}'.format(
            len(inyecciones), sum(1 for f in inyecciones if f['fusion'] or f['excepcion']), len(detectadas)))
        posiciones = [f['por_sensibilidad']['posicion_del_culpable'] for f in detectadas]
        resumen.append('  rastreo por caras acierta el parámetro en {} de {}; por sensibilidad lo pone '
                       'primero en {} y entre los dos primeros en {}'.format(
                           sum(1 for f in detectadas if f['por_caras']['acierta']), len(detectadas),
                           sum(1 for x in posiciones if x == 1), sum(1 for x in posiciones if x in (1, 2))))
        candidatos = [len(f['por_caras']['parametros_de_usuario']) for f in detectadas if f['por_caras']['acierta']]
        con_efecto = [len(f['por_sensibilidad']['con_efecto']) for f in detectadas]
        if candidatos:
            resumen.append('  candidatos que deja cada método: por caras {:.1f} de media; por sensibilidad '
                           '{:.1f}'.format(sum(candidatos) / len(candidatos), sum(con_efecto) / len(con_efecto)))
        tiempos = [f['por_sensibilidad']['ms'] for f in detectadas]
        resumen.append('  costo: por caras {:.0f} ms de media; por sensibilidad {:.0f} ms'.format(
            sum(f['por_caras']['ms'] for f in detectadas) / len(detectadas), sum(tiempos) / len(tiempos)))
        correcciones = [f['correccion'] for f in detectadas if f.get('correccion')]
        resumen.append('  corrección sugerida: {} intentadas, {} resuelven sin violaciones nuevas'.format(
            len(correcciones), sum(1 for k in correcciones
                                   if k['resuelve'] and not k.get('violaciones_nuevas'))))
    silenciosos = [s for p in piezas for s in p.get('silenciosos', [])]
    if silenciosos:
        resumen.append('TOTAL silenciosos: {} pasos; Fusion avisó en {}; con alerta geométrica o de regla '
                       'y Fusion sano en {}'.format(
                           len(silenciosos), sum(1 for s in silenciosos if s['fusion']),
                           sum(1 for s in silenciosos if not s['fusion'] and (s['alertas'] or s['reglas']))))
    no_restaurados = [n['parametro'] for p in piezas for n in p.get('no_restaurados', [])]
    resumen.append('Parámetros que al volver a su valor NO devolvieron la pieza original: {}'.format(
        no_restaurados or 'ninguno'))
    return {'resumen': resumen, 'reglas': REGLAS, 'piezas': piezas}


result = procesos()
