"""Demo 07 - Defectos silenciosos: lo que Fusion acepta como "sano" y no lo es.

Para cada caso construye una pieza pequeña en un documento nuevo, lleva UN
parámetro paso a paso hacia un valor degenerado (pared 0, suelo 0, agujero
tangente...) y en cada paso compara dos cosas:
  - lo que dice Fusion: excepción al cambiar el parámetro, estado de salud
    y mensaje de cada operación;
  - lo que mide la geometría con indicadores propios (comun.py):
    separación mínima exacta entre caras no adyacentes (pared o rendija),
    filos, aristas no variedad, vacíos internos, cuerpos partidos,
    aristas diminutas y operaciones sanas que no cambian el cuerpo.

Un paso es "silencioso" cuando Fusion lo da por sano y algún indicador salta.
Las piezas de cada caso (c_pared_entre_cajas...) están en piezas.py, porque
también las usa la demo 11 para las capturas.

ARGS: solo=<caso> para correr uno; conservar=<caso> o conservar=todos para
      dejar abierto el documento (por defecto se cierran sin guardar);
      más los umbrales de comun.CFG_DEFECTO.
Escribe: documentos nuevos que cierra sin guardar.
"""

from typing import TYPE_CHECKING

if TYPE_CHECKING:  # Solo para el editor; dentro de Fusion estos nombres los inyecta puente.py.
    from entorno_fusion import *

CASOS = [
    ('pared_entre_cajas', 'pared', c_pared_entre_cajas,
     ['2 mm', '0.5 mm', '0.05 mm', '0.001 mm', '0 mm', '-1 mm'],
     'pared entre dos cajas que se adelgaza hasta desaparecer'),
    ('pared_exterior', 'margen', c_pared_exterior,
     ['2 mm', '0.05 mm', '0.001 mm', '0 mm', '-1 mm'],
     'caja que se acerca al borde de la pieza hasta romperlo'),
    ('suelo', 'prof', c_suelo,
     ['19 mm', '19.95 mm', '19.999 mm', '20 mm', '25 mm'],
     'caja ciega cuyo suelo se adelgaza hasta volverse pasante'),
    ('agujero_tangente', 'dist', c_agujero_tangente,
     ['8 mm', '4.5 mm', '4.01 mm', '4.001 mm', '4 mm', '3.5 mm'],
     'agujero D8 que se acerca a la cara exterior: tangente a 4 mm, la rompe por debajo'),
    ('agujeros_que_se_tocan', 'paso', c_agujeros_que_se_tocan,
     ['12 mm', '8.5 mm', '8.01 mm', '8.001 mm', '8 mm', '7 mm'],
     'dos agujeros D8 que se juntan: tangentes a 8 mm, solapados por debajo'),
    ('corte_que_parte', 'prof_corte', c_corte_que_parte,
     ['10 mm', '19.9 mm', '19.999 mm', '20 mm', '25 mm'],
     'ranura de lado a lado cuya profundidad llega a partir la pieza en dos'),
    ('saliente', 'alto', c_saliente,
     ['5 mm', '0.001 mm', '0 mm', '-5 mm'],
     'saliente cuya altura baja a 0 y luego se invierte hacia dentro del cuerpo'),
    ('tapa_sobre_caja', 'lado', c_tapa_sobre_caja,
     ['24 mm', '20.01 mm', '20 mm', '19 mm'],
     'tapa sobre una caja: la encierra, la toca solo por el borde o queda flotando'),
    ('redondeo_exterior', 'radio_ext', c_redondeo_exterior,
     ['3 mm', '19 mm', '20 mm', '21 mm', '30 mm', '45 mm'],
     'redondeo de esquinas en una pieza de 40 mm: 20 mm ya es media pieza'),
    ('ancho_de_caja', 'ancho', c_ancho_de_caja,
     ['5 mm', '0.01 mm', '0.001 mm', '0 mm', '-2 mm'],
     'caja cuyo ancho baja a 0 y a negativo'),
]


