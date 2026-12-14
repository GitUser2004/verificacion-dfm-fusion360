"""Demo 10 - Las reglas sobre piezas ajenas: casos de prueba de NIST.

Importa cada STEP de demos/referencias/nist (piezas mecanizadas del proyecto MBE PMI
Validation and Conformance Testing de NIST, de uso libre) y corre sobre ellas
lo que no depende del historial:
  - reglas de fresado con un eje fijo (+Z), como en las demos 05 y 08;
  - las mismas reglas evaluando cada rasgo desde el montaje por el que se
    puede mecanizar (procesos.revisar_fresado_multieje);
  - pared o rendija mínima exacta y los indicadores de defectos silenciosos.
Mide tiempos para ver cómo escalan con el número de caras.

Son piezas que nadie diseñó para estas reglas: lo que salte aquí hay que
revisarlo a mano para saber si es un defecto real o un falso positivo.

ARGS: pieza=<texto> filtra por nombre de archivo (ctc_01, ftc_06...);
      conservar=<texto> deja abierto ese documento;
      seleccionar=<regla> selecciona en pantalla las caras de esa regla
      (resultado con varios montajes) en la pieza conservada.
Escribe: documentos nuevos que cierra sin guardar.
"""

from typing import TYPE_CHECKING

if TYPE_CHECKING:  # Solo para el editor; dentro de Fusion estos nombres los inyecta puente.py.
    from entorno_fusion import *

CARPETA_NIST = os.path.join(DEMOS_DIR, 'referencias', 'nist', 'step',
                            'NIST-PMI-STEP-Files', 'AP203 geometry only')


def solidos_de(diseno):
    return [c for componente in diseno.allComponents for c in componente.bRepBodies if c.isSolid]


def contar(violaciones):
    cuenta = {}
    for v in violaciones:
        cuenta[v['regla']] = cuenta.get(v['regla'], 0) + 1
    return cuenta


def revisar_pieza(ruta, conservar, seleccionar):
    nombre = os.path.basename(ruta)
    fila = {'archivo': nombre}
    crono = Crono()
    with crono.medir('importar'):
        opciones = APP.importManager.createSTEPImportOptions(ruta)
        doc = APP.importManager.importToNewDocument(opciones)
    mantener = bool(conservar and conservar in nombre)
    try:
        diseno = adsk.fusion.Design.cast(doc.products.itemByProductType('DesignProductType'))
        solidos = solidos_de(diseno)
        fila['cuerpos'] = len(solidos)
        if not solidos:
            fila['error'] = 'el archivo no dejó ningún cuerpo sólido'
            return fila
        cuerpo = max(solidos, key=lambda c: c.volume)
        tipos = {}
        for cara in cuerpo.faces:
            tipo = tipo_corto(cara.geometry)
            tipos[tipo] = tipos.get(tipo, 0) + 1
        fila.update({'caras': cuerpo.faces.count, 'aristas': cuerpo.edges.count, 'tipos_de_cara': tipos,
                     'caja_mm': [mm(e, 1) for e in extension_caja(cuerpo.boundingBox)],
                     'aristas_concavas': cuerpo.concaveEdges.count})
        r = reglas_de('fresado')

        # a) Eje fijo +Z, como se hizo con las piezas propias.
        arriba = vector_unitario(r['eje'])
        with crono.medir('eje_fijo'):
            fijo, _ = revisar_esquinas_vivas(cuerpo, arriba, r)
            v, _ = revisar_cilindros(cuerpo, arriba, r)
            fijo += v
            v, _ = medir_accesibilidad(cuerpo.parentComponent, cuerpo, arriba, Crono())
            fijo += v
        fila['eje_fijo'] = contar(fijo)

        # b) Cada rasgo desde el montaje que le corresponde.
        with crono.medir('varios_montajes'):
            multi, datos = revisar_fresado_multieje(cuerpo, r)
        niveles = {'violacion': 0, 'aviso': 0, 'info': 0}
        for v in multi:
            v.setdefault('nivel', 'violacion')
            niveles[v['nivel']] += 1
        fila['varios_montajes'] = contar(multi)
        fila['niveles'] = niveles
        fila['datos_montajes'] = datos

        # c) Pared o rendija mínima exacta e indicadores silenciosos.
        with crono.medir('separaciones'):
            paredes = revisar_separaciones(cuerpo, r)
        fila['separaciones'] = [{'regla': v['regla'], 'medido': v['medido'], 'ubicacion_mm': v['ubicacion_mm']}
                                for v in paredes]
        with crono.medir('indicadores'):
            _, alertas = indicadores_de_cuerpos([cuerpo], r)
        # Perfil: ¿qué parte de los indicadores es la cara?
        with crono.medir('perfil_angulos_convexas'):
            angulo_minimo(cuerpo.convexEdges)
        with crono.medir('perfil_angulos_concavas'):
            angulo_minimo(cuerpo.concaveEdges)
        with crono.medir('perfil_recorrer_aristas'):
            sum(1 for a in cuerpo.edges if not a.isDegenerate and a.coEdges.count != 2 and a.length > 0)
        fila['alertas'] = alertas
        fila['detalle'] = [{'regla': v['regla'], 'nivel': v['nivel'], 'detalle': v['detalle'],
                            'medido': v['medido'], 'umbral': v['umbral'],
                            'ubicacion_mm': v['ubicacion_mm']} for v in multi]
        fila['ms'] = crono.ms

        if mantener and seleccionar:
            seleccion = UI.activeSelections
            seleccion.clear()
            for v in multi:
                if v['regla'] != seleccionar:
                    continue
                for cid in v['caras']:
                    for entidad in cuerpo.findByTempId(cid):
                        if adsk.fusion.BRepFace.cast(entidad):
                            seguro(lambda: seleccion.add(entidad))
    except Exception:
        fila['error'] = traceback.format_exc()
    finally:
        if not mantener:
            seguro(lambda: doc.close(False))
    return fila


