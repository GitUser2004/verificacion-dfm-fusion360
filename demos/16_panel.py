"""Demo 16 - Panel de errores, avisos y bloqueo de la interfaz.

Usa el add-in demos/SondaInterfaz (lo registra y arranca si hace falta). Lo que
responde el panel llega a salidas/interfaz.jsonl después de que la demo termina:
Fusion atiende los mensajes del panel en el mismo hilo que ejecuta la demo.

ARGS:
  paso=panel     (por defecto) arranca el add-in y llena la lista con las
                 violaciones de la pieza activa
  paso=clic      pide al panel que pulse el elemento i= (para medir sin manos)
  paso=progreso  4 s de cálculo simulado avisando al panel, sin y con doEvents
  paso=detener   detiene el add-in
"""

from typing import TYPE_CHECKING

if TYPE_CHECKING:  # Solo para el editor; dentro de Fusion estos nombres los inyecta puente.py.
    from entorno_fusion import *

ID_PANEL = 'sondaInterfazPanel'
CARPETA_ADDIN = os.path.join(DEMOS_DIR, 'SondaInterfaz')


def addin():
    existentes = APP.scripts.itemsByName('SondaInterfaz')
    return existentes[0] if existentes else APP.scripts.addExisting(CARPETA_ADDIN)


def lista_de_errores():
    diseno = diseno_activo()
    cuerpo = cuerpo_principal(diseno)
    lista = []
    for v in revisar_proceso('fresado', diseno):
        caras = [c for i in v.get('caras', []) for c in cuerpo.findByTempId(i)]
        if caras:
            lista.append({'texto': '{} — {} {}'.format(v['regla'], v['medido'], v['unidad']),
                          'token': caras[0].entityToken})
    return lista


paso = ARGS.get('paso', 'panel')
panel = UI.palettes.itemById(ID_PANEL)
if paso == 'panel':
    crono = Crono()
    if not panel:
        with crono.medir('arrancar_addin'):
            addin().run(False)
        panel = UI.palettes.itemById(ID_PANEL)
        result = {'resumen': ['add-in arrancado; vuelve a correr paso=panel para llenar la lista'],
                  'panel': bool(panel), 'ms': crono.ms}
    else:
        with crono.medir('calcular_lista'):
            lista = lista_de_errores()
        panel.isVisible = True
        with crono.medir('enviar_al_panel'):
            respuesta = panel.sendInfoToHTML('lista', json.dumps(lista))
        result = {'elementos': len(lista), 'ms': crono.ms, 'respuesta_inmediata': respuesta,
                  'resumen': ['{} errores enviados al panel {}'.format(len(lista), crono.ms)]}
elif paso == 'clic':
    panel.sendInfoToHTML('simular_clic', str(ARGS.get('i', 0)))
    result = {'resumen': ['clic pedido']}
elif paso == 'progreso':
    tiempos = {}
    for etiqueta, respirar in (('sin_doEvents', False), ('con_doEvents', True)):
        inicio = time.perf_counter()
        for n in range(1, 9):
            time.sleep(0.5)  # [simulado] una revisión lenta, en el hilo principal
            panel.sendInfoToHTML('progreso', '{}/8'.format(n))
            if respirar:
                adsk.doEvents()
        panel.sendInfoToHTML('fin_progreso', etiqueta)
        adsk.doEvents()
        tiempos[etiqueta] = round(time.perf_counter() - inicio, 2)
    result = {'segundos': tiempos, 'resumen': [str(tiempos)]}
else:
    addin().stop()
    result = {'resumen': ['add-in detenido']}
