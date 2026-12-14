"""Demo 05 - ¿Qué reglas de fresado de 3 ejes se pueden medir, y cuánto tardan?

Escalón 3 del asistente de manufactura. Sobre el cuerpo del diseño activo
mide, cronometrando cada técnica por separado:
  1. esquinas internas vivas (aristas cóncavas paralelas a la herramienta)
  2. radios internos y agujeros (caras cilíndricas cóncavas)
  3. relación de aspecto de cavidades, de dos formas:
       a) con el árbol de operaciones (extrusiones de corte)
       b) con el reconocimiento de cavidades de la API de Manufacture
  4. espesor de pared, de dos formas:
       a) BRepBody.findThicknessAtFace (método preliminar de la API)
       b) lanzando un rayo hacia dentro del sólido
  5. accesibilidad desde la herramienta, lanzando rayos
  6. el análisis nativo "Minimum Radius" creado desde la API
y traza cada violación hasta operación y parámetros candidatos.

ARGS: eje, radio_herr_mm, relacion_max, relacion_agujero_max, pared_min_mm,
      analisis_nativo (true/false).

Marcas [FUSION], [CALCULO] y [REGLA]: ver el principio de comun.py. Tres
mediciones de esta demo son de Fusion: el reconocimiento de cavidades de
Manufacture, findThicknessAtFace y el análisis Minimum Radius.
Solo lee, salvo el análisis nativo, que se crea y se borra enseguida.
"""

from typing import TYPE_CHECKING

if TYPE_CHECKING:  # Solo para el editor; dentro de Fusion estos nombres los inyecta puente.py.
    from entorno_fusion import *


def reconocer_con_cam(cuerpo, arriba, cfg, crono):
    """Reconocimiento de cavidades y agujeros de adsk.cam. Devuelve (violaciones, datos)."""
    violaciones = []
    datos = {}
    k = indice_eje(arriba)
    try:
        import adsk.cam
    except Exception as error:
        return violaciones, {'error': 'no se pudo importar adsk.cam: ' + str(error)}

    with crono.medir('cam_cavidades'):
        try:
            ataque = V(-arriba.x, -arriba.y, -arriba.z)  # de la herramienta hacia la pieza
            reconocidas = adsk.cam.RecognizedPocket.recognizePockets(cuerpo, ataque)  # [FUSION]
            lista = []
            for i in range(reconocidas.count):
                bolsa = reconocidas.item(i)
                # [CALCULO] Ancho de la cavidad: Fusion da el contorno, no el ancho.
                minimos, maximos = [1e9] * 3, [-1e9] * 3
                for camino in bolsa.boundaries:
                    for j in range(camino.count):
                        curva = camino.item(j)
                        circulo = adsk.core.Circle3D.cast(curva)
                        if circulo:
                            c, r = circulo.center, circulo.radius
                            puntos = [P(c.x - r, c.y - r, c.z - r), P(c.x + r, c.y + r, c.z + r)]
                        else:
                            _, inicio, fin = curva.evaluator.getEndPoints()
                            puntos = [inicio, fin]
                        for p in puntos:
                            for eje, valor in enumerate((p.x, p.y, p.z)):
                                minimos[eje] = min(minimos[eje], valor)
                                maximos[eje] = max(maximos[eje], valor)
                laterales = [maximos[e] - minimos[e] for e in range(3) if e != k] if k is not None else []
                ancho = min(laterales) if laterales else None
                relacion = bolsa.depth / ancho if ancho and ancho > 1e-9 else None  # [CALCULO]
                caras = [c.tempId for c in bolsa.faces]
                fila = {'profundidad_mm': mm(bolsa.depth), 'ancho_mm': mm(ancho),   # profundidad [FUSION], ancho [CALCULO]
                        'relacion': round(relacion, 2) if relacion else None,
                        'pasante': bolsa.isThrough, 'cerrada': bolsa.isClosed,      # [FUSION]
                        'fondo': bolsa.bottomType, 'caras': len(caras)}             # [FUSION]
                lista.append(fila)
                if relacion and relacion > cfg['relacion_max']:                     # [REGLA]
                    violaciones.append({
                        'regla': 'relacion_aspecto_cavidad', 'fuente': 'cam',
                        'detalle': 'cavidad reconocida {} x {} mm'.format(mm(bolsa.depth), mm(ancho)),
                        'medido': round(relacion, 2), 'umbral': cfg['relacion_max'],
                        'unidad': 'prof/ancho', 'caras': caras,
                        'ubicacion_mm': punto_mm(bolsa.faces[0].pointOnFace) if caras else None,
                    })
            datos['cavidades'] = lista
        except Exception as error:
            datos['cavidades_error'] = str(error).splitlines()[0]

    with crono.medir('cam_agujeros'):
        try:
            # [FUSION] Pide la Manufacturing Extension; sin ella lanza excepción.
            agujeros = adsk.cam.RecognizedHole.recognizeHolesWithInput(
                [cuerpo], adsk.cam.RecognizedHolesInput.create())
            datos['agujeros'] = [{
                'diametro_mm': mm(agujeros.item(i).topDiameter),
                'largo_mm': mm(agujeros.item(i).totalLength),
                'pasante': agujeros.item(i).isThrough,
                'segmentos': agujeros.item(i).segmentCount,
            } for i in range(agujeros.count)]
        except Exception as error:
            datos['agujeros_error'] = str(error).splitlines()[0]
    return violaciones, datos