def piezas_nist():
    filtro = ARGS.get('pieza')
    archivos = sorted(f for f in os.listdir(CARPETA_NIST) if f.lower().endswith('.stp'))
    if filtro:
        archivos = [f for f in archivos if str(filtro) in f]
    filas = [revisar_pieza(os.path.join(CARPETA_NIST, f), ARGS.get('conservar'), ARGS.get('seleccionar'))
             for f in archivos]
    resumen = []
    for f in filas:
        if f.get('error'):
            resumen.append('{}: ERROR {}'.format(f['archivo'], f['error'].strip().splitlines()[-1]))
            continue
        resumen.append('{}: {} caras, {} aristas cóncavas, caja {} mm'.format(
            f['archivo'], f['caras'], f['aristas_concavas'], f['caja_mm']))
        resumen.append('   eje fijo +Z:      {}'.format(f['eje_fijo'] or 'sin alertas'))
        resumen.append('   varios montajes:  {}   montajes {}'.format(
            f['varios_montajes'] or 'sin alertas', len(f['datos_montajes']['montajes_necesarios'])))
        resumen.append('   por nivel: {}'.format(f['niveles']))
        resumen.append('   contexto: {}'.format({k: v for k, v in f['datos_montajes'].items()
                                                 if k != 'montajes_necesarios'}))
        resumen.append('   paredes: {}   silenciosos: {}'.format(
            [(s['regla'], s['medido']) for s in f['separaciones']] or '-', f['alertas'] or '-'))
        resumen.append('   ms: {}'.format(f['ms']))
    buenas = [f for f in filas if not f.get('error')]
    if buenas:
        resumen.append('TOTAL: {} piezas, {} caras. Alertas con eje fijo: {}; con varios montajes: {}'.format(
            len(buenas), sum(f['caras'] for f in buenas),
            sum(sum(f['eje_fijo'].values()) for f in buenas),
            sum(sum(f['varios_montajes'].values()) for f in buenas)))
        resumen.append('  por nivel con varios montajes: {}'.format(
            {n: sum(f['niveles'][n] for f in buenas) for n in ('violacion', 'aviso', 'info')}))
        por_regla = {}
        for f in buenas:
            for regla, cantidad in f['varios_montajes'].items():
                por_regla[regla] = por_regla.get(regla, 0) + cantidad
        resumen.append('  por regla: {}'.format(por_regla))
    return {'resumen': resumen, 'piezas': filas}


result = piezas_nist()
