"""Demo 15 - Señalar un error en la vista 3D: qué hace cada técnica de la API.

Construye la pieza semilla (demo 01), toma una violación con caras y la señala de
seis maneras. De cada una mide el tiempo, qué cambia en el diseño (historial,
revisión del cuerpo, apariencias, gráficos, selección) y guarda una imagen.
Después recalcula la pieza para ver qué marcas sobreviven.

ARGS:
  paso=probar     (por defecto) construye la pieza y corre todo
  paso=estado     solo informa cómo está ahora el documento activo
  paso=deshacer   lanza el comando Undo (se ejecuta al terminar la demo)
  regla=<nombre>  regla a señalar (por defecto, la primera violación con caras)
Escribe: un documento nuevo sin guardar e imágenes en salidas/interfaz/.
"""

from typing import TYPE_CHECKING

if TYPE_CHECKING:  # Solo para el editor; dentro de Fusion estos nombres los inyecta puente.py.
    from entorno_fusion import *

CARPETA = os.path.join(os.path.dirname(DEMOS_DIR), 'salidas', 'interfaz')


def estado(diseno):
    """Lo que puede ensuciar una técnica de señalado."""
    raiz = diseno.rootComponent
    cuerpo = cuerpo_principal(diseno)
    propia = adsk.core.AppearanceSourceTypes.FaceAppearanceSource
    return {
        'historial': seguro(lambda: diseno.timeline.count),
        'revision_cuerpo': cuerpo.revisionId,
        'apariencias': diseno.appearances.count,
        'caras_pintadas': sum(1 for c in cuerpo.faces if seguro(lambda: c.appearanceSourceType) == propia),
        'opacidad': round(cuerpo.opacity, 2),
        'grupos_graficos': raiz.customGraphicsGroups.count,
        'seleccion': UI.activeSelections.count,
    }


def cambios(antes, ahora):
    return {k: [antes[k], ahora[k]] for k in antes if antes[k] != ahora[k]}


def captura(nombre):
    ruta = os.path.join(CARPETA, nombre + '.png')
    APP.activeViewport.refresh()
    return bool(APP.activeViewport.saveAsImageFile(ruta, 900, 600))


def centro(caras):
    caja = caras[0].boundingBox.copy()
    for cara in caras[1:]:
        caja.combine(cara.boundingBox)
    a, b = caja.minPoint, caja.maxPoint
    return P((a.x + b.x) / 2, (a.y + b.y) / 2, (a.z + b.z) / 2), a.distanceTo(b)


# ---------------------------------------------------------------- técnicas

def por_seleccion(diseno, caras, texto):
    UI.activeSelections.clear()
    for cara in caras:
        UI.activeSelections.add(cara)


def por_copia_grafica(diseno, caras, texto):
    """Copia de las caras como gráfico auxiliar: no toca el modelo."""
    grupo = diseno.rootComponent.customGraphicsGroups.add()
    temporal = adsk.fusion.TemporaryBRepManager.get()
    rojo = adsk.fusion.CustomGraphicsSolidColorEffect.create(adsk.core.Color.create(235, 20, 20, 255))
    for cara in caras:
        grafico = grupo.addBRepBody(temporal.copy(cara))
        grafico.color = rojo
        grafico.depthPriority = 1


def por_etiqueta(diseno, caras, texto):
    """Texto flotante que mira a la cámara, con una línea hasta la cara.
    Va por encima de la pieza: dentro del material queda tapado aunque se le
    suba depthPriority."""
    grupo = diseno.rootComponent.customGraphicsGroups.add()
    punto = caras[0].pointOnFace
    alto = cuerpo_principal(diseno).boundingBox.maxPoint.z + 1.0
    arriba = P(punto.x, punto.y, alto)
    lugar = adsk.core.Matrix3D.create()
    lugar.translation = V(arriba.x, arriba.y, arriba.z)
    rotulo = grupo.addText(texto, 'Arial', 0.35, lugar)
    rotulo.billBoarding = adsk.fusion.CustomGraphicsBillBoard.create(arriba)
    rotulo.color = adsk.fusion.CustomGraphicsSolidColorEffect.create(adsk.core.Color.create(235, 20, 20, 255))
    linea = adsk.fusion.CustomGraphicsCoordinates.create(
        [punto.x, punto.y, punto.z, arriba.x, arriba.y, arriba.z])
    grupo.addLines(linea, [0, 1], False)


def por_apariencia(diseno, caras, texto):
    roja = apariencia_roja(diseno)
    for cara in caras:
        cara.appearance = roja


def por_transparencia(diseno, caras, texto):
    cuerpo_principal(diseno).opacity = 0.35


