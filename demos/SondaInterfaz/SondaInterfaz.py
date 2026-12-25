"""SondaInterfaz - add-in de prueba de la interfaz: panel HTML, botones y diálogo.

Crea un panel acoplado (paleta) con una lista de errores, dos botones en
Utilities > Add-Ins y un diálogo de comando nativo, y anota en
salidas/interfaz.jsonl lo que pasa: mensajes en ambos sentidos, tiempos,
selecciones, cierre del panel y fin del diálogo.

La lista la manda quien use el panel (ver demos/16_panel.py) con
palette.sendInfoToHTML('lista', json). El add-in no calcula reglas.
"""
import json
import os
import time
import traceback

import adsk.core
import adsk.fusion

NOMBRE = 'SondaInterfaz'
ID_PANEL = 'sondaInterfazPanel'
ID_BOTON = 'sondaInterfazBoton'
ID_DIALOGO = 'sondaInterfazDialogo'
ID_BARRA = 'SolidScriptsAddinsPanel'
AQUI = os.path.dirname(os.path.abspath(__file__))
SALIDA = os.path.join(os.path.dirname(os.path.dirname(AQUI)), 'salidas', 'interfaz.jsonl')

_app = None
_ui = None
_manejadores = []  # Fusion solo guarda referencias débiles
_conexiones = []   # (evento, manejador) para desconectar en stop()


def escribir(evento, **datos):
    registro = {'evento': evento, **datos,
                't': time.strftime('%H:%M:%S') + '.{:03d}'.format(int(time.time() * 1000) % 1000)}
    with open(SALIDA, 'a', encoding='utf-8') as f:
        f.write(json.dumps(registro, ensure_ascii=False, default=str) + '\n')


def conectar(evento, clase, funcion):
    """Crea un manejador de la clase dada que llama a funcion(args) y lo guarda."""
    class Manejador(clase):
        def notify(self, args):
            try:
                funcion(args)
            except Exception:
                escribir('error', detalle=traceback.format_exc())

    manejador = Manejador()
    evento.add(manejador)
    _manejadores.append(manejador)
    _conexiones.append((evento, manejador))


def senalar(token):
    """Selecciona la entidad y centra la cámara en ella sin cambiar la orientación."""
    diseno = adsk.fusion.Design.cast(_app.activeProduct)
    halladas = diseno.findEntityByToken(token) if diseno else []
    if not halladas:
        return {'ok': False, 'motivo': 'la entidad ya no existe'}
    cara = halladas[0]
    _ui.activeSelections.clear()
    _ui.activeSelections.add(cara)
    caja = cara.boundingBox
    a, b = caja.minPoint, caja.maxPoint
    centro = adsk.core.Point3D.create((a.x + b.x) / 2, (a.y + b.y) / 2, (a.z + b.z) / 2)
    vista = _app.activeViewport
    camara = vista.camera
    mirada = camara.target.vectorTo(camara.eye)
    ojo = centro.copy()
    ojo.translateBy(mirada)
    camara.isSmoothTransition = False  # con True cada clic tardaba 560 ms
    camara.target = centro
    camara.eye = ojo
    vista.camera = camara
    return {'ok': True, 'seleccion': _ui.activeSelections.count}


def desde_html(args):
    mensaje = adsk.core.HTMLEventArgs.cast(args)
    datos = json.loads(mensaje.data) if mensaje.data and mensaje.data[0] in '{[' else mensaje.data
    if mensaje.action == 'senalar':
        inicio = time.perf_counter()
        respuesta = senalar(datos['token'])
        respuesta['ms_python'] = round((time.perf_counter() - inicio) * 1000, 2)
        mensaje.returnData = json.dumps(respuesta)
        escribir('senalar', indice=datos.get('i'), **respuesta)
    else:
        mensaje.returnData = 'OK'
        escribir('html_' + mensaje.action, datos=datos)


def panel_cerrado(args):
    escribir('panel_cerrado')


def seleccion_cambiada(args):
    tipos = [s.entity.objectType.split('::')[-1] for s in args.currentSelection]
    escribir('seleccion', tipos=tipos)
    panel = _ui.palettes.itemById(ID_PANEL)
    if panel and panel.isVisible:
        panel.sendInfoToHTML('seleccion', ', '.join(tipos))