def medir_espesores(raiz, cuerpo, cfg, crono):
    violaciones = []
    datos = {}
    planas = [c for c in cuerpo.faces if adsk.core.Plane.cast(c.geometry)]

    with crono.medir('espesor_api_preliminar'):
        valores, sin_resultado, error = [], 0, None
        for cara in planas:
            try:
                ok, espesor = cuerpo.findThicknessAtFace(cara)  # [FUSION] método preliminar, solo caras planas
            except Exception as e:
                error = str(e).splitlines()[0]
                break
            if ok:
                valores.append((espesor, cara.tempId))
            else:
                sin_resultado += 1
        datos['api_preliminar'] = {
            'caras_planas': len(planas), 'con_resultado': len(valores),
            'sin_resultado': sin_resultado, 'error': error,
            'minimo_mm': mm(min(valores)[0]) if valores else None,
            'bajo_umbral': sorted({mm(v) for v, _ in valores if mm(v) < cfg['pared_min_mm']}),  # [REGLA]
        }

    # [CALCULO] Espesor propio: un rayo [FUSION] hacia dentro desde cada cara
    # plana hasta la primera cara opuesta.
    with crono.medir('espesor_por_rayo'):
        pares = {}
        for cara in planas:
            punto = cara.pointOnFace
            normal = normal_de_cara(cara, punto)
            if not normal:
                continue
            adentro = V(-normal.x, -normal.y, -normal.z)
            golpes = [(c, d) for c, d in lanzar_rayo(raiz, punto, adentro)
                      if d > 1e-5 and c.tempId != cara.tempId]
            if not golpes:
                continue
            opuesta, distancia = golpes[0]
            clave = tuple(sorted((cara.tempId, opuesta.tempId)))
            if clave not in pares or distancia < pares[clave][0]:
                pares[clave] = (distancia, punto)
        delgadas = {k: v for k, v in pares.items() if mm(v[0]) < cfg['pared_min_mm']}  # [REGLA]
        for clave, (distancia, punto) in delgadas.items():
            violaciones.append({
                'regla': 'espesor_pared', 'detalle': 'pared delgada entre dos caras planas',
                'medido': mm(distancia), 'umbral': cfg['pared_min_mm'], 'unidad': 'mm',
                'ubicacion_mm': punto_mm(punto), 'caras': list(clave),
            })
        datos['por_rayo'] = {
            'pares_medidos': len(pares),
            'minimo_mm': mm(min(v[0] for v in pares.values())) if pares else None,
            'pares_bajo_umbral': len(delgadas),
        }
    return violaciones, datos


