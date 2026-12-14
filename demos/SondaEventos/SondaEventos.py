"""SondaEventos - registra qué eventos dispara Fusion mientras modelas a mano.

La API no tiene un evento "se creó o editó una operación". Lo único que hay
son eventos de comandos. Este add-in los escucha y, cada vez que un comando
termina, toma una foto barata del diseño (historial, salud, revisión de cada
cuerpo y boceto) y la compara con la anterior. Así se ve:
  - qué comandos cambian el modelo y cuáles no;
  - si deshacer, editar una operación o cambiar parámetros también avisan;
  - cuánto cuesta saber "¿cambió algo?" tras cada comando.

Salida: <proyecto>/salidas/eventos.jsonl (una línea JSON por evento).
Arranque: Shift+S > Add-Ins > "+" > elegir esta carpeta > Run.
"""
import json
import os
import time
import traceback

import adsk.core
import adsk.fusion

NOMBRE = 'SondaEventos'
PROYECTO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SALIDA = os.path.join(PROYECTO, 'salidas', 'eventos.jsonl')

_app = None
_ui = None
_manejadores = []  # Fusion solo guarda referencias débiles
_conexiones = []   # (evento, manejador) para desconectar en stop()
_foto_anterior = {}

SALUD = {getattr(adsk.fusion.FeatureHealthStates, n): n[:-len('FeatureHealthState')]
         for n in dir(adsk.fusion.FeatureHealthStates) if n.endswith('FeatureHealthState')}
RAZON = {getattr(adsk.core.CommandTerminationReason, n): n[:-len('TerminationReason')]
         for n in dir(adsk.core.CommandTerminationReason) if n.endswith('TerminationReason')}


def escribir(registro):
    registro['t'] = time.strftime('%H:%M:%S') + '.{:03d}'.format(int(time.time() * 1000) % 1000)
    with open(SALIDA, 'a', encoding='utf-8') as f:
        f.write(json.dumps(registro, ensure_ascii=False, default=str) + '\n')


def foto():
    """Estado barato del diseño activo, o None si no hay diseño."""
    doc = _app.activeDocument
    producto = doc.products.itemByProductType('DesignProductType') if doc else None
    diseno = adsk.fusion.Design.cast(producto)
    if not diseno:
        return None
    estado = {'documento': doc.name}
    try:
        historial = diseno.timeline
        salud = {}
        for i in range(historial.count):
            nombre = SALUD.get(historial.item(i).healthState)
            salud[nombre] = salud.get(nombre, 0) + 1
        estado['historial'] = historial.count
        estado['marcador'] = historial.markerPosition
        estado['salud'] = salud
    except Exception:
        estado['historial'] = None  # modelado directo: no hay historial
    cuerpos, bocetos = {}, {}
    for componente in diseno.allComponents:
        for cuerpo in componente.bRepBodies:
            cuerpos[cuerpo.name] = cuerpo.revisionId
        for boceto in componente.sketches:
            bocetos[boceto.name] = boceto.revisionId
    estado['cuerpos'] = cuerpos
    estado['bocetos'] = bocetos
    estado['parametros'] = diseno.allParameters.count
    edicion = diseno.activeEditObject
    estado['editando'] = edicion.objectType.split('::')[-1] if edicion else None
    return estado


def diferencias(antes, ahora):
    if antes is None or ahora is None:
        return ['sin foto previa'] if ahora else []
    cambios = []
    for clave in ('historial', 'marcador', 'salud', 'parametros', 'editando'):
        if antes.get(clave) != ahora.get(clave):
            cambios.append(clave)
    for clave in ('cuerpos', 'bocetos'):
        a, b = antes.get(clave, {}), ahora.get(clave, {})
        if set(a) != set(b):
            cambios.append(clave + ' (alta o baja)')
        elif any(a[n] != b[n] for n in a):
            cambios.append(clave + ' (modificado)')
    return cambios


class ComandoHandler(adsk.core.ApplicationCommandEventHandler):
    def __init__(self, evento):
        super().__init__()
        self.evento = evento

    def notify(self, args):
        try:
            registro = {'evento': self.evento, 'comando': args.commandId}
            if self.evento == 'commandTerminated':
                registro['razon'] = RAZON.get(args.terminationReason)
                inicio = time.perf_counter()
                ahora = foto()
                registro['ms_foto'] = round((time.perf_counter() - inicio) * 1000.0, 2)
                clave = ahora['documento'] if ahora else None
                registro['cambios'] = diferencias(_foto_anterior.get(clave), ahora)
                if ahora:
                    registro['historial'] = ahora.get('historial')
                    registro['marcador'] = ahora.get('marcador')
                    registro['salud'] = ahora.get('salud')
                    registro['editando'] = ahora.get('editando')
                    _foto_anterior[clave] = ahora
            escribir(registro)
        except Exception:
            escribir({'evento': 'error', 'detalle': traceback.format_exc()})


class DocumentoHandler(adsk.core.DocumentEventHandler):
    def __init__(self, evento):
        super().__init__()
        self.evento = evento

    def notify(self, args):
        try:
            escribir({'evento': self.evento, 'documento': args.document.name if args.document else None})
        except Exception:
            escribir({'evento': 'error', 'detalle': traceback.format_exc()})


def conectar(evento, manejador):
    evento.add(manejador)
    _manejadores.append(manejador)
    _conexiones.append((evento, manejador))


def run(context):
    global _app, _ui
    try:
        _app = adsk.core.Application.get()
        _ui = _app.userInterface
        os.makedirs(os.path.dirname(SALIDA), exist_ok=True)
        conectar(_ui.commandStarting, ComandoHandler('commandStarting'))
        conectar(_ui.commandCreated, ComandoHandler('commandCreated'))
        conectar(_ui.commandTerminated, ComandoHandler('commandTerminated'))
        conectar(_app.documentActivated, DocumentoHandler('documentActivated'))
        conectar(_app.documentSaved, DocumentoHandler('documentSaved'))
        inicial = foto()
        if inicial:
            _foto_anterior[inicial['documento']] = inicial
        escribir({'evento': 'sonda_iniciada', 'salida': SALIDA})
        _app.log('[{}] registrando en {}'.format(NOMBRE, SALIDA))
    except Exception:
        if _ui:
            _ui.messageBox('{} no pudo iniciar:\n{}'.format(NOMBRE, traceback.format_exc()))


def stop(context):
    try:
        for evento, manejador in _conexiones:
            evento.remove(manejador)
        _conexiones.clear()
        _manejadores.clear()
        escribir({'evento': 'sonda_detenida'})
    except Exception:
        if _ui:
            _ui.messageBox('{} no pudo detenerse:\n{}'.format(NOMBRE, traceback.format_exc()))
