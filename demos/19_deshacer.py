"""Demo 19 - Probar valores sin ensuciar el historial de deshacer.

Para aconsejar hay que mover parámetros, medir y devolverlos. ¿Qué queda
después en Ctrl+Z, y vuelve de verdad la pieza? Compara dos formas:
  directo    cambiar y devolver los parámetros desde un evento, sin comando;
  vista      hacerlo en el executePreview de un comando y cancelarlo.
La API ofrece otra, marcar executeFailed en el execute; no se probó porque
puede abrir una ventana de aviso.

Los comandos son diferidos: cada paso es una corrida aparte.
  paso=preparar pieza=soporte|eje   documento nuevo y un cambio marcador (paso_y o l3)
  paso=probar metodo=directo|vista  prueba dos valores y mide dentro
  paso=terminar                     cancela el comando activo (método vista)
  paso=ver                          parámetros, huella y lo que se anotó
  paso=deshacer                     un Ctrl+Z
  paso=cerrar                       cierra el documento sin guardar

Con el eje se prueba ranura_prof = 15 mm, el caso de la demo 09 en que
devolver el valor no devuelve la pieza.
"""

import sys
import types
from typing import TYPE_CHECKING

if TYPE_CHECKING:  # Solo para el editor; dentro de Fusion estos nombres los inyecta puente.py.
    from entorno_fusion import *

ID = 'demo19Comando'
PRUEBAS = {'soporte': ('r_caja', ['4.04 mm', '3 mm'], 'paso_y', '39 mm'),
           'eje': ('ranura_prof', ['1.515 mm', '15 mm'], 'l3', '41 mm')}

M = sys.modules.setdefault('demo19_memoria', types.ModuleType('demo19_memoria'))  # sobrevive entre corridas
if not hasattr(M, 'notas'):
    M.notas, M.manejadores, M.diseno, M.pieza = [], [], None, None


def anotar(donde, **datos):
    d = M.diseno
    parametro = PRUEBAS[M.pieza][0]
    M.notas.append(dict(donde=donde, valor=d.userParameters.itemByName(parametro).expression,
                        huella=huella_del_diseno(d), **datos))


def conectar(evento, clase, funcion):
    class Manejador(clase):
        def notify(self, args):
            try:
                funcion(args)
            except Exception:
                M.notas.append({'donde': 'ERROR', 'detalle': traceback.format_exc()})
    m = Manejador()
    evento.add(m)
    M.manejadores.append(m)


def probar_valores():
    """Lo que hace el asesor: mueve, mide y devuelve."""
    nombre, valores, _, _ = PRUEBAS[M.pieza]
    p = M.diseno.userParameters.itemByName(nombre)
    antes = p.expression
    inicio = time.perf_counter()
    for valor in valores:
        p.expression = valor
        anotar('dentro, con ' + valor)
    p.expression = antes
    anotar('dentro, devuelto', ms=round((time.perf_counter() - inicio) * 1000, 1))


def comando():
    vieja = UI.commandDefinitions.itemById(ID)
    if vieja:
        vieja.deleteMe()
    definicion = UI.commandDefinitions.addButtonDefinition(ID, 'Demo 19', 'Prueba valores y los descarta')

    def creado(args):
        orden = args.command
        orden.isRepeatable = False
        orden.isExecutedWhenPreEmpted = False
        conectar(orden.destroy, adsk.core.CommandEventHandler, lambda a: anotar('destroy'))
        orden.isAutoExecute = False
        conectar(orden.executePreview, adsk.core.CommandEventHandler, lambda a: probar_valores())
        conectar(orden.execute, adsk.core.CommandEventHandler, lambda a: anotar('execute (no debería)'))
        conectar(orden.activate, adsk.core.CommandEventHandler, lambda a: a.command.doExecutePreview())
    conectar(definicion.commandCreated, adsk.core.CommandCreatedEventHandler, creado)
    definicion.execute()


paso = ARGS.get('paso', 'ver')
if paso == 'preparar':
    M.notas, M.manejadores, M.pieza = [], [], ARGS.get('pieza', 'soporte')
    M.diseno = nuevo_diseno_parametrico()
    PIEZAS[M.pieza][1](M.diseno)
    anotar('base')
    _, _, marcador, valor = PRUEBAS[M.pieza]
    M.diseno.userParameters.itemByName(marcador).expression = valor
    anotar('marcador')
elif paso == 'probar':
    M.notas = []
    anotar('antes')
    if ARGS['metodo'] == 'directo':
        probar_valores()
    else:
        comando()
elif paso == 'terminar':
    UI.terminateActiveCommand()
elif paso == 'deshacer':
    UI.commandDefinitions.itemById('UndoCommand').execute()
elif paso == 'cerrar':
    vieja = UI.commandDefinitions.itemById(ID)
    if vieja:
        vieja.deleteMe()
    if M.diseno and M.diseno.isValid:
        M.diseno.parentDocument.close(False)
    del sys.modules['demo19_memoria']

if paso in ('ver', 'preparar'):
    _p, _, _m, _ = PRUEBAS[M.pieza]
    _ahora = {n: M.diseno.userParameters.itemByName(n).expression for n in (_p, _m)}
    result = {'notas': M.notas, 'ahora': _ahora, 'huella': huella_del_diseno(M.diseno), 'comando': UI.activeCommand,
              'resumen': ['{donde:28} {valor:10} {huella}'.format(**n) + (' {} ms'.format(n['ms']) if 'ms' in n else '')
                          if n['donde'] != 'ERROR' else 'ERROR ' + n['detalle'] for n in M.notas]
              + ['ahora {} {} [{}]'.format(_ahora, huella_del_diseno(M.diseno), UI.activeCommand)]}
else:
    result = {'resumen': [paso + ' ' + ARGS.get('metodo', '')]}
