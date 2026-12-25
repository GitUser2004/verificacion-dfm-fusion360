"""VerificadorDFM - add-in: revisa la pieza mientras se modela y aconseja correcciones.

Capa delgada: conecta los eventos de Fusion y el panel con prototipo/sesion.py,
que tiene toda la lógica y se prueba sin Fusion. Necesita la carpeta del
proyecto completa (usa demos/comun.py, demos/procesos.py y perfiles/).

Arranque: Shift+S > Add-Ins > "+" > elegir esta carpeta > Run.
Opciones: config.json (perfil, modelo, eje de herramienta, pausa_ms).
"""
import json
import os
import sys
import traceback

import adsk.core
import adsk.fusion

NOMBRE = 'VerificadorDFM'
ID_PANEL, ID_BOTON, ID_EVENTO = 'verificadorDFMPanel', 'verificadorDFMBoton', 'verificadorDFMTarea'
ID_BARRA = 'SolidScriptsAddinsPanel'
AQUI = os.path.dirname(os.path.abspath(__file__))
PROTOTIPO = os.path.dirname(AQUI)
PROYECTO = os.path.dirname(PROTOTIPO)

_app = _ui = _verificador = None
_manejadores = []  # Fusion solo guarda referencias débiles
_conexiones = []   # (evento, manejador) para desconectar en stop()


def conectar(evento, clase, funcion):
    class Manejador(clase):
        def notify(self, args):
            try:
                funcion(args)
            except Exception:
                _app.log('[{}] {}'.format(NOMBRE, traceback.format_exc()))

    manejador = Manejador()
    evento.add(manejador)
    _manejadores.append(manejador)
    _conexiones.append((evento, manejador))


def obtener_diseno():
    doc = _app.activeDocument
    return adsk.fusion.Design.cast(doc.products.itemByProductType('DesignProductType')) if doc else None


def pintar(estado):
    panel = _ui.palettes.itemById(ID_PANEL)
    if panel and panel.isVisible:
        panel.sendInfoToHTML('estado', json.dumps(estado, ensure_ascii=False))


def crear_verificador():
    if PROTOTIPO not in sys.path:
        sys.path.insert(0, PROTOTIPO)
    for m in [m for m in sys.modules if m.split('.')[0] in ('motor', 'agente', 'extractor', 'sesion')]:
        del sys.modules[m]  # Fusion no se reinicia entre corridas: vuelve a leer los archivos
    from agente.modelos import crear
    from motor.catalogo import umbrales_fresado
    from sesion import Verificador, cargar_comun

    with open(os.path.join(AQUI, 'config.json'), encoding='utf-8') as f:
        config = json.load(f)
    with open(os.path.join(PROYECTO, 'perfiles', config['perfil'] + '.json'), encoding='utf-8') as f:
        umbrales = umbrales_fresado(json.load(f))
    return Verificador(cargar_comun(os.path.join(PROYECTO, 'demos')), umbrales, crear(config['modelo']),
                       obtener_diseno, pintar, despertar=lambda: _app.fireCustomEvent(ID_EVENTO),
                       libre=lambda: _ui.activeCommand == 'SelectCommand',
                       eje=config['eje'], pausa_ms=config['pausa_ms'])


def senalar(tokens):
    """Selecciona las caras y centra la cámara sin girarla."""
    diseno = obtener_diseno()
    caras = [e for t in tokens for e in (diseno.findEntityByToken(t) if diseno else [])]
    if not caras:
        return
    _ui.activeSelections.clear()
    caja = caras[0].boundingBox.copy()
    for cara in caras:
        _ui.activeSelections.add(cara)
        caja.combine(cara.boundingBox)
    a, b = caja.minPoint, caja.maxPoint
    centro = adsk.core.Point3D.create((a.x + b.x) / 2, (a.y + b.y) / 2, (a.z + b.z) / 2)
    vista = _app.activeViewport
    camara = vista.camera
    ojo = centro.copy()
    ojo.translateBy(camara.target.vectorTo(camara.eye))
    camara.isSmoothTransition = False  # con True cada clic tardaba 560 ms
    camara.target, camara.eye = centro, ojo
    vista.camera = camara


