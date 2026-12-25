"""Demo 18 - El verificador del prototipo dentro de Fusion.

paso=ciclo (por defecto): en el soporte fresado rompe un parámetro y recorre
  revisar -> aconsejar -> aplicar -> revertir con prototipo/sesion.py. Mide
  cada etapa y comprueba con la huella que la pieza vuelve a ser la misma.
paso=abrir: deja abierto un soporte con una ranura honda y angosta (dos
  parámetros culpables: consulta al modelo) y arranca el add-in.
paso=pedir tarea=aconsejar i=0: le pide algo al add-in, por el mismo evento
  que usa el panel (tareas: revisar, revision_final, aconsejar, aplicar, revertir,
  configurar, aceptar_umbrales, descartar_umbrales, restablecer_umbrales).
paso=pedir tarea=configurar texto="uso una fresa de 4 mm con 12 mm de alcance"
paso=estado: lo que muestra el panel, los parámetros y la huella de la pieza.
paso=deshacer: un Ctrl+Z.
paso=cerrar: detiene el add-in y cierra la pieza de paso=abrir sin guardar.

ARGS: paso, tarea, i, texto, modelo=respaldo, perfil=haas_referencia.
Escribe: documentos nuevos que cierra sin guardar.
"""

import json
import os
import sys
import threading
import types
from typing import TYPE_CHECKING

if TYPE_CHECKING:  # Solo para el editor; dentro de Fusion estos nombres los inyecta puente.py.
    from entorno_fusion import *

_PROYECTO = os.path.dirname(DEMOS_DIR)
_ADDIN = os.path.join(_PROYECTO, 'prototipo', 'VerificadorDFM')
_ABIERTAS = sys.modules.setdefault('demo18_piezas', types.ModuleType('demo18_piezas')).__dict__.setdefault('docs', [])

CASOS = [  # (parámetro, valor que rompe, regla que debe saltar)
    ('r_caja', '1 mm', 'radio_herramienta'),
    ('d_agujero', '1.5 mm', 'relacion_agujero'),
    ('caja_y', '5 mm', 'ancho_ranura'),
    ('caja_prof', '19 mm', 'radio_recomendado'),  # sirve subir el radio o bajar el fondo
]


def cargar_sesion():
    ruta = os.path.join(_PROYECTO, 'prototipo')
    if ruta not in sys.path:
        sys.path.insert(0, ruta)
    for m in [m for m in sys.modules if m.split('.')[0] in ('motor', 'agente', 'extractor', 'sesion')]:
        del sys.modules[m]
    from agente.modelos import crear
    from motor.catalogo import umbrales_fresado
    from sesion import Verificador, cargar_comun
    with open(os.path.join(_PROYECTO, 'perfiles', ARGS.get('perfil', 'haas_referencia') + '.json'),
              encoding='utf-8') as f:
        umbrales = umbrales_fresado(json.load(f))
    return lambda diseno, despertar: Verificador(cargar_comun(DEMOS_DIR), umbrales,
                                                 crear(ARGS.get('modelo', 'respaldo')),
                                                 lambda: diseno, lambda estado: json.dumps(estado), despertar)


def recorrer(crear_verificador, parametro, valor, regla):
    diseno, crono, hay = nuevo_diseno_parametrico(), Crono(), threading.Event()
    v, fila = None, {'parametro': parametro, 'a': valor, 'regla': regla}
    try:
        construir_soporte(diseno)
        v = crear_verificador(diseno, hay.set)

        def hacer(tarea, **datos):
            with crono.medir(tarea):
                v.encolar(tarea, **datos)
                v.atender()
        hacer('revisar')
        fila['sana'] = v.estado['mensaje']
        diseno.userParameters.itemByName(parametro).expression = valor
        huella = huella_del_diseno(diseno)
        with crono.medir('quiza_cambio'):
            v.quiza_cambio()
        v.atender()
        fila['rota'] = [[x['regla'], x['nivel'], x['texto'], x['veces'], x['caras']] for x in v.estado['items']]
        i = next((n for n, x in enumerate(v.estado['items']) if x['regla'] == regla), None)
        fila['detectada'] = i is not None
        if i is None:
            return fila
        hacer('aconsejar', revision=v.estado['revision'], i=i)
        limite = time.time() + 60
        while v.estado['consejo'] and v.estado['consejo']['fase'] == 'pensando' and time.time() < limite:
            hay.wait(0.05)
            hay.clear()
            with crono.medir('proponer'):
                v.atender()
        fila['consejo'], fila['mensaje'] = dict(v.estado['consejo'] or {}), v.estado['mensaje']
        fila['intacta_tras_aconsejar'] = huella_del_diseno(diseno) == huella
        if fila['consejo'].get('fase') == 'propuesta':
            hacer('aplicar', revision=v.estado['revision'])
            fila['aplicada'] = [v.estado['consejo']['fase'], v.estado['consejo']['texto'], v.estado['mensaje'],
                                [x['regla'] for x in v.estado['items']]]
            hacer('revertir')
            fila['revertida'] = v.estado['mensaje']
            fila['intacta_tras_revertir'] = huella_del_diseno(diseno) == huella
        return fila
    except Exception:
        fila['error'] = traceback.format_exc()
        return fila
    finally:
        fila['ms'] = crono.ms
        if v:
            v.cerrar()
        seguro(lambda: diseno.parentDocument.close(False))


