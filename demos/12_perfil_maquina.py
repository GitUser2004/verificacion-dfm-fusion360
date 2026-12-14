"""Demo 12 - Reglas con perfil de máquina y herramientas.

Compara, sobre piezas con respuesta conocida, las reglas sin perfil y con
perfiles/<perfil>.json:
  - bloque 'huecos': pared de 0.6 mm y, aparte, ranura de 0.4 mm (más angosta
    que la pared). Antes la ranura ocultaba la pared;
  - bloque 'cavidad': corte de 25 mm de fondo con radios de 4 mm (fresa de
    6 mm con 20 mm de alcance);
  - bloque 'largo': 800 mm, más que el recorrido de la fresadora;
  - bloque con las esquinas exteriores redondeadas a 0.5 mm, que no tiene
    paredes, y dos cajas en diagonal que dejan una pared de 0.566 mm;
  - las piezas base de torneado y fresado, que no deberían ganar violaciones;
  - el eje con un agujero mandrinado demasiado hondo y sujeto solo por plato.
Con nist=true añade las piezas de NIST (envolvente y rendijas), para contar
falsos positivos.

ARGS: perfil=haas_referencia; nist=true.
Escribe: documentos nuevos que cierra sin guardar.
"""

from typing import TYPE_CHECKING

if TYPE_CHECKING:  # Solo para el editor; dentro de Fusion estos nombres los inyecta puente.py.
    from entorno_fusion import *

_NUEVA = adsk.fusion.FeatureOperations.NewBodyFeatureOperation
_RESTA = adsk.fusion.FeatureOperations.CutFeatureOperation


def _bloque(diseno, x, y, z):
    raiz = diseno.rootComponent
    boceto = raiz.sketches.add(raiz.xYConstructionPlane)
    rectangulo(boceto, 0, 0, x, y)
    raiz.features.extrudeFeatures.addSimple(boceto.profiles.item(0), VAL('-{} mm'.format(z)), _NUEVA).name = 'Base'


def _corte(diseno, nombre, x1, y1, x2, y2, fondo):
    raiz = diseno.rootComponent
    boceto = raiz.sketches.add(raiz.xYConstructionPlane)
    rectangulo(boceto, x1, y1, x2, y2)
    corte = raiz.features.extrudeFeatures.addSimple(boceto.profiles.item(0), VAL('-{} mm'.format(fondo)), _RESTA)
    corte.name = nombre
    return corte


def construir_huecos(diseno):
    _bloque(diseno, 100, 60, 20)
    _corte(diseno, 'CajaIzq', 10, 10, 30, 30, 8)
    _corte(diseno, 'CajaDer', 30.6, 10, 50, 30, 8)   # pared de 0.6 mm
    _corte(diseno, 'Ranura', 70, 10, 70.4, 50, 8)    # ranura de 0.4 mm


def construir_cavidad(diseno):
    _bloque(diseno, 80, 60, 35)
    caja = _corte(diseno, 'CajaHonda', 20, 15, 60, 45, 25)
    redondear(diseno.rootComponent, aristas_internas_de(caja, V(0, 0, 1)), '4 mm', 'Radios')


def construir_largo(diseno):
    _bloque(diseno, 800, 100, 20)


def construir_redondeo_chico(diseno):
    """Bloque macizo con las esquinas redondeadas a 0.5 mm: no tiene paredes."""
    _bloque(diseno, 40, 30, 10)
    raiz = diseno.rootComponent
    redondear(raiz, aristas_rectas_paralelas(raiz.bRepBodies.item(0), V(0, 0, 1)), '0.5 mm', 'Chico')


def construir_diagonal(diseno):
    """Dos cajas en diagonal: entre sus esquinas queda una pared de 0.566 mm."""
    _bloque(diseno, 70, 70, 20)
    _corte(diseno, 'CajaA', 10, 10, 30, 30, 8)
    _corte(diseno, 'CajaB', 30.4, 30.4, 50, 50, 8)


def _textos(violaciones):
    return sorted('{} {}{} ({} vs {})'.format(
        v['nivel'][:4], v['regla'], '', v['medido'], v['umbral']) for v in violaciones)