def medir_fresado():
    diseno = diseno_activo()
    cuerpo = cuerpo_principal(diseno)
    if not cuerpo:
        raise RuntimeError('El diseño activo no tiene un cuerpo sólido.')
    raiz = diseno.rootComponent
    cfg = cfg_desde_args(ARGS)
    arriba = vector_unitario(cfg['eje'])

    violaciones, datos, tiempos = revision_rapida(diseno, cuerpo, cfg)
    crono = Crono()

    v, datos['cam'] = reconocer_con_cam(cuerpo, arriba, cfg, crono)
    violaciones += v
    v, datos['espesor'] = medir_espesores(raiz, cuerpo, cfg, crono)
    violaciones += v
    v, datos['accesibilidad'] = medir_accesibilidad(raiz, cuerpo, arriba, crono)
    violaciones += v

    if ARGS.get('analisis_nativo', True):
        with crono.medir('analisis_radio_minimo_nativo'):
            try:
                coleccion = diseno.analyses.minimumRadiusAnalyses
                analisis = coleccion.add(coleccion.createInput([cuerpo]))
                datos['analisis_nativo'] = {
                    'radio_optimo_mm': mm(analisis.optimalMinimumRadius),  # [FUSION] análisis nativo
                    'nota': 'un solo número para todo el cuerpo; la API no dice en qué caras',
                }
                analisis.deleteMe()
            except Exception as error:
                datos['analisis_nativo'] = {'error': str(error).splitlines()[0]}

    with crono.medir('validez_basica'):
        datos['validez'] = validez_basica(cuerpo)
    with crono.medir('trazado'):
        origen, _ = origen_de_caras(diseno)
        trazar(violaciones, origen, parametros_por_origen(diseno), bocetos_por_operacion(diseno))

    tiempos.update(crono.ms)
    por_regla = {}
    for v in violaciones:
        clave = v['regla'] + (' (cam)' if v.get('fuente') == 'cam' else '')
        por_regla[clave] = por_regla.get(clave, 0) + 1

    resumen = ['Diseño: {}   caras: {}   aristas: {}'.format(
                   diseno.parentDocument.name, cuerpo.faces.count, cuerpo.edges.count),
               'Configuración: {}'.format(cfg),
               'Violaciones por regla: {}'.format(por_regla),
               'Aristas cóncavas: {}'.format(datos['aristas']),
               'Redondeos internos: {}'.format(datos['cilindros']['redondeos_internos']),
               'Agujeros (por geometría): {}'.format(datos['cilindros']['agujeros']),
               'Cavidades (por operación): {}'.format(
                   [{k: c.get(k) for k in ('operacion', 'profundidad_mm', 'ancho_mm', 'relacion', 'nota')}
                    for c in datos['cavidades']]),
               'Reconocimiento CAM: {}'.format(datos['cam']),
               'Espesor: {}'.format(datos['espesor']),
               'Accesibilidad: {}'.format(datos['accesibilidad']),
               'Análisis nativo: {}'.format(datos.get('analisis_nativo')),
               'Validez básica: {}'.format(datos['validez']),
               'Tiempos (ms): {}'.format(tiempos),
               'Violaciones trazadas:']
    for v in violaciones:
        resumen.append('  [{regla}] {detalle}: {medido} vs {umbral} {unidad} en {ubicacion_mm}'.format(**v))
        resumen.append('      origen: {}   parámetros: {}'.format(
            ', '.join(v['operaciones']) or 'SIN ORIGEN',
            ', '.join('{}={}'.format(p['nombre'], p['expresion'])
                      for p in v['parametros_candidatos']) or '-'))
    return {'resumen': resumen, 'configuracion': cfg, 'violaciones': violaciones,
            'datos': datos, 'tiempos_ms': tiempos}


result = medir_fresado()
