"""Demo 17 - El extractor y el motor del prototipo sobre piezas de Fusion.

Construye la cavidad de 25 mm de la demo 12 y el soporte fresado sano, extrae
el contexto, lo evalúa con el perfil y cronometra cada parte. Con
actual=true revisa el diseño abierto, sin modificarlo. Con nist=<n> mide el
tiempo en las n piezas de NIST con más caras (importadas: sin historial, así
que no hay cavidades).

ARGS: perfil=haas_referencia; actual=true; nist=3.
Escribe: documentos nuevos que cierra sin guardar.
"""

import json
import os
import sys
from typing import TYPE_CHECKING

if TYPE_CHECKING:  # Solo para el editor; dentro de Fusion estos nombres los inyecta puente.py.
    from entorno_fusion import *

_PROTOTIPO = os.path.join(os.path.dirname(DEMOS_DIR), 'prototipo')
if _PROTOTIPO not in sys.path:
    sys.path.insert(0, _PROTOTIPO)
for _m in [m for m in sys.modules if m == 'extractor' or m.split('.')[0] == 'motor']:
    del sys.modules[_m]  # Fusion no se reinicia entre corridas: vuelve a leer los archivos

from types import SimpleNamespace

from extractor import extraer
from motor.catalogo import REGLAS as REGLAS_MOTOR, umbrales_fresado
from motor.nucleo import evaluar

# comun.py ya está cargado en este espacio de nombres
_COMUN = SimpleNamespace(vector_unitario=vector_unitario, info_cilindro=info_cilindro, mm=mm, punto_mm=punto_mm,
                         revisar_esquinas_vivas=revisar_esquinas_vivas,
                         revisar_cavidades_por_operacion=revisar_cavidades_por_operacion,
                         caras_de_terminacion=caras_de_terminacion, falta_unir=falta_unir,
                         extension_caja=extension_caja, separacion_minima=separacion_minima,
                         paredes_verticales=paredes_verticales, roscas=roscas)


def construir_cavidad_25(diseno):
    raiz = diseno.rootComponent
    for nombre, x1, y1, x2, y2, fondo, op in (
            ('Base', 0, 0, 80, 60, 35, adsk.fusion.FeatureOperations.NewBodyFeatureOperation),
            ('CajaHonda', 20, 15, 60, 45, 25, adsk.fusion.FeatureOperations.CutFeatureOperation)):
        boceto = raiz.sketches.add(raiz.xYConstructionPlane)
        rectangulo(boceto, x1, y1, x2, y2)
        extrusion = raiz.features.extrudeFeatures.addSimple(
            boceto.profiles.item(0), VAL('-{} mm'.format(fondo)), op)
        extrusion.name = nombre
    redondear(raiz, aristas_internas_de(extrusion, V(0, 0, 1)), '4 mm', 'Radios')


def revisar(nombre, diseno, umbrales):
    crono = Crono()
    with crono.medir('extraer'):
        ctx = extraer(diseno, _COMUN)
    with crono.medir('evaluar'):
        res = evaluar(ctx, REGLAS_MOTOR, umbrales)
    return {'pieza': nombre, 'contexto': ctx, 'violaciones': [v.resumen() for v in res.violaciones],
            'textos': [v.texto() for v in res.violaciones], 'fallos': res.fallos,
            'omitidas': res.omitidas, 'ms': crono.ms}


def piezas_nist(cuantas, umbrales):
    """Del archivo más pesado al más liviano: el tamaño del STEP va con el número de caras."""
    carpeta = os.path.join(DEMOS_DIR, 'referencias', 'nist', 'step', 'NIST-PMI-STEP-Files', 'AP203 geometry only')
    archivos = sorted((f for f in os.listdir(carpeta) if f.lower().endswith('.stp')),
                      key=lambda f: -os.path.getsize(os.path.join(carpeta, f)))
    filas = []
    for archivo in archivos[:cuantas]:
        doc = APP.importManager.importToNewDocument(
            APP.importManager.createSTEPImportOptions(os.path.join(carpeta, archivo)))
        try:
            diseno = adsk.fusion.Design.cast(doc.products.itemByProductType('DesignProductType'))
            cuerpo = max((b for k in diseno.allComponents for b in k.bRepBodies if b.isSolid), key=lambda b: b.volume)
            pieza = SimpleNamespace(rootComponent=SimpleNamespace(bRepBodies=[cuerpo]), timeline=diseno.timeline)
            fila = revisar('{} ({} caras)'.format(archivo[:14], cuerpo.faces.count), pieza, umbrales)
            conteo = {}
            for v in fila['violaciones']:
                conteo[v['regla']] = conteo.get(v['regla'], 0) + 1
            fila.update(textos=[str(conteo)], contexto=None, violaciones=conteo)
            filas.append(fila)
        finally:
            seguro(lambda: doc.close(False))
    return filas


def demo_extractor():
    ruta = os.path.join(os.path.dirname(DEMOS_DIR), 'perfiles', ARGS.get('perfil', 'haas_referencia') + '.json')
    with open(ruta, encoding='utf-8') as f:
        umbrales = umbrales_fresado(json.load(f))
    if ARGS.get('nist'):
        filas = piezas_nist(int(ARGS['nist']), umbrales)
    elif ARGS.get('actual'):
        filas = [revisar('diseño abierto', diseno_activo(), umbrales)]
    else:
        filas = []
        for nombre, construir in (('cavidad de 25 mm', construir_cavidad_25), ('soporte sano', construir_soporte)):
            diseno = nuevo_diseno_parametrico()
            try:
                construir(diseno)
                filas.append(revisar(nombre, diseno, umbrales))
            finally:
                seguro(lambda: diseno.parentDocument.close(False))
    resumen = []
    for f in filas:
        resumen.append('== {}  ms {}'.format(f['pieza'], f['ms']))
        resumen += ['   ' + t for t in f['textos']] or ['   nada']
        resumen += ['   FALLO {}'.format(x) for x in f['fallos']]
    return {'resumen': resumen, 'umbrales': umbrales, 'piezas': filas}


result = demo_extractor()