def comparar(nombre, proceso, constructor, perfil, parametros=None, cambios=None):
    diseno = nuevo_diseno_parametrico()
    try:
        constructor(diseno)
        for clave, valor in (parametros or {}).items():
            diseno.userParameters.itemByName(clave).expression = valor
        usado = dict(perfil, **{proceso: dict(perfil[proceso], **(cambios or {}))})
        crono = Crono()
        with crono.medir('sin_perfil'):
            sin = revisar_proceso(proceso, diseno)
        with crono.medir('con_perfil'):
            con = revisar_con_perfil(proceso, diseno, usado)
        return {'caso': nombre, 'proceso': proceso, 'sin_perfil': _textos(sin), 'con_perfil': _textos(con),
                'ms': crono.ms}
    except Exception:
        return {'caso': nombre, 'error': traceback.format_exc()}
    finally:
        seguro(lambda: diseno.parentDocument.close(False))


def piezas_ajenas(perfil):
    carpeta = os.path.join(DEMOS_DIR, 'referencias', 'nist', 'step', 'NIST-PMI-STEP-Files', 'AP203 geometry only')
    filas = []
    r = reglas_con_perfil('fresado', perfil)
    for archivo in sorted(f for f in os.listdir(carpeta) if f.lower().endswith('.stp')):
        doc = APP.importManager.importToNewDocument(APP.importManager.createSTEPImportOptions(
            os.path.join(carpeta, archivo)))
        try:
            diseno = adsk.fusion.Design.cast(doc.products.itemByProductType('DesignProductType'))
            cuerpo = max((c for k in diseno.allComponents for c in k.bRepBodies if c.isSolid), key=lambda c: c.volume)
            crono = Crono()
            with crono.medir('separaciones'):
                separaciones = revisar_separaciones(cuerpo, r)
            envolvente = revisar_envolvente_fresado(cuerpo, perfil['fresado'])
            filas.append({'archivo': archivo, 'caras': cuerpo.faces.count, 'ms': crono.ms,
                          'envolvente': [v['detalle'] for v in envolvente],
                          'separaciones': [[v['regla'], v['medido'], v['ubicacion_mm']] for v in separaciones]})
        except Exception:
            filas.append({'archivo': archivo, 'error': traceback.format_exc()})
        finally:
            seguro(lambda: doc.close(False))
    return filas


def demo_perfil():
    perfil = cargar_perfil(ARGS.get('perfil', 'haas_referencia'))
    casos = [
        comparar('huecos', 'fresado', construir_huecos, perfil),
        comparar('cavidad', 'fresado', construir_cavidad, perfil),
        comparar('largo', 'fresado', construir_largo, perfil),
        comparar('redondeo exterior de 0.5', 'fresado', construir_redondeo_chico, perfil),
        comparar('cajas en diagonal', 'fresado', construir_diagonal, perfil),
        comparar('soporte base', 'fresado', construir_soporte, perfil),
        comparar('eje base', 'torneado', construir_eje, perfil),
        comparar('eje: agujero D14 x 45', 'torneado', construir_eje, perfil,
                 {'d_agujero': '14 mm', 'prof_agujero': '45 mm'}),
        comparar('eje base sujeto solo por plato', 'torneado', construir_eje, perfil,
                 cambios={'sujecion': 'plato'}),
    ]
    resumen = ['Perfil: {} ({})'.format(perfil['nombre'], perfil['estado'])]
    for c in casos:
        if c.get('error'):
            resumen.append('{}: ERROR {}'.format(c['caso'], c['error'].strip().splitlines()[-1]))
            continue
        resumen.append('== {} [{}]  ms {}'.format(c['caso'], c['proceso'], c['ms']))
        resumen.append('   sin perfil: {}'.format(c['sin_perfil'] or 'nada'))
        resumen.append('   con perfil: {}'.format(c['con_perfil'] or 'nada'))
    ajenas = []
    if ARGS.get('nist'):
        ajenas = piezas_ajenas(perfil)
        for f in ajenas:
            if f.get('error'):
                resumen.append('{}: ERROR {}'.format(f['archivo'], f['error'].strip().splitlines()[-1]))
                continue
            resumen.append('{} ({} caras, {} ms): {} {}'.format(
                f['archivo'][5:11], f['caras'], f['ms']['separaciones'],
                'NO CABE' if f['envolvente'] else 'cabe', [s[:2] for s in f['separaciones']] or '-'))
    return {'resumen': resumen, 'perfil': perfil, 'casos': casos, 'nist': ajenas}


result = demo_perfil()