def mostrar_panel():
    panel = _ui.palettes.itemById(ID_PANEL)
    if not panel:
        url = os.path.join(AQUI, 'panel.html').replace('\\', '/')
        panel = _ui.palettes.add(ID_PANEL, 'Sonda: errores', url, False, True, True, 320, 480, True)
        conectar(panel.incomingFromHTML, adsk.core.HTMLEventHandler, desde_html)
        conectar(panel.closed, adsk.core.UserInterfaceGeneralEventHandler, panel_cerrado)
        panel.dockingState = adsk.core.PaletteDockingStates.PaletteDockStateRight
    panel.isVisible = True
    escribir('panel_visible', acoplado=panel.dockingState, ancho=panel.width, alto=panel.height,
             en_el_lienzo=getattr(panel, 'isDockedInCanvas', None))


def boton_creado(args):
    orden = adsk.core.CommandCreatedEventArgs.cast(args).command
    conectar(orden.execute, adsk.core.CommandEventHandler, lambda a: mostrar_panel())


def dialogo_creado(args):
    orden = adsk.core.CommandCreatedEventArgs.cast(args).command
    entradas = orden.commandInputs
    entradas.addTextBoxCommandInput('aviso', 'Aviso', 'Diálogo nativo de prueba', 2, True)
    lista = entradas.addDropDownCommandInput('error', 'Error', adsk.core.DropDownStyles.TextListDropDownStyle)
    for n, texto in enumerate(('radio_interno_minimo', 'pared_minima', 'relacion_de_cavidad')):
        lista.listItems.add(texto, n == 0)
    entradas.addSelectionInput('cara', 'Cara', 'Elige una cara').addSelectionFilter('Faces')
    escribir('dialogo_abierto')

    def fin(a):
        razon = adsk.core.CommandEventArgs.cast(a).terminationReason
        nombres = {getattr(adsk.core.CommandTerminationReason, n): n
                   for n in dir(adsk.core.CommandTerminationReason) if n.endswith('TerminationReason')}
        escribir('dialogo_cerrado', razon=nombres.get(razon, razon))

    conectar(orden.destroy, adsk.core.CommandEventHandler, fin)


def crear_boton(id_orden, nombre, descripcion, al_crear):
    anterior = _ui.commandDefinitions.itemById(id_orden)
    if anterior:
        anterior.deleteMe()
    definicion = _ui.commandDefinitions.addButtonDefinition(id_orden, nombre, descripcion)
    conectar(definicion.commandCreated, adsk.core.CommandCreatedEventHandler, al_crear)
    barra = _ui.allToolbarPanels.itemById(ID_BARRA)
    control = barra.controls.itemById(id_orden) or barra.controls.addCommand(definicion)
    escribir('boton_creado', id=id_orden, barra=barra.name, visible=control.isVisible)


def quitar_interfaz():
    panel = _ui.palettes.itemById(ID_PANEL)
    if panel:
        panel.deleteMe()
    barra = _ui.allToolbarPanels.itemById(ID_BARRA)
    for id_orden in (ID_BOTON, ID_DIALOGO):
        control = barra.controls.itemById(id_orden) if barra else None
        if control:
            control.deleteMe()
        definicion = _ui.commandDefinitions.itemById(id_orden)
        if definicion:
            definicion.deleteMe()


def run(context):
    global _app, _ui
    try:
        _app = adsk.core.Application.get()
        _ui = _app.userInterface
        os.makedirs(os.path.dirname(SALIDA), exist_ok=True)
        quitar_interfaz()
        crear_boton(ID_BOTON, 'Sonda: panel de errores', 'Muestra el panel de prueba', boton_creado)
        crear_boton(ID_DIALOGO, 'Sonda: diálogo nativo', 'Abre un diálogo de comando', dialogo_creado)
        conectar(_ui.activeSelectionChanged, adsk.core.ActiveSelectionEventHandler, seleccion_cambiada)
        mostrar_panel()
        escribir('sonda_iniciada')
    except Exception:
        escribir('error', detalle=traceback.format_exc())


def stop(context):
    try:
        for evento, manejador in _conexiones:
            try:
                evento.remove(manejador)
            except Exception:
                pass  # el evento de un panel o comando ya borrado
        _conexiones.clear()
        _manejadores.clear()
        quitar_interfaz()
        escribir('sonda_detenida')
    except Exception:
        escribir('error', detalle=traceback.format_exc())
