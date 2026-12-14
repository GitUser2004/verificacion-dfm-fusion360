"""Demo 14 - Guardar en Fusion las piezas con sus errores silenciosos.

Construye de nuevo cada caso de las demos 11 (bloque de prueba) y 13 (piezas
de ejemplo), le aplica el cambio de parámetro que produce el error, pinta de
rojo las caras del defecto y guarda el documento en la nube de Fusion:

  hub "fusion360" / proyecto "Taller" / Errores silenciosos / <NN_error> /
      "<NN_error> - bloque", "<NN_error> - eje torneado", ...

Los archivos guardados conservan el historial paramétrico: al abrirlos se
puede cambiar el parámetro y ver cómo aparece o desaparece el error. Los
tubos rojos de las aristas de espesor cero no se guardan (son gráficos
auxiliares); las caras rojas y el corte del eje sí.

Si ya existe un archivo con el mismo nombre en la carpeta, no se vuelve a
guardar (ARGS reemplazar=true guarda otro igual).

ARGS: error=<NN_clave>, pieza=bloque|eje|soporte|impreso, limite=<n> para
      probar con pocos casos; hub=..., proyecto=..., carpeta=... para otro destino.
Escribe: archivos nuevos en la nube de Fusion. Cierra cada documento al guardarlo.
"""

from typing import TYPE_CHECKING

if TYPE_CHECKING:  # Solo para el editor; dentro de Fusion estos nombres los inyecta puente.py.
    from entorno_fusion import *

NOMBRE_PIEZA = {'bloque': 'bloque', 'eje': 'eje torneado', 'soporte': 'soporte fresado',
                'impreso': 'soporte impreso'}


def cargar_casos(archivo):
    """CASOS de otra demo, sin ejecutar su parte final (result = ...)."""
    ruta = os.path.join(DEMOS_DIR, archivo)
    with open(ruta, encoding='utf-8') as f:
        fuente = f.read()
    fuente = fuente[:fuente.rindex('\nresult = ')]
    espacio = dict(globals())
    exec(compile(fuente, ruta, 'exec'), espacio)
    return espacio['CASOS']


def todos_los_casos():
    """[(carpeta del error, pieza, título, constructor, pasos, modo, opacidad, vista, explicación)]"""
    casos = []
    for numero, caso in enumerate(cargar_casos('11_capturas_silenciosos.py'), 1):
        clave, titulo, constructor, pasos, modo, opacidad, vista, explicacion = caso
        casos.append(('{:02d}_{}'.format(numero, clave), 'bloque', titulo, constructor, pasos, modo,
                      opacidad, vista, explicacion))
    casos += cargar_casos('13_silenciosos_en_piezas.py')
    return sorted(casos, key=lambda c: (c[0], list(NOMBRE_PIEZA).index(c[1])))


def carpeta_destino(hub, proyecto, ruta):
    """[FUSION] La carpeta de datos; crea las subcarpetas que falten."""
    for i in range(APP.data.dataHubs.count):
        h = APP.data.dataHubs.item(i)
        if h.name != hub:
            continue
        for j in range(h.dataProjects.count):
            p = h.dataProjects.item(j)
            if p.name == proyecto:
                carpeta = p.rootFolder
                for nombre in ruta:
                    siguiente = carpeta.dataFolders.itemByName(nombre)
                    carpeta = siguiente or carpeta.dataFolders.add(nombre)
                return carpeta
    raise RuntimeError('No encontré el proyecto {} en el hub {}'.format(proyecto, hub))


def guardar_piezas():
    cfg = cfg_desde_args(ARGS)
    hub = ARGS.get('hub', 'fusion360')
    proyecto = ARGS.get('proyecto', 'Taller')
    raiz = ARGS.get('carpeta', 'Errores silenciosos')
    casos = [c for c in todos_los_casos()
             if (not ARGS.get('error') or c[0] == ARGS['error'])
             and (not ARGS.get('pieza') or c[1] == ARGS['pieza'])]
    if ARGS.get('limite'):
        casos = casos[:int(ARGS['limite'])]

    inicio = time.perf_counter()
    carpetas = {}
    filas, resumen = [], []
    for carpeta_error, pieza, titulo, constructor, pasos, modo, opacidad, vista, explicacion in casos:
        nombre = '{} - {}'.format(carpeta_error, NOMBRE_PIEZA[pieza])
        fila = {'error': carpeta_error, 'pieza': pieza, 'nombre': nombre}
        try:
            if carpeta_error not in carpetas:
                carpetas[carpeta_error] = carpeta_destino(hub, proyecto, [raiz, carpeta_error])
            carpeta = carpetas[carpeta_error]
            existentes = {carpeta.dataFiles.item(i).name for i in range(carpeta.dataFiles.count)}
            if nombre in existentes and not ARGS.get('reemplazar'):
                fila['estado'] = 'ya existía'
            else:
                diseno = nuevo_diseno_parametrico()
                try:
                    constructor(diseno)
                    for parametro, valor, _ in pasos:
                        try:
                            diseno.userParameters.itemByName(parametro).expression = valor
                        except Exception as error:
                            fila.setdefault('excepciones', []).append(str(error).splitlines()[0])
                    cuerpos = [c for c in diseno.rootComponent.bRepBodies if c.isSolid]
                    caras, aristas, medido = caras_a_resaltar(cuerpos, modo, cfg) if modo else ([], [], None)
                    preparar_vista(diseno, caras, aristas, opacidad, vista)
                    avisos = [f['nombre'] for f in recorrer_historial(diseno)
                              if f['salud'] not in ('Healthy', None)]
                    descripcion = '{}. {} Fusion: {}. Medido: {}.'.format(
                        titulo, explicacion, 'avisa en ' + ', '.join(avisos) if avisos else 'todo sano',
                        medido or 'sin alerta geométrica')
                    ok = diseno.parentDocument.saveAs(nombre, carpeta, descripcion[:1000], '')
                    fila['estado'] = 'guardado' if ok else 'saveAs devolvió False'
                    fila['fusion'] = avisos
                finally:
                    seguro(lambda: diseno.parentDocument.close(False))
        except Exception:
            fila['estado'] = 'error'
            fila['detalle'] = traceback.format_exc()
        filas.append(fila)
        resumen.append('{:<45} {}{}'.format(nombre, fila['estado'],
                                            '  ' + fila['detalle'].strip().splitlines()[-1] if fila.get('detalle') else ''))
    resumen.append('Destino: {} / {} / {}. {} casos en {:.0f} s.'.format(
        hub, proyecto, raiz, len(filas), time.perf_counter() - inicio))
    return {'resumen': resumen, 'guardados': filas}


result = guardar_piezas()
