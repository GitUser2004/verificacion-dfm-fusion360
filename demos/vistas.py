"""Resaltar defectos y guardar capturas de la vista. Se ejecuta DENTRO de Fusion.

Lo usan las demos 11 y 13. puente.py carga este archivo después de piezas.py.

La captura usa Viewport.saveAsImageFileWithOptions: Fusion vuelve a dibujar
la vista en memoria, así que no hace falta ver la pantalla. Las caras del
defecto se pintan con una apariencia roja; las líneas de espesor cero se
marcan con un tubo rojo dibujado como gráfico auxiliar (no es parte del modelo).
"""

from typing import TYPE_CHECKING

if TYPE_CHECKING:  # Solo para el editor; dentro de Fusion estos nombres los inyecta puente.py.
    from comun import *

ANCHO, ALTO = 1200, 800
VISTA = (1.0, -1.35, 1.05)   # desde adelante, a la derecha y arriba (Z hacia arriba)


# ---------------------------------------------------------------- resaltar

def apariencia_roja(diseno):
    """[FUSION] Apariencia nueva en el diseño, de color rojo puro."""
    existente = diseno.appearances.itemByName('Defecto')
    if existente:
        return existente
    roja = diseno.appearances.add('Defecto', adsk.core.AppearanceSurfaceTypes.OpaqueAppearanceSurface)
    roja.color = adsk.core.Color.create(215, 25, 30, 255)
    return roja


def caras_a_resaltar(cuerpos, modo, cfg):
    """[CALCULO] Caras y aristas del defecto según el indicador del caso, y el
    valor medido. Devuelve (caras, aristas, texto)."""
    caras, texto = _caras_del_defecto(cuerpos, modo, cfg)
    if modo != 'no_variedad':
        return caras, [], texto
    principal = max(cuerpos, key=lambda c: c.volume)
    aristas = [a for a in principal.edges if not a.isDegenerate and a.coEdges.count != 2]
    return [], aristas, '{} aristas no variedad'.format(len(aristas)) if aristas else None


def _caras_del_defecto(cuerpos, modo, cfg):
    principal = max(cuerpos, key=lambda c: c.volume)
    if modo == 'separacion':
        s = separacion_minima(principal, cfg['interes_mm'] / 10.0)
        if s.get('valor_mm') is None:
            return [], None
        caras = [c for cid in s['caras'] for c in principal.findByTempId(cid)]
        return caras, '{} de {} mm'.format(s['tipo'], s['valor_mm'])
    if modo == 'filo':
        peor = None
        for arista in principal.convexEdges:
            if arista.faces.count != 2:
                continue
            punto = arista.pointOnEdge
            n1 = normal_de_cara(arista.faces.item(0), punto)
            n2 = normal_de_cara(arista.faces.item(1), punto)
            if not n1 or not n2:
                continue
            angulo = math.degrees(math.pi - n1.angleTo(n2))
            if peor is None or angulo < peor[0]:
                peor = (angulo, arista)
        if not peor or peor[0] >= cfg['angulo_filo_grados']:
            return [], None
        return [peor[1].faces.item(i) for i in range(2)], 'filo de {:.1f}°'.format(peor[0])
    if modo == 'vacio':
        caras = [c for cuerpo in cuerpos for s in cuerpo.shells if s.isVoid for c in s.faces]
        return caras, '{} caras de un vacío interno'.format(len(caras)) if caras else None
    if modo == 'partida':
        sobrantes = [c for c in cuerpos if c is not principal]
        caras = [cara for c in sobrantes for cara in c.faces]
        return caras, '{} cuerpos sólidos'.format(len(cuerpos)) if sobrantes else None
    return [], None


def marcar_aristas(diseno, aristas):
    """Dibuja un tubo rojo de 0.7 mm sobre cada arista recta, como gráfico
    auxiliar: no forma parte del modelo, solo de la imagen."""
    grupo = diseno.rootComponent.customGraphicsGroups.add()
    temporal = adsk.fusion.TemporaryBRepManager.get()
    efecto = adsk.fusion.CustomGraphicsSolidColorEffect.create(adsk.core.Color.create(235, 20, 20, 255))
    for arista in aristas:
        linea = adsk.core.Line3D.cast(arista.geometry)
        if not linea:
            continue
        tubo = temporal.createCylinderOrCone(linea.startPoint, 0.035, linea.endPoint, 0.035)
        if tubo:
            grafico = grupo.addBRepBody(tubo)
            grafico.color = efecto
            grafico.depthPriority = 1   # que se vea aunque quede dentro de una cara