def por_camara(diseno, caras, texto):
    """Mira la cara de frente e inclinado, encuadrando su caja."""
    punto, diagonal = centro(caras)
    normal = normal_de_cara(caras[0], caras[0].pointOnFace) or V(1, -1, 1)
    normal.normalize()
    direccion = V(normal.x + 0.5, normal.y - 0.7, normal.z + 0.9)
    direccion.normalize()
    vista = APP.activeViewport
    camara = vista.camera
    camara.cameraType = adsk.core.CameraTypes.OrthographicCameraType
    camara.isSmoothTransition = bool(ARGS.get('suave', False))
    camara.isFitView = False
    camara.target = punto
    camara.eye = P(punto.x + direccion.x * 100, punto.y + direccion.y * 100, punto.z + direccion.z * 100)
    camara.upVector = V(0, 0, 1)
    ancho = max(diagonal * 3, 3.0)
    camara.setExtents(ancho, ancho * 2 / 3)
    vista.camera = camara


TECNICAS = [
    ('seleccion', por_seleccion),
    ('copia_grafica', por_copia_grafica),
    ('etiqueta', por_etiqueta),
    ('apariencia', por_apariencia),
    ('transparencia', por_transparencia),
    ('camara', por_camara),
]


def limpiar(diseno):
    UI.activeSelections.clear()
    for grupo in list(diseno.rootComponent.customGraphicsGroups):
        grupo.deleteMe()
    cuerpo = cuerpo_principal(diseno)
    cuerpo.opacity = 1.0
    propia = adsk.core.AppearanceSourceTypes.FaceAppearanceSource
    for cara in cuerpo.faces:
        if seguro(lambda: cara.appearanceSourceType) == propia:
            cara.appearance = None


def probar():
    os.makedirs(CARPETA, exist_ok=True)
    ruta = os.path.join(DEMOS_DIR, '01_semilla_manufactura.py')
    with open(ruta, encoding='utf-8') as f:
        exec(compile(f.read(), ruta, 'exec'), dict(globals()))  # abre un documento nuevo
    diseno = diseno_activo()
    violaciones = revisar_proceso('fresado', diseno)
    con_caras = [v for v in violaciones if v.get('caras')]
    if ARGS.get('regla'):
        con_caras = [v for v in con_caras if v['regla'] == ARGS['regla']] or con_caras
    violacion = con_caras[0]
    cuerpo = cuerpo_principal(diseno)
    fichas = [c.entityToken for i in violacion['caras'] for c in cuerpo.findByTempId(i)]
    caras = [diseno.findEntityByToken(t)[0] for t in fichas]
    texto = '{}: {} {}'.format(violacion['regla'], violacion['medido'], violacion['unidad'])

    APP.activeViewport.fit()
    captura('00_sin_marca')
    filas = []
    for nombre, tecnica in TECNICAS:
        limpiar(diseno)
        APP.activeViewport.fit()
        antes = estado(diseno)
        crono = Crono()
        error = None
        try:
            with crono.medir('aplicar'):
                tecnica(diseno, caras, texto)
            with crono.medir('redibujar'):
                APP.activeViewport.refresh()
                adsk.doEvents()
        except Exception:
            error = traceback.format_exc().splitlines()[-1]
        filas.append({'tecnica': nombre, 'ms': crono.ms, 'cambia': cambios(antes, estado(diseno)),
                      'captura': captura(nombre), 'error': error})

    # ¿Qué sobrevive a un recálculo? Se dejan todas las marcas puestas y se mueve un parámetro.
    limpiar(diseno)
    for nombre, tecnica in TECNICAS:
        seguro(lambda: tecnica(diseno, caras, texto))
    antes = estado(diseno)
    numericos = [p for p in diseno.userParameters if p.value]
    movido = None
    if numericos:
        p = numericos[0]
        original = p.expression
        p.expression = '({}) * 1.02'.format(original)
        movido = p.name
    else:
        p = diseno.allParameters.item(0)
        original = p.expression
        p.expression = '({}) * 1.02'.format(original)
        movido = p.name
    adsk.doEvents()
    despues = estado(diseno)
    vivas = sum(1 for t in fichas if diseno.findEntityByToken(t))
    captura('99_tras_recalculo')
    p.expression = original
    return {
        'violacion': texto, 'caras': len(caras), 'violaciones_totales': len(violaciones), 'tecnicas': filas,
        'recalculo': {'parametro': movido, 'antes': antes, 'despues': despues,
                      'cambia': cambios(antes, despues), 'caras_reencontradas_por_ficha': vivas},
    }


paso = ARGS.get('paso', 'probar')
if paso == 'probar':
    result = probar()
    result['resumen'] = ['{violacion} ({caras} caras)'.format(**result)] + [
        '{tecnica:<14} {ms}  cambia={cambia}  error={error}'.format(**f) for f in result['tecnicas']
    ] + ['tras recalcular: {}'.format(result['recalculo'])]
else:
    diseno = diseno_activo()
    if paso == 'deshacer':
        UI.commandDefinitions.itemById('UndoCommand').execute()
    result = {'documento': APP.activeDocument.name, 'estado': estado(diseno)}
    result['resumen'] = [str(result)]