def ciclo():
    crear_verificador = cargar_sesion()
    filas = [recorrer(crear_verificador, *caso) for caso in CASOS]
    resumen = []
    for f in filas:
        resumen.append('== {parametro} = {a} ({regla})'.format(**f))
        for clave in ('sana', 'rota', 'consejo', 'mensaje', 'intacta_tras_aconsejar', 'aplicada', 'revertida',
                      'intacta_tras_revertir', 'ms', 'error'):
            if clave in f:
                resumen.append('   {}: {}'.format(clave, f[clave]))
    return {'resumen': resumen, 'casos': filas}


def addin():
    existentes = APP.scripts.itemsByName('VerificadorDFM')
    return existentes[0] if existentes else APP.scripts.addExisting(_ADDIN)


def verificador_vivo():
    """El Verificador que creó el add-in al arrancar."""
    return next((m._verificador for m in list(sys.modules.values())
                 if getattr(m, 'ID_EVENTO', None) == 'verificadorDFMTarea' and m._verificador), None)


def estado_actual():
    v = verificador_vivo()
    if not v:
        return {'resumen': ['no encontré el add-in en ejecución']}
    panel = UI.palettes.itemById('verificadorDFMPanel')
    diseno = seguro(diseno_activo)
    return {'estado': v.estado, 'parametros': {p.name: p.expression for p in diseno.userParameters} if diseno else None,
            'huella': huella_del_diseno(diseno) if diseno else None,
            'caras_senalables': [sum(len(diseno.findEntityByToken(t)) for t in ts) for ts in v._tokens] if diseno else [],
            'comando_activo': UI.activeCommand, 'panel_visible': bool(panel and panel.isVisible),
            'resumen': [json.dumps(v.estado, ensure_ascii=False), 'comando activo: ' + UI.activeCommand]}


paso = ARGS.get('paso', 'ciclo')
if paso == 'ciclo':
    result = ciclo()
elif paso == 'abrir':
    _d = nuevo_diseno_parametrico()
    construir_soporte(_d)
    for _n, _x in (('r_caja', '1 mm'), ('caja_prof', '19 mm'), ('caja_y', '4.5 mm')):
        _d.userParameters.itemByName(_n).expression = _x
    _ABIERTAS.append(_d.parentDocument)
    _d.userParameters.itemByName('paso_y').expression = '39 mm'  # último cambio 'del diseñador', para contar Ctrl+Z
    addin().run(False)
    result = {'resumen': ['pieza abierta y add-in arrancado']}
elif paso == 'pedir':
    _v = verificador_vivo()
    _datos = {}
    if ARGS['tarea'] in ('aconsejar', 'aplicar'):
        _datos['revision'] = _v.estado['revision']
    if ARGS['tarea'] == 'aconsejar':
        _datos['i'] = ARGS.get('i', 0)
    if ARGS['tarea'] == 'configurar':
        _datos['texto'] = ARGS['texto']
    _v.encolar(ARGS['tarea'], **_datos)
    result = {'resumen': ['pedido: ' + ARGS['tarea']]}
elif paso == 'estado':
    result = estado_actual()
elif paso == 'deshacer':
    UI.commandDefinitions.itemById('UndoCommand').execute()
    result = {'resumen': ['deshacer pedido']}
else:
    seguro(lambda: addin().stop())
    _cerradas = [d.close(False) for d in _ABIERTAS if d.isValid and not d.isSaved]
    _ABIERTAS.clear()
    result = {'resumen': ['add-in detenido, piezas de prueba cerradas: {}'.format(len(_cerradas))]}