def preparar_vista(diseno, caras, aristas, opacidad, vista_caso):
    """Oculta bocetos y planos, pinta caras y aristas, ajusta opacidad y cámara."""
    raiz = diseno.rootComponent
    for boceto in raiz.sketches:
        seguro(lambda: setattr(boceto, 'isLightBulbOn', False))
    for plano in raiz.constructionPlanes:
        seguro(lambda: setattr(plano, 'isLightBulbOn', False))
    for grupo in list(raiz.customGraphicsGroups):  # gráficos de una captura anterior
        seguro(grupo.deleteMe)
    if aristas:
        marcar_aristas(diseno, aristas)
    origen = adsk.core.AppearanceSourceTypes.OverrideAppearanceSource
    cuerpos = [c for c in raiz.bRepBodies if c.isSolid]
    for cuerpo in cuerpos:
        for cara in cuerpo.faces:  # quitar el rojo de una captura anterior
            if seguro(lambda: cara.appearanceSourceType) == origen:
                seguro(lambda: setattr(cara, 'appearance', None))
        cuerpo.opacity = opacidad if opacidad else 1.0
    roja = apariencia_roja(diseno)
    for cara in caras:
        seguro(lambda: setattr(cara, 'appearance', roja))

    # La vista del caso es una dirección (encuadre automático) o un dict con
    # dirección, punto a mirar, ancho visible en mm y si lleva corte por XZ.
    opciones = vista_caso if isinstance(vista_caso, dict) else {'direccion': vista_caso}
    if opciones.get('corte') and diseno.analyses.sectionAnalyses.count == 0:
        secciones = diseno.analyses.sectionAnalyses
        secciones.add(secciones.createInput(raiz.xZConstructionPlane, 0.0))

    vista = APP.activeViewport
    vista.visualStyle = adsk.core.VisualStyles.ShadedWithVisibleEdgesOnlyVisualStyle
    if 'objetivo_mm' in opciones:
        centro = P(*[v / 10.0 for v in opciones['objetivo_mm']])
    else:
        caja = cuerpos[0].boundingBox.copy()
        for cuerpo in cuerpos[1:]:
            caja.combine(cuerpo.boundingBox)
        centro = P((caja.minPoint.x + caja.maxPoint.x) / 2, (caja.minPoint.y + caja.maxPoint.y) / 2,
                   (caja.minPoint.z + caja.maxPoint.z) / 2)
    d = vector_unitario(opciones['direccion'])
    camara = vista.camera
    camara.cameraType = adsk.core.CameraTypes.OrthographicCameraType
    camara.isSmoothTransition = False
    camara.target = centro
    camara.eye = P(centro.x + d.x * 100, centro.y + d.y * 100, centro.z + d.z * 100)
    camara.upVector = V(0, 0, 1)
    if 'ancho_mm' in opciones:
        camara.isFitView = False
        ancho = opciones['ancho_mm'] / 10.0
        camara.setExtents(ancho, ancho * ALTO / ANCHO)
    else:
        camara.isFitView = True
    vista.camera = camara
    vista.refresh()


def capturar(diseno, carpeta, nombre, etiqueta, modo, opacidad, direccion, cfg):
    raiz = diseno.rootComponent
    cuerpos = [c for c in raiz.bRepBodies if c.isSolid]
    caras, aristas, medido = caras_a_resaltar(cuerpos, modo, cfg) if modo else ([], [], None)
    preparar_vista(diseno, caras, aristas, opacidad, direccion)
    ruta = os.path.join(carpeta, '{}_{}.png'.format(nombre, etiqueta))
    opciones = adsk.core.SaveImageFileOptions.create(ruta)
    opciones.width, opciones.height = ANCHO, ALTO
    opciones.isAntiAliased = True
    ok = APP.activeViewport.saveAsImageFileWithOptions(opciones)
    _, alertas = indicadores_geometricos(diseno, cfg)       # [CALCULO] incluye operaciones sin efecto
    historial = recorrer_historial(diseno)                  # [FUSION]
    return {
        'etiqueta': etiqueta, 'archivo': os.path.basename(ruta), 'guardada': bool(ok),
        'parametros': {p.name: p.expression for p in diseno.userParameters},
        'operaciones': len(historial),
        'fusion': [f"{f['nombre']} {f['salud']}: {limpiar_mensaje(f['mensaje']) or ''}"[:140]
                   for f in historial if f['salud'] not in ('Healthy', None)],
        'resaltado': medido, 'caras_rojas': len(caras), 'aristas_rojas': len(aristas), 'alertas': alertas,
        'huella': list(huella_del_diseno(diseno)),
    }


def capturar_caso(caso, cfg, conservar, carpeta, nombre=None):
    """Construye la pieza, aplica los pasos y captura los que llevan etiqueta.
    Las imágenes se llaman <nombre>_<etiqueta>.png (nombre: la clave del caso)."""
    clave, titulo, constructor, pasos, modo, opacidad, direccion, explicacion = caso
    nombre = nombre or clave
    diseno = nuevo_diseno_parametrico()
    fila = {'clave': clave, 'titulo': titulo, 'explicacion': explicacion, 'parametro': pasos[0][0],
            'imagenes': []}
    try:
        constructor(diseno)
        for parametro, valor, etiqueta in pasos:
            p = diseno.userParameters.itemByName(parametro)
            try:
                p.expression = valor
            except Exception as error:
                fila.setdefault('excepciones', []).append('{}={}: {}'.format(parametro, valor, str(error).splitlines()[0]))
            if etiqueta:
                fila['imagenes'].append(capturar(diseno, carpeta, nombre, etiqueta, modo, opacidad,
                                                 direccion, cfg))
    except Exception:
        fila['error'] = traceback.format_exc()
    finally:
        if conservar != clave:
            seguro(lambda: diseno.parentDocument.close(False))
    return fila