def estado_de_fusion(diseno, excepcion):
    """Lo que Fusion le diría al usuario, en una línea."""
    partes = []
    if excepcion:
        partes.append('EXCEPCIÓN: ' + excepcion)
    for fila in recorrer_historial(diseno):
        if fila['salud'] not in ('Healthy', None):
            partes.append('{} {}: {}'.format(fila['nombre'], fila['salud'],
                                             (limpiar_mensaje(fila['mensaje']) or '')[:110]))
    return partes


def barrer(clave, nombre_parametro, constructor, valores, cfg, conservar):
    diseno = nuevo_diseno_parametrico()
    pasos = []
    try:
        constructor(diseno)
        p = diseno.userParameters.itemByName(nombre_parametro)
        for valor in valores:
            excepcion = None
            inicio = time.perf_counter()
            try:
                p.expression = valor
            except Exception as error:
                excepcion = str(error).splitlines()[0]
            ms_cambio = (time.perf_counter() - inicio) * 1000.0
            fusion = estado_de_fusion(diseno, excepcion)
            inicio = time.perf_counter()
            try:
                datos, alertas = indicadores_geometricos(diseno, cfg)
            except Exception:
                datos, alertas = {'error': traceback.format_exc()}, ['los indicadores fallaron']
            ms_indicadores = (time.perf_counter() - inicio) * 1000.0
            pasos.append({
                'valor': valor, 'valor_aplicado': p.expression, 'fusion': fusion,
                'alertas': alertas, 'datos': datos,
                'ms_cambio': round(ms_cambio, 1), 'ms_indicadores': round(ms_indicadores, 1),
                'silencioso': not fusion and bool(alertas),
            })
    finally:
        if conservar not in (clave, 'todos'):
            seguro(lambda: diseno.parentDocument.close(False))
    return pasos


def defectos_silenciosos():
    cfg = cfg_desde_args(ARGS)
    solo = ARGS.get('solo')
    conservar = ARGS.get('conservar')
    casos = []
    resumen = []
    total = silenciosos = avisados = 0
    for clave, nombre_parametro, constructor, valores, descripcion in CASOS:
        if solo and solo != clave:
            continue
        try:
            pasos = barrer(clave, nombre_parametro, constructor, valores, cfg, conservar)
            error = None
        except Exception:
            pasos, error = [], traceback.format_exc()
        casos.append({'caso': clave, 'parametro': nombre_parametro, 'descripcion': descripcion,
                      'pasos': pasos, 'error': error})
        resumen.append('== {}: {}'.format(clave, descripcion))
        if error:
            resumen.append('   NO SE PUDO CONSTRUIR: ' + error.strip().splitlines()[-1])
        for paso in pasos:
            total += 1
            silenciosos += 1 if paso['silencioso'] else 0
            avisados += 1 if paso['fusion'] else 0
            d = paso['datos']
            resumen.append('   {} = {:<10} Fusion: {:<8} | {} cuerpo(s), {} caras, {} mm3 | {}'.format(
                nombre_parametro, paso['valor'], 'AVISA' if paso['fusion'] else 'sano',
                d.get('cuerpos_solidos'), d.get('caras'), d.get('volumen_mm3'),
                '; '.join(paso['alertas']) or 'sin alertas'))
            for linea in paso['fusion']:
                resumen.append('        > ' + linea)
            if paso['valor_aplicado'] != paso['valor']:
                resumen.append('        > el parámetro quedó en {}'.format(paso['valor_aplicado']))
    resumen.append('TOTAL: {} pasos; Fusion avisó en {}; silenciosos (sano para Fusion, con alerta '
                   'geométrica) {}'.format(total, avisados, silenciosos))
    tiempos = [p['ms_indicadores'] for c in casos for p in c['pasos']]
    if tiempos:
        resumen.append('Costo de los indicadores por paso: máx {} ms, medio {:.1f} ms'.format(
            max(tiempos), sum(tiempos) / len(tiempos)))
    return {'resumen': resumen, 'configuracion': cfg, 'casos': casos}


result = defectos_silenciosos()