def desde_html(args):
    """Solo encola: lo que cambia el modelo corre después, en el evento propio."""
    mensaje = adsk.core.HTMLEventArgs.cast(args)
    mensaje.returnData = 'OK'
    datos = json.loads(mensaje.data) if mensaje.data else {}
    if mensaje.action == 'senalar':
        senalar(_verificador.tokens(**datos))
    elif mensaje.action in ('revisar', 'automatico', 'aconsejar', 'aplicar', 'revertir'):
        _verificador.encolar(mensaje.action, **datos)


def mostrar_panel():
    panel = _ui.palettes.itemById(ID_PANEL)
    if not panel:
        url = os.path.join(AQUI, 'panel.html').replace('\\', '/')
        panel = _ui.palettes.add(ID_PANEL, 'Verificador DFM', url, False, True, True, 340, 560, True)
        conectar(panel.incomingFromHTML, adsk.core.HTMLEventHandler, desde_html)
        panel.dockingState = adsk.core.PaletteDockingStates.PaletteDockStateRight
    panel.isVisible = True
    # el panel pide la primera revisión cuando termina de cargar


def boton_creado(args):
    orden = adsk.core.CommandCreatedEventArgs.cast(args).command

    def ejecutar(_):
        mostrar_panel()
        _verificador.encolar('revisar')
    conectar(orden.execute, adsk.core.CommandEventHandler, ejecutar)


def quitar_interfaz():
    panel = _ui.palettes.itemById(ID_PANEL)
    if panel:
        panel.deleteMe()
    barra = _ui.allToolbarPanels.itemById(ID_BARRA)
    control = barra.controls.itemById(ID_BOTON) if barra else None
    if control:
        control.deleteMe()
    definicion = _ui.commandDefinitions.itemById(ID_BOTON)
    if definicion:
        definicion.deleteMe()


def run(context):
    global _app, _ui, _verificador
    try:
        _app = adsk.core.Application.get()
        _ui = _app.userInterface
        quitar_interfaz()
        _app.unregisterCustomEvent(ID_EVENTO)  # por si una corrida anterior quedó a medias
        _verificador = crear_verificador()
        conectar(_app.registerCustomEvent(ID_EVENTO), adsk.core.CustomEventHandler,
                 lambda a: _verificador.atender())
        definicion = _ui.commandDefinitions.addButtonDefinition(ID_BOTON, 'Verificador DFM',
                                                                'Muestra el panel del verificador')
        conectar(definicion.commandCreated, adsk.core.CommandCreatedEventHandler, boton_creado)
        _ui.allToolbarPanels.itemById(ID_BARRA).controls.addCommand(definicion)
        conectar(_ui.commandTerminated, adsk.core.ApplicationCommandEventHandler,
                 lambda a: _verificador.quiza_cambio())
        conectar(_app.documentActivated, adsk.core.DocumentEventHandler,
                 lambda a: _verificador.quiza_cambio())
        mostrar_panel()
    except Exception:
        if _ui:
            _ui.messageBox('{} no pudo iniciar:\n{}'.format(NOMBRE, traceback.format_exc()))


def stop(context):
    global _verificador
    try:
        for evento, manejador in _conexiones:
            try:
                evento.remove(manejador)
            except Exception:
                pass  # el evento de un panel o comando ya borrado
        _conexiones.clear()
        _manejadores.clear()
        if _verificador:
            _verificador.cerrar()
            _verificador = None
        _app.unregisterCustomEvent(ID_EVENTO)
        quitar_interfaz()
    except Exception:
        _app.log('[{}] {}'.format(NOMBRE, traceback.format_exc()))
